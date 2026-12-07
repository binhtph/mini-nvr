"""Mobile archive controls with mocked status and Admin APIs."""

import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


namespace={}
exec(Path('selftest-ui.py').read_text().split('with sync_playwright() as p:')[0],namespace)
names=['NAS fixture','Drive fixture','S3 fixture','SMB fixture','Old NAS']
ids=['a'*32,'b'*32,'c'*32,'d'*32,'old-nas']
kinds=['nas','drive','s3','smb','nas']
destinations=[{'id':uid,'label':name,'kind':kind,'managed':uid!='old-nas',
               'status':'connected','managedBytes':4096,'quotaBytes':8192,
               'capacity':None,'pending':1,'pendingBytes':1024,'stale':False}
              for uid,name,kind in zip(ids,names,kinds)]
destinations[0]['capacity']={'free':5*1024**3,'total':8*1024**3}
destinations[2].update(managedBytes=2048,quotaBytes=16384,pending=2,pendingBytes=3072)
settings=[
    {**destinations[0],'mount':'/mnt/fixture','source':'test.example.invalid:/fixture',
     'backup_enabled':True,'types':['sd'],'secretSet':{}},
    {**destinations[1],'clientId':'fixture.apps.googleusercontent.com',
     'redirectUri':'http://localhost:8088/nvr/archive/oauth','backup_enabled':True,
     'types':['sd'],'secretSet':{'clientSecret':True}},
    *destinations[2:],
]
legacy={'kind':'nas','mount':'/mnt/old-fixture','source':'test.example.invalid:/old',
        'cameras':[],'enabled':True}


def mock(route):
    path=urlsplit(route.request.url).path
    pages=('/','/gateway/nvr/','/api/hassio_ingress/fixture-session/')
    if path in (*pages,'/nvr.js','/nvr.css'):
        name='web/'+('index.html' if path in pages else path[1:])
        mime='text/html' if path in pages else {'/nvr.js':'text/javascript','/nvr.css':'text/css'}[path]
        route.fulfill(body=Path(name).read_bytes(),content_type=mime+'; charset=utf-8')
    elif path=='/nvr/status':
        route.fulfill(json={**namespace['fixture'],'archiveStorage':destinations})
    elif path=='/nvr/advanced' and route.request.post_data_json.get('action')=='archive-settings':
        route.fulfill(json={'providers':['nas','s3','smb','drive'],'destinations':settings})
    elif path=='/nvr/advanced' and route.request.post_data_json.get('action')=='archive-save':
        route.fulfill(json={'id':ids[1]})
    elif path=='/nvr/advanced' and route.request.post_data_json.get('action') in ('section','save-section'):
        request=route.request.post_data_json
        assert request['scope']=='nas'
        config={'archives':{'old-nas':legacy}}
        if request['action']=='save-section':
            assert request['revision']=='fixture-revision'
            assert set(request['config']['archives'])=={'old-nas'}
            config=request['config']
        route.fulfill(json={'config':config,'revision':'fixture-revision'})
    else:
        route.fulfill(json={'active':True})


def show_system(page):
    entry=page.locator('[data-tab=system]')
    if not entry.is_visible():
        page.locator('#uiNavToggle').click()
    entry.click()


def refresh_status(page):
    page.wait_for_function('() => !refreshing && window.refreshStatus().then(() => true)')


