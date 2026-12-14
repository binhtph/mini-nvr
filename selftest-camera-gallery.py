"""Synthetic ONVIF interfaces and profiles, gallery selection and media safety."""
import errno
import os
import socket
import subprocess
import tempfile
import threading
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from nvr_features.gallery import Gallery
from nvr_features.wizard import Wizard, profiles
from server import Problem, atomic_json, camera_snapshot


def test_wizard_interfaces(wizard):
    def interface_ioctl(sock, operation, request):
        name = request.split(b'\0', 1)[0]
        addresses = {b'eth0': '192.168.5.2', b'wan0': '203.0.113.5', b'lo': '127.0.0.1'}
        if name not in addresses:
            raise OSError(errno.EADDRNOTAVAIL, 'No IPv4 address')
        address = addresses[name] if operation == 0x8915 else '255.255.255.0'
        return bytes(20) + socket.inet_aton(address)

    names = ['eth0', 'wan0', 'lo', 'unconfigured0']
    with patch('nvr_features.wizard.fcntl.ioctl', side_effect=interface_ioctl), \
         patch('nvr_features.wizard.os.listdir', return_value=names) as sysfs, \
         patch('nvr_features.wizard.socket.if_nameindex', return_value=list(enumerate(names, 1))) as index:
        expected = {'interfaces': {'eth0': '192.168.5.2/24'}}
        assert wizard.run('interfaces', {}, None, None) == expected
        sysfs.assert_not_called()
        index.side_effect = OSError(errno.EAFNOSUPPORT, 'AF_NETLINK blocked')
        assert wizard.run('interfaces', {}, None, None) == expected
        sysfs.assert_called_once_with('/sys/class/net')


def soap(cfg,url,action,body):
    if action.endswith('GetCapabilities'):
        return ET.fromstring('<r><Capabilities><Media><XAddr>http://192.168.5.7/media</XAddr></Media></Capabilities></r>')
    if action.endswith('GetProfiles'):
        tree=ET.Element('r')
        for token,w,h in [('main',1280,720),('sub',320,180)]:
            row=ET.SubElement(tree,'Profiles',token=token)
            res=ET.SubElement(ET.SubElement(row,'VideoEncoderConfiguration'),'Resolution')
            ET.SubElement(res,'Width').text=str(w)
            ET.SubElement(res,'Height').text=str(h)
        return tree
    profile='main' if '>main<' in body else 'sub'
    return ET.fromstring('<r><Uri>rtsp://192.168.5.7/'+profile+'</Uri></r>')


def test_snapshot_preroll(root):
    scene = root / "snapshot.mkv"
    run_ffmpeg = subprocess.run
    run_ffmpeg([
        "ffmpeg", "-v", "error",
        "-f", "lavfi", "-i", "color=gray:size=160x96:rate=10:duration=1",
        "-f", "lavfi", "-i", "testsrc2=size=160x96:rate=10:duration=3",
        "-filter_complex", "[1:v]hue=s=0[ir];[0:v][ir]concat=n=2:v=1:a=0",
        "-c:v", "libx264", "-g", "10", "-bf", "0", "-threads", "1",
        "-force_key_frames", "expr:gte(t,n_forced)", str(scene),
    ], check=True)

    def decode_gray(data):
        return run_ffmpeg([
            "ffmpeg", "-v", "error", "-i", "pipe:0", "-frames:v", "1",
            "-vf", "scale=32:18", "-pix_fmt", "gray", "-threads", "1",
            "-f", "rawvideo", "pipe:1",
        ], input=data, capture_output=True, timeout=10, check=True).stdout

    old_jpeg = run_ffmpeg([
        "ffmpeg", "-v", "error", "-i", str(scene), "-frames:v", "1",
        "-threads", "1", "-c:v", "mjpeg", "-f", "image2pipe", "pipe:1",
    ], capture_output=True, timeout=10, check=True).stdout
    old_pixels = decode_gray(old_jpeg)
    assert len(old_pixels) == 32 * 18 and max(old_pixels) - min(old_pixels) < 4

    nvr = SimpleNamespace(paths={"cam01"}, registry={})
    # Replace only the transport and URL. Run the actual snapshot options
    # in FFmpeg on a stream with a flat first GOP and valid monochrome detail.
    def read_fixture(args, **kwargs):
        assert kwargs["timeout"] == 10
        transport = args.index("-rtsp_transport")
        args = args[:transport] + args[transport + 2:]
        args[args.index("-i") + 1] = str(scene)
        return run_ffmpeg(args, **kwargs)

    with patch("server.subprocess.run", side_effect=read_fixture):
        jpeg = camera_snapshot(nvr, "cam01")
    pixels = decode_gray(jpeg)
    assert len(pixels) == 32 * 18 and max(pixels) - min(pixels) > 50

    with patch("server.subprocess.run", return_value=SimpleNamespace(returncode=0, stdout=b"broken\xff\xd9")):
        try:
            camera_snapshot(nvr, "cam01")
        except Problem as error:
            assert str(error) == "Snapshot unavailable"
        else:
            raise AssertionError("An invalid JPEG was accepted")
    print("PASS JPEG preroll skips gray first GOP and preserves real monochrome detail; invalid JPEG rejected")


