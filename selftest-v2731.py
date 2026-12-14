#!/usr/bin/env python3
"""Regression: separate detector SD lifecycle from recording, mocked MediaMTX API."""
import tempfile,time
from pathlib import Path
from unittest.mock import Mock
import server

server.RecordingDemand=Mock(side_effect=lambda _path:Mock())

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
        def state(sd,h,sd_on_demand=False):
            assert configs[c]['record']==sd and configs[hd]['record']==h,(configs[c],configs[hd])
            assert configs[c]['sourceOnDemand'] is sd_on_demand,configs[c]
        def mode(value):n.mode(dict(camera=c,mode=value,acceptHD=True,confirm='APPLY'))
        g=sw.generation
        for value,expected_idle,expected_active in [('EVENT_SD',(False,False),(True,False)),('EVENT_HD',(False,False),(False,True)),('SD_EVENT_HD',(True,False),(True,True))]:
            sw.last=0;sw.finish_all();sw.reset();mode(value);apply();state(True,False)
            assert configs[hd]['sourceOnDemand'] and not n.recording_sources
            patches.clear()
            sw.touch(g);sw.signal(c,False,g);apply();state(*expected_idle)
            sw.touch(g);sw.signal(c,True,g);apply();state(*expected_active)
            sources=dict(n.recording_sources)
            assert set(sources)==({hd} if expected_active[1] else set())
            sw.touch(g);sw.signal(c,False,g);apply();state(*expected_active)
            assert n.recording_sources==sources
            sw.active[c]['until']=time.monotonic()-1;apply();state(*expected_idle)
            assert not n.recording_sources
            for source in sources.values(): source.close.assert_called_once()
            sw.last=0;apply();state(True,False)
            assert all(set(change)=={'record'} for _,change in patches),patches
            count=len(patches);apply();assert len(patches)==count
            assert configs[other]['record'] and not configs[other]['sourceOnDemand']
            print('PASS', 'dynamic' if fresh else 'legacy',value,'idle/motion/post/fallback/reconcile; SD no reload')
        external=server.ExternalFeed(n,'ext','manual')
        external.cfg=external.build({'mapping':{other:'motion'},'post':15})
        m.feeds['ext']=external
        n.mode(dict(camera=other,mode='EVENT_SD',confirm='APPLY'))
        def sync_sd():
            n.apply_mode(other,m.desired(other,'EVENT_SD'))
            reconcile()
        external.signal(other,False,external.generation);sync_sd()
        assert configs[other]['sourceOnDemand'] and not configs[other]['record']
        patches.clear()
        external.signal(other,True,external.generation);sync_sd()
        sd_source=n.recording_sources[other]
        assert configs[other]['record'] and configs[other]['sourceOnDemand']
        external.signal(other,False,external.generation);sync_sd()
        assert n.recording_sources[other] is sd_source and configs[other]['record']
        external.active[other]['until']=time.monotonic()-1;sync_sd()
        assert not configs[other]['record'] and configs[other]['sourceOnDemand']
        sd_source.close.assert_called_once()
        assert patches==[(other,{'record':True}),(other,{'record':False})]
        print('PASS external Event SD toggles only recording and releases its source after POST')
        # Leaving event mode or disabling provider releases detector demand.
        mode('OFF');assert configs[c]['sourceOnDemand'] and not configs[c]['record'] and configs[hd]['sourceOnDemand']
        mode('EVENT_HD');sw.touch(g);sw.signal(c,False,g);apply();state(False,False)
        assert configs[hd]['sourceOnDemand']
        m.save(dict(id=sw.id,action='disable',confirm='SAVE EVENT'));apply();state(True,False,sd_on_demand=True)
        assert set(n.recording_sources)=={c}
        assert not m.software_input_required(c,'EVENT_HD')
        mode('OFF');assert configs[c]['sourceOnDemand'] and not n.recording_sources
        print('PASS mode exit and provider disable')
        if fresh:
            # Storage protection prevents writes while retaining SD input.
            m.save(dict(id=sw.id,provider='software',name='sw',enabled=True,mapping={c:'SD'},confirm='SAVE EVENT'))
            mode('EVENT_SD');n.storage_ok=lambda:False;n.reconcile_cameras();state(False,False)
            print('PASS storage guard still blocks recording')
