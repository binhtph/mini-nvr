"""Synthetic ONVIF SOAP profiles, evidence for gallery selection and media safety."""
import os
import tempfile
import threading
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from nvr_features.gallery import Gallery
from nvr_features.wizard import Wizard, profiles
from server import atomic_json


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


def run(root):
    fixture={'url':'http://192.168.5.7/device','username':'test','password':'fixture'}
    mapping=profiles(fixture,soap)
    assert mapping['sd']['width']==320 and mapping['hd']['width']==1280
    wizard=Wizard()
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
    print('PASS fixture ONVIF profile mapping/duplicates and gallery HD/SD/missing/retention')