def test_snapshot_delay(root):
    event={'start':1000,'end':1001,'provider':'manual'}

    def intervals(cam,start,end):
        return [event] if start<=event['end'] and end>=event['start'] else []

    n=SimpleNamespace(state=root,lock=threading.RLock(),storage_ok=lambda:True,
                      cams=['cam01'],registry={},events=SimpleNamespace(intervals=intervals))
    g=Gallery(n,None,atomic_json)
    assert g.settings()['delaySeconds']==0
    base={'enabled':True,'days':1,'mib':1}
    atomic_json(g.config,base)
    assert g.settings()=={**base,'delaySeconds':0}
    for invalid in (-1,121,1.5,True,'10'):
        try:
            g.configure({**base,'delaySeconds':invalid})
        except ValueError:
            pass
        else:
            raise AssertionError(f'Accepted invalid delay {invalid!r}')
    g.configure({**base,'delaySeconds':10})
    restarted=Gallery(n,None,atomic_json)
    assert restarted.settings()['delaySeconds']==10
    restarted.last_prune=1000
    with patch.object(restarted,'capture') as capture:
        with patch('nvr_features.gallery.time.time',return_value=1009):
            restarted.tick()
        capture.assert_not_called()
        with patch('nvr_features.gallery.time.time',return_value=1010):
            restarted.tick()
            restarted.tick()
        capture.assert_called_once()
        assert capture.call_args.args[0]=='cam01'
        restarted.configure({**base,'delaySeconds':60})
        with patch('nvr_features.gallery.time.time',return_value=1030):
            restarted.tick()
        with patch('nvr_features.gallery.time.time',return_value=1060):
            restarted.tick()
        capture.assert_called_once()
    print('PASS snapshot delay from event start, short event, persistence and no duplicate after a delay change')


def run(root):
    fixture={'url':'http://192.168.5.7/device','username':'test','password':'fixture'}
    mapping=profiles(fixture,soap)
    assert mapping['sd']['width']==320 and mapping['hd']['width']==1280
    wizard=Wizard()
    test_wizard_interfaces(wizard)
    n=SimpleNamespace(registry={},mode_lock=threading.RLock(),add_camera=lambda d:{'name':'cam01'})
    with patch('nvr_features.wizard.probe_stream') as probe:
        r=wizard.run('preview',fixture,n,soap)
        assert probe.call_count==2 and 'rtsp' not in str(r)
        n.registry={'cam03':{'sd':mapping['sd']['url']}}
        try:
            wizard.run('save',{'token':r['token'],'confirm':'ADD'},n,soap)
        except ValueError:
            pass
        else:
            raise AssertionError('Duplicate camera accepted')
    test_snapshot_preroll(root)
    now=time.time()
    event={'start':now-1,'end':now,'provider':'manual'}
    n=SimpleNamespace(root=root,state=root,storage_ok=lambda:True,guard=lambda:None,
        cams=['cam01'],registry={},events=SimpleNamespace(intervals=lambda *args:[event]))
    g=Gallery(n,lambda *_:b'jpeg fixture',atomic_json)
    records=[{'path':'cam01','id':'sd','start':now-2,'duration':3,'playable':True},
             {'path':'cam01hd','id':'hd','start':now-2,'duration':3,'playable':True}]
    n.scan=lambda:records
    g.tick()
    assert not (root/'.nvr-event-stills').exists()
    atomic_json(g.config,{'enabled':True,'days':1,'mib':1})
    g.tick()
    row=g.rows('cam01',now-4,now+1,'manual')[0]
    assert row['clip']=='hd' and g.image(row['image'])==b'jpeg fixture'
    absent={**event,'start':event['start']-2}
    assert g.with_thumbnails('cam01',[event,absent])==[{**event,'image':row['image']},absent]
    atomic_json(g.config,{'enabled':False,'days':1,'mib':1})
    assert g.with_thumbnails('cam01',[event])==[event]
    atomic_json(g.config,{'enabled':True,'days':1,'mib':1})
    records.pop()
    assert g.rows('cam01',now-4,now+1,'manual')[0]['quality']=='SD fallback'
    records.clear()
    assert g.rows('cam01',now-4,now+1,'manual')[0]['clip'] is None
    assert not g.rows('cam01',now-4,now+1,'webhook')
    photo=root/'.nvr-event-stills'/row['image']
    os.utime(photo,(now-90000,now-90000))
    g.last_prune=0
    g.tick()
    assert not photo.exists()


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        run(Path(tmp))
    with tempfile.TemporaryDirectory() as tmp:
        test_snapshot_delay(Path(tmp))
    print('PASS fixture ONVIF interfaces/profile mapping/duplicates and gallery HD/SD/missing/retention')
