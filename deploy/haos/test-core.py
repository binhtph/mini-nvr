"""Home Assistant Core integration on a disposable Docker network. Private files stay in the lab."""
import base64
import http.cookiejar
import json
import os
import secrets
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, Request, build_opener, urlopen
from websocket import create_connection

work=Path(sys.argv[1])
core,broker,cam=sys.argv[2:5]
nvr=''
viewer=(work/'viewer_password').read_text().strip()
admin=(work/'admin_password').read_text().strip()
password=(work/'camera_password').read_text().strip()
basic='Basic '+base64.b64encode(('viewer:'+viewer).encode()).decode()
cookies=build_opener(HTTPCookieProcessor(http.cookiejar.CookieJar()))
auth={}
stage='onboarding'


def req(url,body=None,headers=None,opener=None,raw=False):
    headers={'Content-Type':'application/json',**(headers or {})}
    body=json.dumps(body).encode() if isinstance(body,dict) else body
    with (opener.open if opener else urlopen)(Request(url,data=body,headers=headers),timeout=50) as response:
        data=response.read()
        return data if raw else json.loads(data)


def api(path,data=None):
    return req(nvr+'/nvr/'+path,data,{'X-NVR-Action':'1','Authorization':basic},cookies)


def ha(path,data=None):
    return req(core+path,data,auth)


def wait(fn,seconds=75):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        try:
            val=fn()
            if val:return val
        except (URLError,TimeoutError,ConnectionError):
            pass
        time.sleep(1)
    raise TimeoutError(stage)


def flow(domain,data,confirm=None):
    flow=ha('/api/config/config_entries/flow',{'handler':domain,'show_advanced_options':False})
    path='/api/config/config_entries/flow/'+flow['flow_id']
    result=ha(path,data)
    if confirm and result['type']=='form' and not result.get('errors'):
        result=ha(path,confirm)
    if result['type']!='create_entry':
        raise RuntimeError(domain+' form '+str(result.get('step_id'))+' '+str(list((result.get('errors') or {}).values())))
    return result


def command(token,msg):
    ws=create_connection(core.replace('http:','ws:')+'/api/websocket',timeout=45)
    try:
        ws.recv()
        ws.send(json.dumps({'type':'auth','access_token':token}))
        assert json.loads(ws.recv())['type']=='auth_ok'
        ws.send(json.dumps(dict(msg,id=1)))
        res=json.loads(ws.recv())
        if not res.get('success'):
            raise RuntimeError('WebSocket '+msg['type']+' '+res.get('error',{}).get('code',''))
        return res['result']
    finally:
        ws.close()


def discover_entities(token,identity):
    return {e['unique_id']:e for e in command(token,{'type':'config/entity_registry/list'})
            if e.get('platform')=='mqtt' and str(e.get('unique_id','')).startswith(identity+'_')}


def start_nvr(image):
    global nvr
    instance=os.environ['NVR_FIXTURE_CONTAINER']
    mounts=(
        ('config','/data'), ('media','/recordings'),
        ('admin_password','/run/secrets/admin_password:ro'),
        ('viewer_password','/run/secrets/viewer_password:ro'),
        ('tls.crt','/usr/local/share/ca-certificates/fixture.crt:ro'),
    )
    args=['docker','run','-d','--name',instance,'--network',os.environ['NVR_FIXTURE_NETWORK'],
          '--network-alias','nvr','-p','127.0.0.1::8088']
    for source,target in mounts:
        args += ['-v',str(work/source)+':'+target]
    subprocess.run(args+[image],stdout=subprocess.DEVNULL,check=True)
    subprocess.run(['docker','exec',instance,'update-ca-certificates'],stdout=subprocess.DEVNULL,check=True)
    listener=subprocess.check_output(['docker','port',instance,'8088/tcp'],text=True).strip()
    assert listener.startswith('127.0.0.1:')
    nvr='http://'+listener
    wait(lambda:api('auth/login',{'adminPassword':admin})['ok'])


automation_ids={
    'state':'automation.nvr_lab_entity_trigger',
    'device':'automation.nvr_lab_device_trigger',
    'reference':'automation.nvr_lab_device_reference',
}