with sync_playwright() as playwright:
    browser=playwright.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),args=['--no-sandbox'])
    for width in (360,390,1440):
        page=browser.new_page(viewport={'width':width,'height':844})
        errors=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.route('http://nvr.test/**',mock)
        page.goto('http://nvr.test/')
        expect(page.locator('#adminSession')).to_have_attribute('data-active','1')
        assert page.locator('[data-heading-icon]').count()==38
        assert page.evaluate("""Array.from(document.querySelectorAll('h2,h3,h4,summary'))
            .every(heading => heading.querySelector(':scope > svg.ui-heading-icon[aria-hidden=true]'))""")
        footer=page.locator('footer')
        expect(footer.locator('#footerVersion')).to_be_visible()
        expect(footer.locator('.archive-footer')).to_have_count(0)
        for label in (*names,'Kho cục bộ'):
            expect(footer).not_to_contain_text(label)
        show_system(page)
        expect(page.locator('#systemOverview')).to_have_attribute('aria-pressed','true')
        local=page.locator('#systemLocalStorage')
        expect(local).to_contain_text('Kho cục bộ')
        expect(local).to_contain_text('19.5 KiB / 20 GiB')
        expect(local).to_contain_text('25.00 GiB')
        expect(local).to_contain_text('Storage Guard OK')
        expect(local).to_contain_text(namespace['fixture']['storagePath'])
        expect(page.locator('#archiveSystem .archive-summary-card')).to_have_count(5)
        nas_card=page.locator('#archive-summary-'+ids[0])
        s3_card=page.locator('#archive-summary-'+ids[2])
        drive_card=page.locator('#archive-summary-'+ids[1])
        expect(nas_card).to_contain_text('NVR 4.0 KiB / 8.0 KiB')
        expect(s3_card).to_contain_text('NVR 2.0 KiB / 16.0 KiB')
        expect(drive_card).to_contain_text('Google Drive · Drive fixture')
        expect(drive_card).to_contain_text('Đã kết nối')
        expect(s3_card).to_contain_text('Chưa có số liệu nhà cung cấp')
        expect(s3_card).to_contain_text('Đang chờ sao lưu 2 · 3.0 KiB')
        expect(nas_card).to_contain_text('Còn trống theo nhà cung cấp 5.00 GiB')
        expect(page.locator('#pbArchiveSource option').filter(has_text='S3 fixture')).to_have_count(1)
        page.locator('#systemLogsView').click()
        refresh_status(page)
        expect(local).to_be_hidden()
        expect(s3_card).to_be_hidden()
        page.locator('#systemOverview').click()
        expect(local).to_be_visible()
        expect(s3_card).to_be_visible()
        assert page.evaluate('document.documentElement.scrollWidth === window.innerWidth')
        nas_card.get_by_role('button',name='Đích sao lưu video').click()
        editor=page.locator('#archiveDestinations')
        rows=editor.locator('.archive-destination')
        expect(rows).to_have_count(6)
        expect(rows.locator(':scope > summary svg[data-provider=nas]')).to_have_count(2)
        colors=[
            rows.locator(f':scope > summary svg[data-provider={provider}]').first.evaluate(
                "(icon) => getComputedStyle(icon).color")
            for provider in kinds[:4]
        ]
        assert len(set(colors))==4
        expect(editor.locator('input[name=label]')).to_have_value('NAS fixture')
        expect(editor.locator('input[name=mount]')).to_have_value('/mnt/fixture')
        expect(editor.locator('input[name=quota]')).to_be_hidden()
        expect(page.locator('[data-dest-editor]:visible')).to_have_count(0)

        rows.locator(':scope > summary').filter(has_text='Drive fixture').press('Enter')
        expect(editor.get_by_role('button',name='Kết nối Google Drive')).to_be_visible()
        expect(editor.locator('input[name=clientSecret]')).to_be_hidden()
        editor.get_by_text('Cấu hình OAuth',exact=True).click()
        expect(editor.locator('input[name=clientSecret]')).to_have_attribute('type','password')
        expect(editor.locator('input[name=clientSecret]')).to_have_value('')
        expect(editor.locator('.archive-destination[open]')).to_have_count(1)
        with page.expect_request(lambda req: req.url.endswith('/nvr/advanced') and
                                 req.post_data_json.get('action')=='archive-save') as request:
            editor.locator('.archive-form').get_by_role('button',name='Lưu cấu hình').click()
        data=request.value.post_data_json
        assert data['name']==ids[1] and data['config']['clientSecret']==''
        assert data['config']['types']==['sd'] and data['config']['backup_enabled']
        expect(editor.get_by_text('Cấu hình OAuth',exact=True)).to_be_visible()
        expect(editor.locator('input[name=clientSecret]')).to_be_hidden()

        rows.locator(':scope > summary').filter(has_text='Old NAS').click()
        old=editor.locator('[data-dest-editor=nas]')
        expect(old.locator('[data-field=mount]')).to_have_value('/mnt/old-fixture')
        old.locator('[data-field=mount]').fill('/mnt/changed')
        page.once('dialog',lambda dialog:dialog.accept())
        with page.expect_request(lambda req: req.url.endswith('/nvr/advanced') and
                                 req.post_data_json.get('action')=='save-section') as saved:
            old.locator('[data-save]').click()
        assert saved.value.post_data_json['config']['archives']['old-nas']['mount']=='/mnt/changed'
        expect(old).not_to_have_attribute('inert','')
        expect(old.locator('[data-badge]')).to_have_text('Đã bật')
        assert page.evaluate('document.documentElement.scrollWidth === window.innerWidth')

        rows.locator(':scope > summary').filter(has_text='Thêm đích sao lưu').click()
        editor.locator('select[name=kind]').select_option('drive')
        expect(editor.locator('input[name=clientSecret]')).to_be_visible()
        expect(editor.locator('input[name=clientSecret]')).to_have_attribute('type','password')
        form=editor.locator('.archive-form')
        file=form.get_by_label('Nhập cấu hình OAuth từ JSON')
        upload_result=form.locator('.archive-oauth-result')
        form.locator('input[name=folderId]').fill('fixture_folder')
        form.locator('input[name=label]').fill('Drive JSON fixture')
        writes=[]
        page.on('request',lambda req: writes.append(req.post_data_json.get('action'))
                if req.url.endswith('/nvr/advanced') and req.method=='POST' else None)

        def upload(payload):
            file.set_input_files({'name':'oauth-fixture.json','mimeType':'application/json','buffer':payload})

        upload(b'{"installed":{"client_id":"other","client_secret":"example"}}')
        expect(upload_result).to_contain_text('Web application')
        expect(form.locator('input[name=clientId]')).to_have_value('')
        upload(b'x'*65537)
        expect(upload_result).to_contain_text('64 KiB')
        upload(b'{broken')
        expect(upload_result).to_contain_text('Web application')
        client={'client_id':'json-fixture.apps.googleusercontent.com','client_secret':'dummy-client-secret',
                'auth_uri':'https://unused.example.invalid/auth',
                'redirect_uris':['https://not-used.example.invalid/other','http://localhost:8088/nvr/archive/oauth']}
        upload(json.dumps({'web':client}).encode())
        expect(form.locator('input[name=clientId]')).to_have_value(client['client_id'])
        expect(form.locator('input[name=clientSecret]')).to_have_value(client['client_secret'])
        expect(form.locator('input[name=redirectUri]')).to_have_value(client['redirect_uris'][1])
        expect(form.locator('input[name=folderId]')).to_have_value('fixture_folder')
        assert not writes,writes

        client['redirect_uris']=['https://nvr-fixture.example.invalid/nvr/archive/oauth',
                                 'https://other-fixture.example.invalid/ingress/example/nvr/archive/oauth']
        upload(json.dumps({'web':client}).encode())
        expect(form.locator('input[name=redirectUri]')).to_have_value('')
        form.get_by_role('button',name='Lưu cấu hình').click()
        expect(editor.get_by_text('Nhập hoặc chọn URI chuyển hướng trước khi lưu.',exact=True)).to_be_visible()
        assert not writes,writes
        form.get_by_label('Chọn URI đã đăng ký').select_option(client['redirect_uris'][1])
        expect(form.locator('input[name=redirectUri]')).to_have_value(client['redirect_uris'][1])
        assert page.evaluate('''() => !Object.values(localStorage).some(value => value.includes('dummy-client-secret'))
            && !Object.values(sessionStorage).some(value => value.includes('dummy-client-secret'))''')

        expect(editor.locator('input[name=quota]')).to_be_hidden()
        editor.get_by_text('Phạm vi và chính sách sao lưu',exact=True).click()
        expect(editor.locator('input[name=autoCleanup]')).to_be_disabled()
        editor.locator('select[name=deleteMode]').select_option('trash')
        expect(editor.locator('input[name=autoCleanup]')).to_be_enabled()
        assert page.evaluate('document.documentElement.scrollWidth === window.innerWidth')
        page.locator('#uiLanguage').click()
        expect(editor.locator(':scope > h3')).to_have_text('Video backup destinations')
        expect(editor.get_by_text('Backup scope and policy',exact=True)).to_be_visible()
        expect(form.get_by_label('Import OAuth settings from JSON')).to_be_visible()
        with page.expect_request(lambda req: req.url.endswith('/nvr/advanced') and
                                 req.post_data_json.get('action')=='archive-save') as submitted:
            form.get_by_role('button',name='Save settings',exact=True).click()
        data=submitted.value.post_data_json['config']
        assert data['redirectUri']==client['redirect_uris'][1] and data['clientSecret']==client['client_secret']
        assert data['folderId']=='fixture_folder' and 'auth_uri' not in data and 'file' not in data
        show_system(page)
        expect(local).to_contain_text('Local storage')
        expect(s3_card).to_contain_text('Online')
        if width==390:
            original=dict(destinations[2])
            try:
                destinations[2].update(status='error',stale=True)
                refresh_status(page)
                expect(s3_card).to_contain_text('Stale')
                destinations[2].update(status='error',stale=False)
                refresh_status(page)
                expect(s3_card).to_contain_text('Error')
                expect(s3_card).not_to_contain_text('Stale')
            finally:
                destinations[2].update(original)
        assert not errors,errors
        page.close()

    for url,expected in (
        ('https://nvr.example.com:9443/gateway/nvr/?page=storage#fixture',
         'https://nvr.example.com:9443/gateway/nvr/nvr/archive/oauth'),
        ('http://localhost:32770/','http://localhost:32770/nvr/archive/oauth'),
        ('http://[::1]:8088/','http://[::1]:8088/nvr/archive/oauth'),
        ('http://nvr.example.com/',''),
        ('https://192.0.2.10/',''),
        ('https://ha.example.com/api/hassio_ingress/fixture-session/',''),
    ):
        page=browser.new_page(viewport={'width':1280,'height':844})
        loads=[]
        page.on('request',lambda req: loads.append(req.post_data_json.get('action'))
                if req.url.endswith('/nvr/advanced') and req.method=='POST' else None)
        page.route('**/*',mock)
        page.goto(url)
        expect(page.locator('#adminSession')).to_have_attribute('data-active','1')
        page.locator('[data-tab=configuration]').click()
        page.locator('[data-config=storage]').click()
        editor=page.locator('#archiveDestinations')
        expect(editor.locator('.archive-destination')).to_have_count(6)
        expect(editor.locator('.archive-destination[open]')).to_have_count(0)
        assert loads.count('archive-settings')==1
        editor.locator('.archive-destination > summary').filter(has_text='Drive fixture').click()
        editor.get_by_text('Cấu hình OAuth',exact=True).click()
        expect(editor.locator('input[name=redirectUri]')).to_have_value('http://localhost:8088/nvr/archive/oauth')
        editor.locator('.archive-destination > summary').filter(has_text='Thêm đích sao lưu').click()
        editor.locator('select[name=kind]').select_option('drive')
        callback=editor.locator('input[name=redirectUri]')
        expect(callback).to_have_value(expected)
        if url.startswith('https://nvr.example.com:'):
            file=editor.get_by_label('Nhập cấu hình OAuth từ JSON')
            other='https://other.example.com/nvr/archive/oauth'
            client={'client_id':'test-web.apps.googleusercontent.com','client_secret':'synthetic-secret',
                    'redirect_uris':[other]}

            def import_client():
                file.set_input_files({'name':'oauth-fake.json','mimeType':'application/json',
                                      'buffer':json.dumps({'web':client}).encode()})

            import_client()
            expect(editor.locator('.archive-oauth-result')).to_contain_text('chưa có trong danh sách JSON')
            expect(callback).to_have_value(expected)
            editor.get_by_label('Chọn URI đã đăng ký').select_option(other)
            expect(callback).to_have_value(other)
            client['redirect_uris']=[expected,'https://second.example.com/nvr/archive/oauth']
            import_client()
            expect(callback).to_have_value(expected)
            expect(editor.locator('.archive-oauth-result')).to_contain_text('Đã đọc cấu hình OAuth')
        page.close()

    active=False
    page=browser.new_page(viewport={'width':1280,'height':844})
    loads=[]
    page.on('request',lambda req: loads.append(req.post_data_json.get('action'))
            if req.url.endswith('/nvr/advanced') and req.method=='POST' else None)
    page.route('**/*',mock)
    page.route('**/nvr/auth/status',lambda route:route.fulfill(json={'active':active}))
    page.goto('https://nvr.example.com/')
    page.locator('[data-tab=configuration]').click()
    page.locator('[data-config=storage]').click()
    editor=page.locator('#archiveDestinations')
    expect(editor.get_by_text('Đăng nhập Admin để cấu hình đích sao lưu.',exact=True)).to_be_visible()
    expect(editor.get_by_role('button',name='Làm mới danh sách đích')).to_be_hidden()
    assert 'archive-settings' not in loads
    active=True
    page.evaluate('window.sessionStatus()')
    expect(editor.locator('.archive-destination')).to_have_count(6)
    expect(editor.get_by_role('button',name='Làm mới danh sách đích')).to_be_visible()
    assert loads.count('archive-settings')==1
    page.close()

    configured=destinations[:]
    destinations.clear()
    page=browser.new_page()
    page.route('http://nvr.test/**',mock)
    page.goto('http://nvr.test/')
    show_system(page)
    expect(page.locator('#systemLocalStorage')).to_be_visible()
    expect(page.locator('#archiveSystem')).to_be_hidden()
    expect(page.locator('footer')).not_to_contain_text('Kho cục bộ')
    namespace['fixture']['storageOK']=False
    refresh_status(page)
    expect(page.locator('#systemLocalStorage')).to_contain_text('MOUNT ERROR')
    expect(page.locator('#systemLocalStorage')).not_to_contain_text('25.00 GiB')
    namespace['fixture']['storageOK']=True
    page.close()
    destinations.extend(configured)
    browser.close()
print('PASS storage details in System Overview, automatic Admin destination loading, OAuth callback suggestions and VI/EN (mock API)')
