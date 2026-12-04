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
core,nvr,broker,cam=sys.argv[2:6]
nvr_config=work/'config/config'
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
    return {e['unique_id']:e['entity_id'] for e in command(token,{'type':'config/entity_registry/list'})
            if e.get('platform')=='mqtt' and str(e.get('unique_id','')).startswith(identity+'_')}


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
    assert api('auth/login',{'adminPassword':admin})['ok']
    interfaces=api('wizard/interfaces',{})['interfaces']
    iface=next(name for name in interfaces if name!='lo')
    devices=api('wizard/discover',{'interface':iface})['devices']
    assert f'http://{cam}:8800/device' in devices
    preview=api('wizard/preview',{'url':devices[devices.index(f'http://{cam}:8800/device')],'username':'fixture','password':password})
    assert preview['profiles']=={'sd':{'width':160,'height':96},'hd':{'width':320,'height':192}}
    assert api('wizard/save',{'token':preview['token'],'label':'Lab ONVIF','confirm':'ADD'})['name']=='cam01'
    assert api('mode',{'camera':'cam01','mode':'SD','confirm':'APPLY'})['ok']
    print('PASS solicited WS-Discovery, authenticated SOAP, real SD/HD RTSP probes, confirmed OFF then SD',flush=True)
    stage='MQTT Core config flow'
    flow('mqtt',{'broker':broker,'port':1884,'protocol':'3.1.1','other_settings':{'set_ca_cert':'off','set_client_cert':False}})
    cfg=api('integration/mqtt',{'enabled':True,'host':broker,'port':8884})
    assert cfg['tls'] is True and 'password' not in cfg
    identity=cfg['id']
    stage='HA entities and REC SD evidence'
    registry=lambda:discover_entities(token['access_token'],identity)
    listed=wait(lambda:(lst if identity+'_cam01_rec_sd' in (lst:=registry()) else None))
    rec=listed[identity+'_cam01_rec_sd']
    wait(lambda:ha('/api/states/'+rec)['state']=='on',100)
    print('PASS HA Core discovered entities and REC SD became on with a fresh synthetic segment',flush=True)
    previous=set(listed.values())
    stage='MQTT last will and reconnect'
    instance=os.environ['NVR_FIXTURE_CONTAINER']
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
    assert set(registry().values())==previous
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
    plain_rec=registry()[identity+'_cam01_rec_sd']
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
