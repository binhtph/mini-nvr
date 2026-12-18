#!/usr/bin/env python3
"""Chromium test: mocked API, delayed restart and transport failure, no actual service restart."""
import json,time,os
from pathlib import Path
from playwright.sync_api import sync_playwright
# Reuse the original fixture only (no execution of its browser block).
exec(Path('selftest-ui-v28.py').read_text().split('with sync_playwright() as p:')[0])
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage'])
    page=b.new_page(viewport={'width':1440,'height':900});page.set_default_timeout(10000);errs=[];page.on('pageerror',lambda e:errs.append(str(e)))
    html=Path('web/index.html').read_text().replace('<script defer src="/nvr.js"></script>','').replace('<link rel="stylesheet" href="/nvr.css">','')
    page.set_content(html);page.add_style_tag(content=Path('web/nvr.css').read_text());page.evaluate('''data=>{window.fixture=data;window.job={state:'idle'};window.calls=[];window.down=0;window.viewerEditable=true;window.viewerWrites=[];window.backupWrites=[];window.mtxVersion="v1.21.4";window.jobReads=0;window.session=false;window.loginAttempts=0;window.acknowledgements=0;window.rejectAction=false;window.fetch=async(url,opts={})=>{
        const reply=(data,status=200)=>new Response(JSON.stringify(data),{status,headers:{'Content-Type':'application/json'}});
        if(url==='/nvr/status'){
            if(window.truncatedStatus)return new Response('{"cameras":', {status:200});
            return reply(window.fixture);
        }
        if(url==='/nvr/system/version'){
            window.versionReads=(window.versionReads||0)+1;
            return reply({checking:false,lastCheckOK:true,current:'3.4.1',latest:'3.4.1',updateAvailable:false,status:'up-to-date'});
        }
        if(url==='/nvr/cameras/test')return reply({video:{codec_name:'h264',width:640,height:360,r_frame_rate:'25/1'},audio:[]});
        if(url==='/nvr/auth/status')return reply({active:window.session});
        if(url==='/nvr/auth/login'){window.loginAttempts++;window.session=true;return reply({ok:true});}
        if(url==='/nvr/system/services'){if(window.down>0){window.down--;return reply({},502);}if(window.job.state==='queued'&&++window.jobReads>=2)window.job={...window.job,state:'succeeded',updated:Date.now()/1000-20,message:'Mock recovery confirmed'};return reply({...window.job,backendVersion:"3.1.7",mediamtxVersion:window.mtxVersion,viewerPasswordEditable:window.viewerEditable});}
        if(url==='/nvr/config/export'){
            window.backupWrites.push(JSON.parse(opts.body));
            return reply({format:'mini-nvr-unencrypted-v1',data:{version:2}});
        }
        if(url==='/nvr/config/import'){
            window.backupWrites.push(JSON.parse(opts.body));
            return reply({count:0});
        }
        if(url==='/nvr/config/viewer-password'){
            window.viewerWrites.push(JSON.parse(opts.body));
            return reply({ok:true});
        }
        if(url==='/nvr/system/maintenance/acknowledge'){
            const body=JSON.parse(opts.body);
            if(body.id!==window.job.id||body.confirm!=='ACKNOWLEDGE MAINTENANCE')return reply({},409);
            window.acknowledgements++;
            window.job={state:'acknowledged',cooldownSeconds:0};
            return reply(window.job);
        }
        if(url==='/nvr/system/restart'){const body=JSON.parse(opts.body);window.calls.push(body);await new Promise(r=>setTimeout(r,300));if(window.rejectAction)return reply({error:'Denied by mock'},403);window.job={id:'a'.repeat(24),target:body.target,state:'queued',created:Date.now()/1000,updated:Date.now()/1000,message:'Queued'};window.down=1;window.jobReads=0;if(body.target==='backend')window.session=false;return reply(window.job,202);}
        return reply({active:true});};}''',fixture);page.add_script_tag(content=Path('web/nvr.js').read_text());page.wait_for_selector('.tile-status .tile-flag')
    for cancel in ('button', 'escape'):
        page.locator('#adminSession').click()
        page.locator('#adminInput').fill('lab-password')
        if cancel=='button':
            page.locator('#adminCancel').click()
        else:
            page.locator('#adminInput').press('Escape')
        page.wait_for_function('!document.getElementById("adminDialog").open')
        assert page.evaluate('loginAttempts')==0
    page.locator('#adminSession').click()
    page.locator('#adminInput').fill('lab-password')
    page.locator('#adminInput').press('Enter')
    page.wait_for_function('loginAttempts===1 && document.getElementById("adminSession").dataset.active==="1"')
    assert page.locator('#adminInput').input_value()==''
    print('PASS Admin confirmation: password + Enter submits; Cancel and Escape do not')
    page.locator('button[data-tab="system"]').click()
    page.wait_for_function('!document.getElementById("restartBackend").disabled')
    assert page.locator('#serviceBackendVersion').inner_text()=='3.1.7'
    page.locator('#checkNewVersion').click()
    page.wait_for_function('window.versionReads===1 && !document.getElementById("checkNewVersion").disabled')
    assert '3.4.1' in page.locator('#versionCheckResult').inner_text()
    page.locator('#uiLanguage').click()
    assert page.evaluate("uiTranslate('CAM01 HD: h264 · 640 × 360 · FPS 25/1 · SAR N/A · DAR N/A · Audio Không có track audio')").endswith('Audio No audio track')
    assert page.locator('#checkNewVersion').inner_text()=='Check new version'
    assert 'latest version' in page.locator('#versionCheckResult').inner_text()
    page.locator('#uiLanguage').click()
    page.evaluate("""async()=>{
        clearTimeout(statusRefreshTimer);
        window.truncatedStatus=true;
        await refreshStatus();
        if(state.status===null || uiAlerts.some(a=>a.key==='backend-offline'))throw Error('First transient failure marked offline');
        await refreshStatus();
        if(state.status===null)throw Error('Second transient failure marked offline');
        await refreshStatus();
        if(state.status!==null || uiAlerts.filter(a=>a.key==='backend-offline').length!==1 || uiAlerts.some(a=>a.key.startsWith('err:HTTP')))throw Error('Alert count');
        window.truncatedStatus=false;
        await refreshStatus();
        if(!state.status || uiAlerts.some(a=>a.key==='backend-offline'))throw Error('Recovery did not clear alert');
    }""")
    print('PASS status JSON retry, single alert, recovery and VI/EN version check')
    assert page.locator('#serviceMtxVersion').inner_text()=='v1.21.4'
    page.evaluate('window.mtxVersion=null; refreshServiceJob()')
    page.wait_for_function('document.getElementById("serviceMtxVersion").textContent==="—"')
    assert page.locator('#serviceBackendVersion').inner_text()=='3.1.7'
    assert page.locator('#restartMediaMTX').is_enabled()
    page.evaluate('window.mtxVersion="v1.22.0"; refreshServiceJob()')
    page.wait_for_function('document.getElementById("serviceMtxVersion").textContent==="v1.22.0"')
    page.on('dialog',lambda d:d.accept());page.locator('#restartBackend').click();page.wait_for_function('window.calls.length===1');assert page.locator('#restartMediaMTX').is_disabled();page.evaluate('document.getElementById("restartBackend").click();document.getElementById("restartMediaMTX").click()');page.wait_for_function('document.getElementById("serviceJobStatus").dataset.state==="succeeded"',timeout=20000);page.wait_for_function('!document.getElementById("restartBackend").disabled');assert page.evaluate('calls.length')==1;assert page.locator('#adminSession').inner_text()=='Đăng nhập Admin';assert page.evaluate('calls[0].confirm')=='RESTART BACKEND';assert 'Mock recovery confirmed' in page.locator('#serviceJobStatus').inner_text();print('PASS mock Chromium: backend restart confirmation, both buttons disabled, no duplicate POST, temporary 502 recovery, Admin session reset')
    page.evaluate("""() => {
        window.job={...window.job, state:'succeeded', updated:Date.now()/1000+3600, cooldownSeconds:2};
        return refreshServiceJob();
    }""")
    assert page.locator('#restartBackend').is_disabled() and page.locator('#restartMediaMTX').is_disabled()
    assert '2 giây' in page.locator('#serviceBlockReason').inner_text()
    page.evaluate('window.job.cooldownSeconds=0; refreshServiceJob()')
    page.wait_for_function('!document.getElementById("restartBackend").disabled')
    assert page.locator('#restartMediaMTX').is_enabled()
    page.evaluate('window.job.state="unknown"; refreshServiceJob()')
    page.wait_for_function('document.getElementById("serviceJobStatus").dataset.state==="unknown"')
    assert page.locator('#restartBackend').is_disabled() and page.locator('#restartMediaMTX').is_disabled()
    assert page.locator('#serviceBlockReason').is_visible() and 'chưa rõ kết quả' in page.locator('#serviceBlockReason').inner_text()
    assert page.evaluate('calls.length')==1
    assert page.locator('#serviceAcknowledge').is_hidden()
    page.evaluate('window.job.canAcknowledge=true; refreshServiceJob()')
    page.locator('#serviceAcknowledge').click()
    page.locator('#adminInput').fill('lab-password')
    page.locator('#adminInput').press('Enter')
    page.wait_for_function('acknowledgements===1 && !document.getElementById("restartMediaMTX").disabled')
    assert page.evaluate('calls.length')==1
    print('PASS server-clock cooldown and App unlock without an extra restart request')
    page.locator('#systemSettings').click()
    assert page.locator('#viewerPasswordSettings input[type="password"]').count()==1
    attempts=page.evaluate('window.loginAttempts')
    page.locator('#newViewerPassword').fill('7')
    page.locator('#changeViewer').click()
    page.wait_for_function('viewerWrites.length===1 && document.getElementById("newViewerPassword").value===""')
    assert page.evaluate('viewerWrites[0]')=={'newPassword':'7'}
    assert page.evaluate('window.loginAttempts')==attempts
    page.evaluate('window.viewerEditable=false; refreshServiceJob()')
    page.wait_for_function('document.getElementById("viewerPasswordSettings").hidden')
    print('PASS one Viewer field, existing Admin session, and hidden on Ingress-only')
    with page.expect_download() as exported:
        page.locator('#exportConfig').click()
    assert exported.value.suggested_filename.endswith('-unencrypted.nvrbackup')
    assert page.evaluate('backupWrites[0]')=={'backupPassword':'','confirm':'EXPORT UNENCRYPTED'}
    plain={'format':'mini-nvr-unencrypted-v1','data':{'version':2}}
    page.locator('#importFile').set_input_files({'name':'fixture.nvrbackup','mimeType':'application/json',
                                                'buffer':json.dumps(plain).encode()})
    page.wait_for_function('backupWrites.length===2')
    assert page.evaluate('backupWrites[1]')=={'backup':plain,'backupPassword':'','confirm':'RESTORE'}
    encrypted={'format':'mini-nvr-encrypted-v1','data':'fixture'}
    page.locator('#importFile').set_input_files({'name':'fixture.nvrbackup','mimeType':'application/json',
                                                'buffer':json.dumps(encrypted).encode()})
    page.wait_for_function('document.activeElement.id==="backupPassword"')
    assert page.evaluate('backupWrites.length')==2
    print('PASS opt-in unencrypted export/download and import, encrypted file still requires password')
    page.evaluate('window.job={state:"running",id:"b".repeat(24),target:"mediamtx",message:"Running"};refreshServiceJob()');page.wait_for_function('document.getElementById("serviceJobStatus").dataset.state==="running"');assert page.locator('#restartBackend').is_disabled() and page.locator('#restartMediaMTX').is_disabled();page.set_viewport_size({'width':390,'height':844});page.evaluate('uiNav(true)');assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1');assert not errs,errs;print('PASS mock Chromium: external pending job blocks actions, compact mobile layout');b.close()