def automation_config(rec, old_device, device_reference):
    state_trigger={'platform':'state','entity_id':rec['entity_id'],'from':'off','to':'on'}
    device_trigger={'platform':'device','domain':'binary_sensor','type':'turned_on',
                    'entity_id':rec['id'],'device_id':old_device}
    member="{{ " + repr(rec['entity_id']) + " in device_entities(" + repr(device_reference) + ") }}"
    definitions=[
        ('state','NVR lab entity trigger',state_trigger,[]),
        ('device','NVR lab device trigger',device_trigger,[]),
        ('reference','NVR lab device reference',state_trigger,[{'condition':'template','value_template':member}]),
    ]
    storage=work/'core/automations.yaml'
    storage.write_text(json.dumps([{
        'id':'nvr_fixture_'+key, 'alias':alias, 'triggers':[trigger],
        'conditions':conditions, 'actions':[{'event':'nvr_fixture_'+key}],
    } for key,alias,trigger,conditions in definitions]))
    ha('/api/services/automation/reload',{})
    wait(lambda:all(ha('/api/states/'+entity)['state']=='on' for entity in automation_ids.values()))


def observe_triggers(rec, expected):
    assert api('mode',{'camera':'cam01','mode':'OFF','confirm':'APPLY'})['ok']
    wait(lambda:ha('/api/states/'+rec)['state']=='off')
    def last_triggered(key):
        return ha('/api/states/'+automation_ids[key])['attributes'].get('last_triggered')
    before={key:last_triggered(key) for key in automation_ids}
    assert api('mode',{'camera':'cam01','mode':'SD','confirm':'APPLY'})['ok']
    wait(lambda:ha('/api/states/'+rec)['state']=='on',100)
    wait(lambda:all(last_triggered(key) and last_triggered(key)!=before[key] for key in expected))
    assert all(last_triggered(key)==before[key] for key in automation_ids.keys()-expected)


def topic_ledger():
    topics=subprocess.check_output(['docker','exec',os.environ['NVR_FIXTURE_CONTAINER'],
                                    'cat','/data/config/mqtt-discovery-topics.json'],text=True)
    return set(json.loads(topics))


