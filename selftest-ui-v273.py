#!/usr/bin/env python3
"""Smart Playback browser DOM and player transition test using fake media player."""
import json, time, os
from pathlib import Path
from playwright.sync_api import sync_playwright

def stream(p,online,rec,tracks=[]):return {'path':p,'online':online,'record':rec,'recent':rec,'tracks':tracks,'state':'ONLINE' if online else 'IDLE','files':1,'bytes':1024,'last':time.time() if rec else None}
rows=[]
for i in range(1,11):
    c=f'cam{i:02d}';rows.append({'name':c,'label':c.upper(),'channel':str(i),'dynamic':True,'archived':False,'hasHD':True,'aspectRatioSD':'inherit','aspectRatioHD':'inherit','mode':'BOTH' if i==1 else 'SD','managed':'SD_EVENT_HD' if i<=2 else 'SD','bytes':2048,'quotaGiB':0,'streams':[stream(c,True,True,['H265','G711'] if i==1 else ['H265']),stream(c+'hd',i==1,i==1,['H265','G711'] if i==1 else [])]})
fixture={'time':time.time(),'host':'test','cpu':10,'cores':4,'ram':{'total':2048*1024**2,'used':1000*1024**2,'available':1048*1024**2},'swap':{'total':0,'used':0},'load':[.1,.2,.3],'uptime':200,'rootDisk':{'free':5*1024**3,'total':15*1024**3},'storageDisk':{'free':25*1024**3,'total':30*1024**3},'storageOK':True,'storagePath':'/mnt/sdcard/recordings','hardGiB':20,'settings':{'totalGiB':20,'defaultAspectRatio':'auto'},'totalBytes':20000,'fileCount':10,'protectedCount':0,'api':True,'cameras':rows,'lastQuota':'OK','lastMode':'OK','forecast':{},'events':{'sources':[{'id':'legacy','name':'DVR 1','connected':True,'enabled':True,'mapping':{'cam01':1}},{'id':'abcd12345678','name':'DVR 2','connected':False,'enabled':True,'mapping':{'cam02':1}}],'mapping':{'cam01':1,'cam02':1},'active':{'cam01':29},'cameras':{'cam01':{'sourceId':'legacy','sourceName':'DVR 1','connected':True,'active':29,'phase':'VMD'},'cam02':{'sourceId':'abcd12345678','sourceName':'DVR 2','connected':False,'active':0,'phase':'IDLE'}}}}
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=os.environ.get('CHROMIUM','/usr/bin/chromium'),headless=True,args=['--no-sandbox','--disable-dev-shm-usage']); page=b.new_page(viewport={'width':1360,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    html=Path('web/index.html').read_text().replace('<script defer src="/nvr.js"></script>','').replace('<link rel="stylesheet" href="/nvr.css">','')
    page.route("http://playback.test/**",lambda route:route.fulfill(body=html,content_type="text/html; charset=utf-8"))
    page.goto("http://playback.test/");page.add_style_tag(content=Path('web/nvr.css').read_text());page.evaluate('''(data)=>{
      window.fixture=data;window.calls=[];window.fakeTime=0;window.base=Date.now()/1000-300;const t=window.base;
      window.fetch=async (url,opts={})=>{const u=new URL(url,'http://test'),path=u.searchParams.get('path'),r=(id,start,duration)=>({id,start,duration,bytes:4096,playable:true});let out={active:true};
       if(u.pathname==='/nvr/status')out=data;
       if(u.pathname==='/nvr/timeline')out=path.endsWith('hd')?[r('hd',t+10,10)]:[r('sd',t,40)];
       if(u.pathname==='/nvr/events/history')out=[{start:t+10,end:t+20,provider:'software'},{start:t+30,end:t+32,provider:'isapi'}];
       if(u.pathname==='/nvr/calendar'){const day=new Date((t+7*3600)*1000).toISOString().slice(0,10);out={days:{[day]:{count:1,playable:1,first:t}},eventDays:[day]};}
       if(u.pathname==='/nvr/smart/step'){const body=JSON.parse(opts.body);window.calls.push(body);const start=Date.parse(body.start)/1000,hd=window.calls.length===2,stop=start+10;out={done:false,quality:hd?'HD':'SD',path:hd?'cam01hd':'cam01',start,end:stop,seek:0,cut:10,skipped:0,codec:'h264',videoOnly:true,url:'/mock.m3u8',segments:[{start,offset:0,duration:10}]};}
       return new Response(JSON.stringify(out),{status:200,headers:{'Content-Type':'application/json'}});
      };
      const v=document.querySelector('#player');Object.defineProperty(v,'currentTime',{get:()=>window.fakeTime,set:t=>window.fakeTime=t,configurable:true});v.canPlayType=()=>'';v.play=()=>Promise.resolve();v.pause=()=>{};v.load=()=>{window.fakeTime=0;};
      window.Hls=class{static Events={ERROR:'error',MANIFEST_PARSED:'ready'};static isSupported(){return true;}constructor(){this.cb={}}on(ev,fn){this.cb[ev]=fn}loadSource(){}attachMedia(){this.cb.ready()}destroy(){}};
    }''',fixture);page.add_script_tag(content=Path('web/nvr.js').read_text());page.wait_for_selector('.tile-status .tile-flag',timeout=5000)
    page.locator('button[data-tab="playback"]').click();page.evaluate('setSelected(window.base+12,true)');page.wait_for_function('state.rows.length===2');assert page.locator('#pbQuality').input_value()=='auto';assert page.locator('#rangesLayer .range.hd').count()==1 and page.locator('#rangesLayer .range.sd').count()==1;assert page.locator('#tlDownloads').count()==0 and page.locator('#downloadSegment').count()==0;assert page.locator('[data-sub="pb-gallery"]').count()==0
    page.locator('#pbTabSegments').click();assert page.locator('#segmentRows tr').count()==2;assert page.locator('#segmentRows tr[data-playable="1"]').count()==2;assert page.locator('#segmentRows').get_by_role('button',name='Chọn').count()==0;assert [link.split('/file/',1)[1] for link in page.locator('#segmentRows .seg-dl-btn').evaluate_all('(items)=>items.map(a=>a.href)')]==['sd?download=1','sd/compatible','hd?download=1','hd/compatible'];assert page.locator('#segmentRows .seg-st-icon.ok').count()==2;assert page.evaluate("document.querySelector('#pbSegmentsPane').scrollWidth <= document.querySelector('#pbSegmentsPane').clientWidth + 1");page.locator('#segmentRows tr').last.click();assert abs(page.evaluate('state.selected') - page.evaluate('window.base+10')) < 1;page.locator('#pbTabEvents').click()
    page.locator('#openCalendar').click();page.wait_for_selector('.cal-dots');assert page.locator('.cal-dots .green').count()==1 and page.locator('.cal-dots .blue').count()==1;page.locator('#openCalendar').click()
    page.locator('#pbProvider').select_option('software');assert page.locator('#eventRows button').count()==1
    page.evaluate('setSelected(window.base+1)');page.locator('#playVod').click();page.wait_for_function('state.smart?.step?.quality==="SD"');assert page.locator('#playingQuality').inner_text()=='AUTO → SD';page.evaluate('window.fakeTime=10;document.querySelector("#player").dispatchEvent(new Event("timeupdate"))');page.wait_for_function('state.smart?.step?.quality==="HD"');assert page.locator('#playingQuality').inner_text()=='AUTO → HD';page.evaluate('window.fakeTime=10;document.querySelector("#player").dispatchEvent(new Event("ended"))');page.wait_for_function('window.calls.length===3 && state.smart?.step?.quality==="SD"');assert page.locator('#playingQuality').inner_text()=='AUTO → SD'
    page.locator('#stopPlayback').click();assert page.evaluate('state.smart===null');page.locator('#pbQuality').select_option('hd');page.wait_for_function('state.rows.length===1 && state.rows[0].quality==="hd"');assert page.locator('#rangesLayer .range.hd').count()==1
    page.locator('#pbQuality').select_option('auto');page.wait_for_function('state.rows.length===2');page.locator('#pbOptsBtn').click();page.locator('#skipGaps').uncheck();page.evaluate('setSelected(window.base-2)');assert not errors,errors
    print('PASS Chromium mock: Auto default, dual timeline, HD download, combined calendar, event filter, SD-HD-SD chain, stop, manual HD, strict gap')
    b.close()
