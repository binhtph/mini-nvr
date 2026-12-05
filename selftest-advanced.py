"""Retention/queue failure paths with synthetic metadata and a real loopback HTTP receiver."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import tempfile
import threading
import time
from types import SimpleNamespace
from unittest.mock import patch
from nvr_features.advanced import Advanced, public_config, revised_config
from nvr_features.archive import NAS
from nvr_features.retention import plan


def run(root):
    target={'kind':'webhook','enabled':True,'url':'https://example.invalid/alerts','token':'fixture'}
    old={'notifications':{'ops':target}}
    masked=public_config(old)
    assert all(masked['notifications']['ops'][field]=='••••' for field in ('url','token'))
    assert revised_config(masked,old,{})==old
    masked['notifications']['ops']['url']='https://other.invalid/alerts'
    try:
        revised_config(masked,old,{})
    except ValueError:
        pass
    else:
        raise AssertionError('A stored token followed an endpoint change')
    inactive={'archives':{'objects':{'kind':'s3','enabled':False,'endpoint':'https://s3.example.invalid',
              'bucket':'nvr','region':'us-east-1','accessKey':'','secretKey':''}}}
    assert revised_config(inactive,{},{})==inactive
    def save(path, cfg):
        path.write_text(json.dumps(cfg))
        path.chmod(0o600)
    scopes = Advanced(SimpleNamespace(state=root, cams={}, lock=threading.RLock()), None, save)
    inactive['archives']['objects'].update(accessKey='fixture-id',secretKey='fixture-key')
    save(scopes.path, {**inactive, **old})
    form = scopes.action({'action':'section','scope':'s3'})
    assert 'fixture-key' not in json.dumps(form)
    form['config']['archives']['objects']['secretKey'] = ''
    form['config']['archives']['objects']['region'] = 'lab-region'
    update = dict(form,action='save-section',scope='s3',confirm='SAVE')
    scopes.action(update)
    persisted = scopes.config()
    assert persisted['notifications']==old['notifications']
    assert persisted['archives']['objects']['secretKey']=='fixture-key'
    try:
        scopes.action(update)
    except ValueError:
        pass
    else:
        raise AssertionError('A stale draft overwrote a newer revision')
    received=[]
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass
        def do_POST(self):
            received.append((self.path,self.rfile.read(int(self.headers['Content-Length']))))
            self.send_response(200)
            self.end_headers()
    http=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    threading.Thread(target=http.serve_forever,daemon=True).start()
    try:
        n=SimpleNamespace(state=root)
        ops=Advanced(n,None)
        url='http://127.0.0.1:'+str(http.server_port)
        cfg={'notifications':{name:{'kind':name,'url':url+'/'+name,'enabled':True,'types':['event'],
                'cameras':['cam01'],'cooldown':10} for name in ('webhook','ntfy')}}
        with ops.db() as db:
            ops.event(db,cfg,'event','cam02')
            ops.event(db,cfg,'event','cam01')
            ops.event(db,cfg,'event','cam01')
            assert db.execute('SELECT COUNT(*) FROM jobs').fetchone()[0]==2
        restarted=Advanced(n,None)
        with patch('nvr_features.advanced.notify',side_effect=OSError):
            assert restarted.process(cfg,'notify')
        assert restarted.process(cfg,'notify')
        with restarted.db() as db:
            db.execute('UPDATE jobs SET due=0')
        assert restarted.process(cfg,'notify')
        assert {path for path,_ in received}=={'/webhook','/ntfy'}
        assert not restarted.process(cfg,'notify')
    finally:
        http.shutdown()
        http.server_close()
    now=time.time()
    rows=[{'id':str(i),'path':path,'size':10,'allocated':10,'start':now-9000+i*100,
           'mtime':now-8990+i*100,'duration':10,'playable':True,'protected':i==0}
          for i,path in enumerate(['cam01','cam01','cam01hd','cam01hd','cam02'])]
    windows={'cam01':[{'start':rows[2]['start'],'end':rows[2]['start']+5}]}
    selected,protected=plan(rows,[{'camera':'cam01','type':'sd','days':0.01},
        {'camera':'cam01','type':'event_hd','days':0.01}],windows,0,now)
    assert set(selected)=={'1','2'} and protected=={'0'}
    try:
        NAS({'mount':str(root),'source':'fixture'}).test()
    except OSError:
        pass
    else:
        raise AssertionError('Non-mount was accepted')
    assert not list(root.glob('.nvr-test-*'))


if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        run(Path(tmp))
    print('PASS durable webhook/ntfy queues, retry, filters, cooldown, retention and missing NAS mount')