def run():
    global stage,core,nvr
    wait(lambda:isinstance(ha('/api/onboarding'),list),300)
    owner=secrets.token_urlsafe(24)
    onboarding=ha('/api/onboarding/users',{'client_id':core+'/','name':'Fixture owner',
        'username':'lab_owner','password':owner,'language':'en'})
    token=req(core+'/auth/token',urlencode({'client_id':core+'/','grant_type':'authorization_code','code':onboarding['auth_code']}).encode(),
              {'Content-Type':'application/x-www-form-urlencoded'})
    auth['Authorization']='Bearer '+token['access_token']
    for step,data in [('core_config',{}),('analytics',{}),('integration',{'client_id':core+'/','redirect_uri':core+'/auth/external/callback'})]:
        pending=ha('/api/onboarding')
        if isinstance(pending,list) and any(x.get('step')==step and not x.get('done') for x in pending):
            ha('/api/onboarding/'+step,data)
    stage='Admin and scoped ONVIF'
    start_nvr(os.environ['NVR_BASELINE_IMAGE'])
    assert api('health')['storageOK']
    assert subprocess.check_output(['docker','exec',os.environ['NVR_FIXTURE_CONTAINER'],
                                    'cat','/opt/mini-nvr/VERSION'],text=True).strip()=='2.9.4'
    interfaces=api('wizard/interfaces',{})['interfaces']
    iface=next(name for name in interfaces if name!='lo')
    devices=api('wizard/discover',{'interface':iface})['devices']
    assert f'http://{cam}:8800/device' in devices
    preview=api('wizard/preview',{'url':devices[devices.index(f'http://{cam}:8800/device')],'username':'fixture','password':password})
    assert preview['profiles']=={'sd':{'width':160,'height':96},'hd':{'width':320,'height':192}}
    assert api('wizard/save',{'token':preview['token'],'label':'Lab ONVIF','confirm':'ADD'})['name']=='cam01'
    assert api('cameras/add',{'label':'Lab substream','channel':'2','mode':'OFF','confirm':'ADD',
                              'sd':'rtsp://testcam:8554/sd'})['name']=='cam02'
    assert api('mode',{'camera':'cam01','mode':'SD','confirm':'APPLY'})['ok']
    print('PASS solicited WS-Discovery, authenticated SOAP, real SD/HD RTSP probes, confirmed OFF then SD',flush=True)
    stage='MQTT Core config flow'
    flow('mqtt',{'broker':broker,'port':1884,'protocol':'3.1.1','other_settings':{'set_ca_cert':'off','set_client_cert':False}})
    cfg=api('integration/mqtt',{'enabled':True,'host':broker,'port':8884})
    assert cfg['tls'] is True and 'password' not in cfg
    identity=cfg['id']
    stage='HA entities and REC SD evidence'
    registry=lambda:discover_entities(token['access_token'],identity)
    wait(lambda:api('integration/mqtt',{})['status']=='online')
    before_topics=topic_ledger()
    listed=wait(lambda:(items if len(items:=registry())==len(before_topics) else None))
    rec_key=identity+'_cam01_rec_sd'
    rec='binary_sensor.nvr_lab_preserved_rec_sd'
    command(token['access_token'],{'type':'config/entity_registry/update',
                                  'entity_id':listed[rec_key]['entity_id'],'new_entity_id':rec})
    wait(lambda:ha('/api/states/'+rec)['state']=='on',100)
    listed=registry()
    source_device=listed[identity+'_storage_ok']['device_id']
    camera_device=listed[rec_key]['device_id']
    old_devices={row['device_id'] for row in listed.values()}-{source_device}
    assert len(old_devices)==2 and camera_device in old_devices
    assert listed[rec_key]['entity_id']==rec
    stage='v2.9.4 automations'
    automation_config(listed[rec_key],camera_device,camera_device)
    observe_triggers(rec,set(automation_ids))
    print('PASS v2.9.4 has two camera devices and all three lab automations fired',flush=True)

    stage='Upgrade MQTT discovery in place'
    instance=os.environ['NVR_FIXTURE_CONTAINER']
    subprocess.run(['docker','stop','--time','10',instance],stdout=subprocess.DEVNULL,check=True)
    subprocess.run(['docker','rm',instance],stdout=subprocess.DEVNULL,check=True)
    start_nvr(os.environ['NVR_FIXTURE_IMAGE'])
    wait(lambda:api('integration/mqtt',{})['status']=='online')
    assert api('integration/mqtt',{})['id']==identity and topic_ledger()==before_topics
    assert req(nvr+'/nvr/status', headers={'Authorization':basic})['mqttDiscovery'] == {
        'enabled': True, 'status': 'online'}
    merged=wait(lambda:(rows if (rows:=registry()) and
                        set(rows)==set(listed) and
                        {row['device_id'] for row in rows.values()}=={source_device} else None))
    previous={key:(row['id'],row['entity_id']) for key,row in listed.items()}
    assert {key:(row['id'],row['entity_id']) for key,row in merged.items()}==previous
    devices=lambda:{item['id'] for item in command(token['access_token'],{'type':'config/device_registry/list'})}
    wait(lambda:not old_devices & devices())
    print('PASS in-place v2.9.4 upgrade groups two cameras into the original NVR device and preserves topics and entity IDs',flush=True)

    stage='Automations after regrouping'
    ha('/api/services/automation/reload',{})
    wait(lambda:ha('/api/states/'+rec)['state']=='on',100)
    observe_triggers(rec,{'state','device'})
    automation_config(merged[rec_key],source_device,source_device)
    observe_triggers(rec,set(automation_ids))
    print('PASS state and binary sensor device triggers survive reload; device-only camera reference works after rebinding',flush=True)

    stage='MQTT last will and reconnect'
    subprocess.run(['docker','stop','--time','10',instance],stdout=subprocess.DEVNULL,check=True)
    wait(lambda:ha('/api/states/'+rec)['state']=='unavailable',60)
    subprocess.run(['docker','start',instance],stdout=subprocess.DEVNULL,check=True)
    listener=subprocess.check_output(['docker','port',instance,'8088/tcp'],text=True).strip()
    assert listener.startswith('127.0.0.1:')
    nvr='http://'+listener
    wait(lambda:api('auth/login',{'adminPassword':admin})['ok'])
    wait(lambda:ha('/api/states/'+rec)['state']=='on',100)
    assert api('integration/mqtt',{})['id']==identity
    print('PASS broker LWT and NVR reconnect with persistent identity',flush=True)
    stage='Core restart and discovery birth'
    subprocess.run(['docker','restart',os.environ['NVR_CORE_CONTAINER']],stdout=subprocess.DEVNULL,check=True)
    port=subprocess.check_output(['docker','port',os.environ['NVR_CORE_CONTAINER'],'8123/tcp'],text=True).strip()
    if not port.startswith('127.0.0.1:'):
        raise RuntimeError('Unexpected lab listener')
    core='http://'+port
    wait(lambda:bool(ha('/api/')),180)
    stage='discovered REC state after Core restart'
    wait(lambda:ha('/api/states/'+rec)['state']=='on',180)
    assert {key:(row['id'],row['entity_id']) for key,row in registry().items()}==previous
    print('PASS real HA Core MQTT discovery, REC SD, Core restart with stable entities',flush=True)
    stage='Generic Camera config flow'
    ha_view='http://nvr:8088'
    stream='http://viewer:'+viewer+'@nvr:8088/live/cam01/index.m3u8'
    flow('generic',{'still_image_url':ha_view+'/nvr/snapshot/cam01.jpg','stream_source':stream,
        'username':'viewer','password':viewer,'advanced':{'authentication':'basic','verify_ssl':True,'framerate':2,'rtsp_transport':'tcp'}},
         {'confirmed_ok':True})
    entity=wait(lambda:next((s['entity_id'] for s in ha('/api/states') if s['entity_id'].startswith('camera.')),None))
    jpeg=req(core+'/api/camera_proxy/'+entity,headers=auth,raw=True)
    assert jpeg[:2]==b'\xff\xd8'
    # The same WebSocket command and stream endpoint consumed by HA camera cards.
    path=command(token['access_token'],{'type':'camera/stream','entity_id':entity,'format':'hls'})['url']
    assert path.startswith('/api/')
    proc=subprocess.run(['ffmpeg','-v','error','-i',core+path,'-an','-frames:v','2','-f','framemd5','-'],
        stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=70)
    frames=[line.rsplit(b',',1)[-1] for line in proc.stdout.splitlines() if line.startswith(b'0,')]
    assert proc.returncode==0 and len(frames)==2 and frames[0]!=frames[1]
    print('PASS Generic Camera authenticated JPEG and two decoded HA dashboard HLS frames',flush=True)
    if os.environ.get('NVR_BROWSER_PYTHON'):
        stage='Generic Camera dashboard in Chromium'
        command(token['access_token'],{'type':'lovelace/dashboards/create','url_path':'nvr-lab-camera',
                                      'title':'Lab camera','show_in_sidebar':False,'require_admin':True})
        command(token['access_token'],{'type':'lovelace/config/save','url_path':'nvr-lab-camera',
            'config':{'views':[{'title':'Camera','cards':[{'type':'picture-entity','entity':entity,'camera_view':'live'}]}]}})
        subprocess.run([os.environ['NVR_BROWSER_PYTHON'],str(Path(__file__).with_name('test-dashboard.py')),
                        core,os.environ.get('NVR_TEST_CHROME','')],input=owner+'\n',text=True,check=True,timeout=210)
    stage='MQTT retained cleanup'
    api('integration/mqtt',{'enabled':False})
    wait(lambda:api('integration/mqtt',{})['status']=='disabled' and not registry())
    stage='MQTT plain listener and stable identity'
    cfg=api('integration/mqtt',{'enabled':True,'host':broker,'port':1884,'tls':False})
    assert cfg['tls'] is False and cfg['id']==identity and 'password' not in cfg
    wait(lambda:api('integration/mqtt',{})['status']=='online' and identity+'_cam01_rec_sd' in registry())
    plain_rec=registry()[identity+'_cam01_rec_sd']['entity_id']
    wait(lambda:ha('/api/states/'+plain_rec)['state']=='on',100)
    api('integration/mqtt',{'enabled':False})
    wait(lambda:api('integration/mqtt',{})['status']=='disabled' and not registry())
    print('PASS HA Core discovery over TLS and plain MQTT, stable identity and retained cleanup',flush=True)


if __name__=='__main__':
    try:
        run()
    except Exception as e:
        # Config flows and stream URLs can carry disposable passwords. Emit only a stage and safe classification.
        if isinstance(e,HTTPError): print('HTTP',e.code)
        if isinstance(e,RuntimeError) and str(e).startswith(('mqtt form','generic form','WebSocket ')):
            print(str(e))
        raise SystemExit('FAIL '+stage+' ('+type(e).__name__+')') from None
