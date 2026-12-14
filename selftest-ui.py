#!/usr/bin/env python3
"""Optional Chromium/Playwright DOM test with mock API. No real network/camera playback."""
import json, time, os
from pathlib import Path
from playwright.sync_api import expect, sync_playwright

def stream(p,online,rec,tracks=[]):return {'path':p,'online':online,'record':rec,'recent':rec,'tracks':tracks,'state':'ONLINE' if online else 'IDLE','files':1,'bytes':1024,'last':time.time() if rec else None}
rows=[]
for i in range(1,11):
    c=f'cam{i:02d}';rows.append({'name':c,'label':c.upper(),'channel':str(i),'dynamic':True,'archived':False,'hasHD':True,'aspectRatioSD':'inherit','aspectRatioHD':'inherit','mode':'BOTH' if i==1 else 'SD','managed':'SD_EVENT_HD' if i<=2 else 'SD','bytes':2048,'quotaGiB':0,'streams':[stream(c,True,True,['H265','G711'] if i==1 else ['H265']),stream(c+'hd',i==1,i==1,['H265',{'codec':'MPEG-4 Audio'}] if i==1 else [])]})
fixture={'time':time.time(),'host':'test','cpu':10,'cores':4,'ram':{'total':2048*1024**2,'used':1000*1024**2,'available':1048*1024**2},'swap':{'total':0,'used':0},'load':[.1,.2,.3],'uptime':200,'rootDisk':{'free':5*1024**3,'total':15*1024**3},'storageDisk':{'free':25*1024**3,'total':30*1024**3},'storageOK':True,'storagePath':'/mnt/sdcard/recordings','hardGiB':20,'settings':{'totalGiB':20,'defaultAspectRatio':'auto'},'totalBytes':20000,'fileCount':10,'protectedCount':0,'api':True,'cameras':rows,'lastQuota':'OK','lastMode':'OK','forecast':{},'events':{'sources':[{'id':'legacy','name':'DVR 1','connected':True,'enabled':True,'mapping':{'cam01':1}},{'id':'abcd12345678','name':'DVR 2','connected':False,'enabled':True,'mapping':{'cam02':1}}],'mapping':{'cam01':1,'cam02':1},'active':{'cam01':29},'cameras':{'cam01':{'sourceId':'legacy','sourceName':'DVR 1','connected':True,'active':29,'phase':'VMD'},'cam02':{'sourceId':'abcd12345678','sourceName':'DVR 2','connected':False,'active':0,'phase':'IDLE'}}}}
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage']); page=b.new_page(viewport={'width':1440,'height':1000});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    html=Path('web/index.html').read_text().replace('<script defer src="/nvr.js"></script>','').replace('<link rel="stylesheet" href="/nvr.css">','')
    page.set_content(html);page.add_style_tag(content=Path('web/nvr.css').read_text());page.evaluate('(data)=>{window.fixture=data;window.fetch=async (url,opts)=>new Response(JSON.stringify(url.endsWith("/status")?window.fixture:{active:true}),{status:200,headers:{"Content-Type":"application/json"}})}',fixture);page.add_script_tag(content=Path('web/nvr.js').read_text());page.wait_for_selector('.tile-status .tile-flag',timeout=5000)
    assert page.locator('.tile-status').inner_text().find('MOT')>=0,page.locator('.tile-status').inner_text()
    assert page.locator('.tile-status .tile-flag.ok').count()>=2
    badge = page.locator('.tile-status .tile-flag.off:text-is("AUD")')
    expect(badge).to_have_attribute('title', 'SD · Codec nguồn G.711 · Âm thanh chưa phát')
    page.locator('#liveQuality').click()
    expect(badge).to_have_attribute('title', 'HD · Codec nguồn AAC · Âm thanh chưa phát')
    page.locator('#uiLanguage').click()
    expect(badge).to_have_attribute('aria-label', 'HD · Source codec AAC · Audio not playing')
    page.locator('#uiLanguage').click()
    expect(badge).to_have_attribute('title', 'HD · Codec nguồn AAC · Âm thanh chưa phát')
    page.locator('#liveQuality').click()
    assert 'REC SD+HD' in page.locator('.tile-status').inner_text()
    assert 'EVT ?' in page.locator('.tile-status').inner_text()
    audio = page.locator('#liveAudio')
    expect(audio).not_to_have_class('audio-active')
    idle_color = audio.evaluate("(button) => getComputedStyle(button).color")
    page.evaluate("""() => {
        const fallback=window.fetch;
        window.fetch=(url, options)=>{
            if (url==='/nvr/audio/start') {
                return Promise.resolve(new Response(JSON.stringify({path:'mini_nvr_audio',token:'fixture-relay'})));
            }
            return fallback(url,options);
        };
    }""")
    audio.click()
    expect(audio).to_have_class('audio-active')
    expect(audio).to_have_text('Tắt audio relay')
    assert audio.evaluate("(button) => getComputedStyle(button).color") != idle_color
    relay_frame = page.locator('#liveGrid iframe').first
    relay_frame.evaluate("frame => { frame.dataset.relayMarker='kept'; }")
    page.locator('button[data-layout="4"]').click()
    expect(page.locator('#liveGrid iframe')).to_have_count(4)
    expect(relay_frame).to_have_attribute('data-relay-marker','kept')
    expect(audio).to_have_class('audio-active')
    page.locator('#liveGrid iframe').nth(1).evaluate("frame => { frame.dataset.relayMarker='peer'; }")
    audio.click()
    expect(page.locator('#liveGrid iframe').nth(1)).to_have_attribute('data-relay-marker','peer')
    expect(audio).not_to_have_class('audio-active')
    page.locator('button[data-layout="1"]').click()
    expect(audio).to_have_text('Audio thông minh')
    expect(audio).to_have_css('color',idle_color)
    page.locator('button[data-layout="9"]').click();assert page.locator('.tile').count()==9
    expect(badge).to_have_count(1)
    page.evaluate('window.fixture.cameras[0].streams[0].tracks=["H265"]; refreshStatus()')
    expect(badge).to_have_count(0)
    page.evaluate('window.fixture.cameras[0].streams[0].tracks=["H265","G722"]; refreshStatus()')
    expect(badge).to_have_attribute('title', 'SD · Codec nguồn G.722 · Âm thanh chưa phát')
    assert page.locator('.tile-status').nth(1).inner_text().find('FB')>=0
    tile = page.locator('.tile').first
    tile_box = tile.bounding_box()
    expand_box = tile.locator('.tilehead > button').bounding_box()
    assert abs(tile_box['x'] + tile_box['width'] - (expand_box['x'] + expand_box['width']) - 8) < 1
    assert abs(tile_box['y'] + tile_box['height'] - (expand_box['y'] + expand_box['height']) - 8) < 1
    assert page.locator('.tile-status').first.evaluate('(e)=>getComputedStyle(e).gridRowStart')=='2'
    page.evaluate('document.querySelector(".tile iframe").dataset.marker="preserve";window.fixture.events.cameras.cam01.phase="POST";refreshStatus()');page.wait_for_function('document.querySelector(".tile-status").innerText.includes("POST")');assert page.locator('.tile iframe').first.get_attribute('data-marker')=='preserve'
    page.evaluate('window.fixture.events.cameras.cam01={...window.fixture.events.cameras.cam01,active:0,health:{state:"DVR_OFF",motion:false,center:true,schedule:"ALWAYS",reason:"Motion OFF"},fallback:true};window.fixture.cameras[0].streams[1].recent=false;refreshStatus()');page.wait_for_function('document.querySelector(".tile-status").innerText.includes("EVT DIS")');assert 'REC SD' in page.locator('.tile-status').first.inner_text() and 'WAIT HD' in page.locator('.tile-status').first.inner_text() and 'FB' in page.locator('.tile-status').first.inner_text();assert page.locator('.tile iframe').first.get_attribute('data-marker')=='preserve'
    page.evaluate('window.fixture.events.cameras.cam01={...window.fixture.events.cameras.cam01,health:{state:"READY",motion:true,center:true,schedule:"ALWAYS"},fallback:false};window.fixture.cameras[0].streams[1].record=false;refreshStatus()');page.wait_for_function('document.querySelector(".tile-status").innerText.includes("EVT RDY")');assert 'WAIT HD' not in page.locator('.tile-status').first.inner_text()
    page.locator('#liveFilter').select_option('event');assert page.locator('.tile').count()==2
    page.locator('#liveFilterMoreBtn').click();page.locator('#liveSource').select_option('abcd12345678');page.locator('#applyLiveFilter').click();assert page.locator('.tile').count()==1 and 'FB' in page.locator('.tile-status').inner_text()
    assert page.locator('#liveGrid').get_attribute('data-layout')=='1'
    page.locator('#stopLive').click();expect(page.locator('#stopLive')).to_have_attribute('data-stopped','1');assert page.locator('.tile').count()==0
    page.locator('#stopLive').click();expect(page.locator('#stopLive')).to_have_attribute('data-stopped','0');assert page.locator('.tile').count()==1
    page.locator('button[data-tab="cameras"]').click();page.locator('[data-subtab="cameras"] [data-sub="cam-events"]').click();assert page.locator('.event-source-row').count()==2
    assert page.locator('#eventHealthRows tr').count()==2
    assert 'ALWAYS' in page.locator('#eventHealthRows').inner_text()
    # Provider controls + header refresh are tested without sending production credentials.
    page.locator('#eventNew').click();page.locator('#eventProvider').select_option('software');assert page.locator('#extraFps').is_visible() and page.locator('#extraROI').is_visible() and not page.locator('#eventUrl').is_visible()
    page.locator('#eventProvider').select_option('homeassistant');assert page.locator('#eventUrl').is_visible() and page.locator('#extraOn').is_visible() and not page.locator('#extraFps').is_visible()
    page.locator('#eventProvider').select_option('onvif');assert page.locator('#extraNat').is_visible() and page.locator('#extraTopic').is_visible()
    page.locator('#eventProvider').select_option('mqtt');assert page.locator('#eventOn').input_value()=='ON'
    page.locator('#eventProvider').select_option('webhook');page.locator('#eventTokenGenerate').click();assert len(page.locator('#eventPass').input_value())==64
    assert page.locator('#manualCamera option').count()==2
    page.evaluate('refreshStatus()');page.wait_for_timeout(200);assert page.locator('#manualCamera option').count()==2
    assert not errors,errors
    print('PASS Chromium mock DOM: AUD codec (SD/HD, VI/EN), video-only tiles, 8-camera header, per-source fallback, refresh preserves iframe, filters, source list')
    page.close()

    # Render the actual player URLs and distinguish a background tab from leaving Live.
    page=b.new_page(viewport={'width':390,'height':844})
    def route_live(route):
        path=route.request.url.removeprefix('http://localhost:8088').split('?')[0]
        if path=='/':
            route.fulfill(body=Path('web/index.html').read_text(encoding='utf-8'),content_type='text/html; charset=utf-8')
        elif path in ('/nvr.js','/nvr.css'):
            route.fulfill(path='web'+path)
        elif path=='/nvr/status':
            route.fulfill(json=fixture)
        elif path.startswith('/nvr/'):
            route.fulfill(json={})
        else:
            route.fulfill(body='')
    page.route('http://localhost:8088/**',route_live)
    page.goto('http://localhost:8088/')
    page.locator('#liveProtocol').select_option('hls')
    frames=page.locator('#liveGrid iframe')
    expect(frames).to_have_count(1)
    assert '/live/cam01/' in frames.first.get_attribute('src')
    page.locator('#liveQuality').click()
    assert '/live/cam01hd/' in frames.first.get_attribute('src')
    frames.first.evaluate("frame => { frame.dataset.marker='same-player'; }")
    page.locator('#liveFilterMoreBtn').click()
    expect(page.locator('#liveKeepHD')).to_have_count(0)
    page.locator('#applyLiveFilter').click()
    expect(frames.first).to_have_attribute('data-marker','same-player')
    page.evaluate("Object.defineProperty(document,'hidden',{value:true,configurable:true});document.dispatchEvent(new Event('visibilitychange'));")
    expect(frames.first).to_have_attribute('data-marker','same-player')
    page.evaluate("delete document.hidden;document.dispatchEvent(new Event('visibilitychange'));")
    for layout, count in ((4,4),(9,9),(12,10),(4,4),(1,1)):
        page.locator(f'button[data-layout="{layout}"]').click()
        expect(frames).to_have_count(count)
        expect(frames.first).to_have_attribute('data-marker','same-player')
    page.locator('#liveNext').click()
    assert '/live/cam02hd/' in frames.first.get_attribute('src')
    page.locator('#stopLive').click()
    expect(frames).to_have_count(0)
    page.locator('#stopLive').click()
    expect(frames).to_have_count(1)
    page.evaluate("window.dispatchEvent(new PageTransitionEvent('pagehide'))")
    expect(frames).to_have_count(0)
    print('PASS removed HD toggle, preserved SD/HD players and audio across layouts, background tab, Stop and page close')
    b.close()
