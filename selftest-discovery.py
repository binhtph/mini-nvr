"""Discovery contract for plain MQTT and TLS on isolated loopback listeners."""
import json
import os
import socket
import ssl
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from nvr_features.discovery import Discovery, descriptors, telemetry
from server import atomic_json


def wait(predicate, timeout=12):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return
        time.sleep(0.05)
    raise AssertionError('Timed out waiting for discovery state')


def test(folder, tls):
    nvr = SimpleNamespace(state=folder, root=folder, storage_ok=lambda:True,
                          segment_evidence=({}, time.monotonic()), cams=['cam01'], paths=['cam01'],
                          registry={}, events=SimpleNamespace(status=lambda:{'cameras':{}}))
    def media(_):
        return {'items':[{'name':'cam01', 'ready': True, 'record':True}]}
    assert telemetry(nvr, media, None)[1]['cam01_rec_sd'] is False
    nvr.segment_evidence = ({'cam01':time.time()}, time.monotonic())
    assert telemetry(nvr, media, None)[1]['cam01_rec_sd'] is True
    d = Discovery(nvr, media, atomic_json)
    assert not d.config()
    assert d.viewer_status() == {'enabled': False, 'status': 'unconfigured'}
    d.configure({'enabled':True,'host':'localhost','tls':tls})
    assert d.config()['port'] == (8883 if tls else 1883)
    d.configure({'enabled': True, 'username': 'fixture', 'password': 'fixture-only'})
    restarted = Discovery(nvr, media, atomic_json)
    assert restarted.public_settings()['passwordSet'] and 'password' not in restarted.public_settings()
    assert restarted.viewer_status() == {'enabled': True, 'status': 'connecting'}
    restarted.configure({'enabled': True, 'password': ''})
    assert restarted.config()['username'] == 'fixture' and restarted.config()['password'] == 'fixture-only'
    restarted.configure({'enabled': True, 'password': 'replacement'})
    assert d.config()['password'] == 'replacement'
    restarted.configure({'enabled': True, 'clearPassword': True, 'username': ''})
    assert not d.public_settings()['passwordSet']
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    crt, key = folder/'cert', folder/'key'
    import getpass
    broker_config = f'user {getpass.getuser()}\nlistener {port} 127.0.0.1\nallow_anonymous true\n'
    client_tls = []
    if tls:
        subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1',
                        '-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost',
                        '-keyout',str(key),'-out',str(crt)], check=True,capture_output=True)
        broker_config += f'certfile {crt}\nkeyfile {key}\n'
        client_tls = ['--cafile', str(crt)]
    (folder/'broker.conf').write_text(broker_config)
    broker = subprocess.Popen(['mosquitto','-c',str(folder/'broker.conf')],stderr=subprocess.DEVNULL)
    def open_port():
        try:
            with socket.create_connection(('localhost', port),0.2):
                return True
        except OSError:
            return False
    def sub(topic):
        return subprocess.check_output(['mosquitto_sub','-h','localhost','-p',str(port),
            *client_tls,'-C','1','-W','4','-t',topic], text=True, stderr=subprocess.DEVNULL).strip()
    try:
        wait(open_port)
        d.configure({'enabled':True,'host':'localhost','port':port})
        assert d.config()['tls'] is tls
        assert d.config()['port'] == port
        if tls:
            legacy = d.config()
            del legacy['tls']
            atomic_json(d.file, legacy)
        discovery_id = d.config()['id']
        other = folder/'other'
        other.mkdir()
        other_nvr = SimpleNamespace(**{**vars(nvr), 'state':other})
        other_d = Discovery(other_nvr, media, atomic_json)
        other_d.configure({'enabled':True,'host':'localhost','port':port})
        assert other_d.config()['id'] != discovery_id
        d.wake.clear()
        with patch.dict(os.environ, SSL_CERT_FILE=str(crt)):
            wrong = dict(d.config(), host='127.0.0.1') if tls else dict(d.config(), tls=True)
            try:
                d.session(wrong)
            except (ssl.SSLCertVerificationError if tls else OSError):
                pass
            else:
                raise AssertionError('TLS unexpectedly accepted the wrong hostname or the plain listener')
            t = threading.Thread(target=d.session, args=(d.config(),),daemon=True)
            t.start()
            wait(lambda:d.message=='online')
            assert d.viewer_status() == {'enabled': True, 'status': 'online'}
            for attempted in (not tls, 'false'):
                try:
                    d.configure({'enabled':True,'host':'localhost','port':port,'tls':attempted})
                except ValueError:
                    pass
                else:
                    raise AssertionError('Invalid or unsafe change of MQTT transport was accepted')
            base = 'mini_nvr/' + discovery_id
            assert json.loads(sub(base+'/state'))['cam01_rec_sd']=='ON'
            config_topic = f'homeassistant/binary_sensor/{discovery_id}/cam01_rec_sd/config'
            assert json.loads(sub(config_topic))['unique_id']==discovery_id+'_cam01_rec_sd'
            nvr.cams = []
            subprocess.run(['mosquitto_pub','-h','localhost','-p',str(port),*client_tls,
                            '-t','homeassistant/status','-m','online'],check=True)
            wait(lambda:config_topic not in json.loads(d.ledger.read_text()))
            d.configure({'enabled':False})
            t.join(8)
            assert not t.is_alive()
            assert d.viewer_status() == {'enabled': False, 'status': 'cleaning'}
            d.session(d.config())
            assert not d.ledger.exists()
            assert d.viewer_status() == {'enabled': False, 'status': 'disabled'}
            assert Discovery(nvr,media,atomic_json).config()['id']==discovery_id
            for topic in [base+'/state', base+'/availability', config_topic]:
                try:
                    sub(topic)
                except subprocess.CalledProcessError as exc:
                    assert exc.returncode == 27
                else:
                    raise AssertionError('Unexpected retained topic')
    finally:
        broker.terminate()
        broker.wait(timeout=5)


if __name__ == '__main__':
    identity = 'fixture_installation'
    keys = ('storage_ok', 'cam01_rec_sd', 'cam02_rec_hd')
    topics = descriptors(identity, dict.fromkeys(keys, True))
    assert set(topics) == {f'homeassistant/binary_sensor/{identity}/{key}/config' for key in keys}
    for key in keys:
        payload = topics[f'homeassistant/binary_sensor/{identity}/{key}/config']
        assert payload['device'] == {'identifiers':[identity], 'name':'Mini NVR fixture_'}
        assert payload['unique_id'] == f'{identity}_{key}'
        assert payload['state_topic'] == f'mini_nvr/{identity}/state'
        assert payload['availability_topic'] == f'mini_nvr/{identity}/availability'
    for tls in (False, True):
        with tempfile.TemporaryDirectory() as tmp:
            test(Path(tmp), tls)
        print(f'PASS real Mosquitto TLS={tls}, observed REC, birth, retained cleanup and transport validation')
