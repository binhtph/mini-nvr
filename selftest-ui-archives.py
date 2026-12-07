"""Mobile archive controls with mocked status and Admin APIs."""

import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


namespace={}
exec(Path('selftest-ui.py').read_text().split('with sync_playwright() as p:')[0],namespace)
names=['NAS fixture','Drive fixture','S3 fixture']
ids=['a'*32,'b'*32,'c'*32]
destinations=[{'id':uid,'label':name,'kind':kind,'status':'connected','managedBytes':4096,
               'quotaBytes':8192,'capacity':None,'pending':1,'pendingBytes':1024,'stale':False}
              for uid,name,kind in zip(ids,names,['nas','drive','s3'])]


def mock(route):
    path=route.request.url.split('nvr.test',1)[1]
    if path in ('/','/nvr.js','/nvr.css'):
        name='web/'+('index.html' if path=='/' else path[1:])
        mime={'/':'text/html','/nvr.js':'text/javascript','/nvr.css':'text/css'}[path]
        route.fulfill(body=Path(name).read_bytes(),content_type=mime+'; charset=utf-8')
    elif path=='/nvr/status':
        route.fulfill(json={**namespace['fixture'],'archiveStorage':destinations})
    elif path=='/nvr/advanced' and route.request.post_data_json.get('action')=='archive-settings':
        route.fulfill(json={'providers':['nas','s3','smb','drive'],'destinations':[
            {'id':ids[0],'kind':'nas','managed':True,'label':names[0],'mount':'/mnt/fixture','source':'test.example.invalid:/fixture',
             'backup_enabled':True,'types':['sd'],'secretSet':{}}]})
    else:
        route.fulfill(json={'active':True})


with sync_playwright() as playwright:
    browser=playwright.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox'])
    for width in (360,390):
        page=browser.new_page(viewport={'width':width,'height':844})
        errors=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.route('http://nvr.test/**',mock)
        page.goto('http://nvr.test/')
        expect(page.locator('.archive-footer button')).to_have_count(4)
        expect(page.locator('.archive-footer .pill').first).to_have_text('Đã kết nối')
        page.locator('.archive-footer button').filter(has_text='NAS fixture').click()
        expect(page.locator('#archive-summary-'+ids[0])).to_be_visible()
        page.locator('#archive-summary-'+ids[0]+' button').first.click()
        expect(page.locator('#archiveDestinations input[name=label]')).to_have_value('NAS fixture')
        expect(page.locator('#archiveDestinations input[name=mount]')).to_have_value('/mnt/fixture')
        page.locator('#archiveDestinations select[name=id]').select_option('')
        page.locator('#archiveDestinations select[name=kind]').select_option('drive')
        expect(page.locator('#archiveDestinations input[name=clientSecret]')).to_have_attribute('type','password')
        assert page.evaluate('document.documentElement.scrollWidth === window.innerWidth')
        page.locator('#uiLanguage').click()
        expect(page.locator('#archiveDestinations summary')).to_have_text('Video backup destinations')
        expect(page.locator('.archive-footer .pill').first).to_have_text('Online')
        assert not errors,errors
        page.close()
    browser.close()
print('PASS archive storage cards, destination editor and VI/EN at 360/390 px (mock API)')
