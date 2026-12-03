"""Discovery contract with a TLS Mosquitto lab. Uses only loopback and temporary state."""
import json
import os
import shutil
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from nvr_features.discovery import Discovery, telemetry
from server import atomic_json


def wait(predicate, timeout=12):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if predicate():
            return
        time.sleep(0.05)
    raise AssertionError('Timed out waiting for discovery state')


def test(folder):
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
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    crt, key = folder/'cert', folder/'key'
    subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1',
                    '-subj','/CN=localhost','-addext','subjectAltName=DNS:localhost',
                    '-keyout',str(key),'-out',str(crt)], check=True,capture_output=True)
    import getpass
    (folder/'broker.conf').write_text(f'user {getpass.getuser()}\nlistener {port} 127.0.0.1\n'
        f'allow_anonymous true\ncertfile {crt}\nkeyfile {key}\n')
    broker = subprocess.Popen(['mosquitto','-c',str(folder/'broker.conf')],stderr=subprocess.DEVNULL)
    def open_port():
        try:
            with socket.create_connection(('localhost', port),0.2):
                return True
        except OSError:
            return False
    def sub(topic):
        return subprocess.check_output(['mosquitto_sub','-h','localhost','-p',str(port),
            '--cafile',str(crt),'-C','1','-W','4','-t',topic], text=True, stderr=subprocess.DEVNULL).strip()
    try:
        wait(open_port)
        d.configure({'enabled':True,'host':'localhost','port':port})
        discovery_id = d.config()['id']
        other = folder/'other'
        other.mkdir()
        other_nvr = SimpleNamespace(**{**vars(nvr), 'state':other})
        other_d = Discovery(other_nvr, media, atomic_json)
        other_d.configure({'enabled':True,'host':'localhost','port':port})
        assert other_d.config()['id'] != discovery_id
        d.wake.clear()
        with patch.dict(os.environ, SSL_CERT_FILE=str(crt)):
            t = threading.Thread(target=d.session, args=(d.config(),),daemon=True)
            t.start()
            wait(lambda:d.message=='online')
            base = 'mini_nvr/' + discovery_id
            assert json.loads(sub(base+'/state'))['cam01_rec_sd']=='ON'
            config_topic = f'homeassistant/binary_sensor/{discovery_id}/cam01_rec_sd/config'
            assert json.loads(sub(config_topic))['unique_id']==discovery_id+'_cam01_rec_sd'
            nvr.cams = []
            subprocess.run(['mosquitto_pub','-h','localhost','-p',str(port),'--cafile',str(crt),
                            '-t','homeassistant/status','-m','online'],check=True)
            wait(lambda:config_topic not in json.loads(d.ledger.read_text()))
            d.configure({'enabled':False})
            t.join(8)
            assert not t.is_alive()
            d.session(d.config())
            assert not d.ledger.exists()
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
    with tempfile.TemporaryDirectory() as tmp:
        test(Path(tmp))
    print('PASS real TLS Mosquitto, installation IDs, observed REC, birth, retained removal and disable')
