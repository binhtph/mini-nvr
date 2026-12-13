#!/usr/bin/env python3
"""Regression: separate detector SD lifecycle from recording, mocked MediaMTX API."""
import tempfile,time
from pathlib import Path
from unittest.mock import patch
import server

for fresh in (True,False):
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp); (d/'rec').mkdir(); (d/'lock').touch()
        cfg=dict(fresh=fresh,recordings=str(d/'rec'),mount='/',hardGiB=20,state=str(d/'state'),cache=str(d/'cache'),lock=str(d/'lock'),adminHash='unused')
        configs={}; patches=[]
        def mock(endpoint,payload=None):
            if endpoint.startswith('/config/paths/list'): return {'items':list(configs.values())}
            if endpoint.startswith('/paths/list'): return {'items':[]}
            p=endpoint.rsplit('/',1)[1]
            if '/add/' in endpoint: configs[p]={'name':p,**payload};return {}
            if '/patch/' in endpoint: configs[p].update(payload);patches.append((p,payload.copy()));return {}
            if '/delete/' in endpoint: configs.pop(p,None);return {}
            raise AssertionError(endpoint)
        server.mtx=mock;server.disk=lambda p:dict(free=30*server.GIB,used=2*server.GIB,total=32*server.GIB)
        (d/'state').mkdir()
        (d/'state'/'settings.json').write_text('{"modes": {}}')
        n=server.NVR(cfg); n.guard=lambda:None;n.storage_ok=lambda:True
        assert n.settings['keepHDConnected']=={}
        if fresh:
            for i in range(2):n.add_camera(dict(label='Test',channel=str(i),sd=f'rtsp://localhost/{i}02',hd=f'rtsp://localhost/{i}01',mode='SD',confirm='ADD'))
        else:
            for p in n.paths:configs[p]=dict(name=p,record=not p.endswith('hd'),sourceOnDemand=p.endswith('hd'))
        c='cam01';hd=c+'hd';other='cam02';m=n.events
        sw=m.feeds[m.save(dict(provider='software',name='sw',enabled=True,mapping={c:'SD'},confirm='SAVE EVENT'))['id']]
        def reconcile():
            n.reconcile_cameras()
            for cam,mode in n.settings['modes'].items():
                if cam not in n.registry:n.apply_mode(cam,m.desired(cam,mode))
        def apply():
            n.apply_mode(c,m.desired(c,n.settings['modes'][c]));reconcile()
        def state(sd,h):
            assert configs[c]['record']==sd and configs[hd]['record']==h,(configs[c],configs[hd])
            assert configs[c]['sourceOnDemand'] is False,configs[c]
        def mode(value):n.mode(dict(camera=c,mode=value,acceptHD=True,confirm='APPLY'))
        g=sw.generation
        for value,expected_idle,expected_active in [('EVENT_SD',(False,False),(True,False)),('EVENT_HD',(False,False),(False,True)),('SD_EVENT_HD',(True,False),(True,True))]:
            enabled=value=='SD_EVENT_HD'
            sw.last=0;sw.finish_all();sw.reset();mode(value)
            def view(key,sequence,cameras):
                assert n.update_live_hd_view({'view':key*32,'sequence':sequence,'cameras':cameras})=={'ok':True}
            if enabled:
                n.set_keep_hd_connected(dict(camera=c,enabled=True,confirm='APPLY'))
                apply()
                assert configs[hd]['sourceOnDemand']
                view('a',1,[c,other,'cam99'])
                assert n.live_hd_cameras()=={c}
            apply();state(True,False)
            assert configs[hd]['sourceOnDemand'] is (not enabled)
            patches.clear();sw.touch(g);sw.signal(c,False,g);apply();state(*expected_idle)
            sw.touch(g);sw.signal(c,True,g);apply();state(*expected_active)
            sw.touch(g);sw.signal(c,False,g);apply();state(*expected_active)
            sw.active[c]['until']=time.monotonic()-1;apply();state(*expected_idle)
            sw.last=0;apply();state(True,False)
            assert all('sourceOnDemand' not in patch for p,patch in patches if p==c),patches
            if enabled:
                assert [patch for p,patch in patches if p==hd]==[{'record':True},{'record':False}]
                assert configs[hd]['sourceOnDemand'] is False
                restarted=server.NVR(cfg)
                assert restarted.settings['keepHDConnected']=={c:True}
                assert restarted.live_hd_cameras()==set()
                view('b',1,[c])
                view('a',3,[])
                view('a',2,[c])
                assert n.live_hd_cameras()=={c}
                apply()
                assert not configs[hd]['sourceOnDemand']
                view('b',2,[])
                assert n.live_hd_cameras()==set()
                apply()
                assert configs[hd]['sourceOnDemand']
                now=time.monotonic()
                with patch('server.time.monotonic',return_value=now):
                    view('c',1,[c])
                with patch('server.time.monotonic',return_value=now+36):
                    assert n.live_hd_cameras()==set()
                    view('c',2,[])
            count=len(patches);apply();assert len(patches)==count
            assert configs[other]['record'] and not configs[other]['sourceOnDemand']
            print('PASS', 'dynamic' if fresh else 'legacy',value,'idle/motion/post/fallback/reconcile; SD no reload')
        # Leaving event mode or disabling provider releases detector demand.
        mode('OFF');assert configs[c]['sourceOnDemand'] and not configs[c]['record'] and configs[hd]['sourceOnDemand']
        mode('EVENT_HD');sw.touch(g);sw.signal(c,False,g);apply();state(False,False)
        assert configs[hd]['sourceOnDemand']
        m.save(dict(id=sw.id,action='disable',confirm='SAVE EVENT'));apply();state(True,False)
        assert not m.software_input_required(c,'EVENT_HD')
        mode('OFF');assert configs[c]['sourceOnDemand']
        print('PASS mode exit and provider disable')
        if fresh:
            # Storage protection prevents writes while retaining SD input.
            m.save(dict(id=sw.id,provider='software',name='sw',enabled=True,mapping={c:'SD'},confirm='SAVE EVENT'))
            mode('EVENT_SD');n.storage_ok=lambda:False;n.reconcile_cameras();state(False,False)
            print('PASS storage guard still blocks recording')
