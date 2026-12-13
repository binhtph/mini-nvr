"""Mobile archive controls with mocked status and Admin APIs."""

import json
import os
from pathlib import Path
import re
from urllib.parse import urlencode, urlsplit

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
destinations[0]['backupEstimate']={'days':None,'dailyBytes':None}
destinations[1].update(quotaBytes=15*1024**3,backupEstimate={'days':7.5,'dailyBytes':2*1024**3})
destinations[2].update(managedBytes=2048,quotaBytes=16384,pending=2,pendingBytes=3072)
settings=[
    {**destinations[0],'mount':'/mnt/fixture','source':'test.example.invalid:/fixture',
     'backup_enabled':True,'types':['sd'],'secretSet':{}},
    {**destinations[1],'clientId':'fixture.apps.googleusercontent.com',
     'redirectUri':'http://localhost:8088/nvr/archive/oauth','backup_enabled':True,
     'accountName':'fixture@example.invalid','folderName':'Mini NVR - Drive fixture',
     'types':['sd'],'secretSet':{'clientSecret':True},'disconnected':False},
    *destinations[2:],
]
legacy={'kind':'nas','mount':'/mnt/old-fixture','source':'test.example.invalid:/old',
        'cameras':[],'enabled':True}
google_authorization='https://accounts.google.com/o/oauth2/v2/auth?state=fixture'
history_jobs=[{'id':i,'created':1796600000,'dest':dest,'state':state,'payload':{'path':'cam01'},
               'digest':'fixture-digest'}
              for i,(dest,state) in enumerate(zip([ids[0],ids[1],ids[2],'retired-fixture'],
                  ['paused','done','failed','cancelled']),1)]
history_jobs.append({'id':5,'created':1796600001,'dest':ids[1],'state':'running','progress':28,
                     'payload':{'path':'cam01','file':'2026-12-01_12-00-00.mp4','size':14700}})
hidden_jobs=set()
drive_check={'ok':True}


def mock(route):
    path=urlsplit(route.request.url).path
    ingress='/api/hassio_ingress/fixture-session'
    prefixed=path.startswith(ingress+'/')
    if prefixed:
        path=path[len(ingress):]
    pages=('/','/gateway/nvr/')
    if path in (*pages,'/nvr.js','/nvr.css'):
        name='web/'+('index.html' if path in pages else path[1:])
        mime='text/html' if path in pages else {'/nvr.js':'text/javascript','/nvr.css':'text/css'}[path]
        body=Path(name).read_bytes()
        if prefixed and path!='/nvr.css':
            # The App's Nginx prefixes quoted asset and API URLs before serving Ingress.
            body=re.sub(rb'''"/nvr|'/nvr/|'/api/''',
                        lambda match:match[0][:1]+ingress.encode()+match[0][1:],body)
        route.fulfill(body=body,content_type=mime+'; charset=utf-8')
    elif path=='/nvr/status':
        route.fulfill(json={**namespace['fixture'],'archiveStorage':destinations})
    elif path=='/nvr/advanced' and route.request.post_data_json.get('action')=='archive-settings':
        route.fulfill(json={'providers':['nas','s3','smb','drive'],'destinations':settings})
    elif path=='/nvr/advanced' and route.request.post_data_json.get('action')=='archive-estimate':
        route.fulfill(json={'dailyBytes':{'cam01':{'sd':1024**3,'hd':0,'event_hd':1024**3}}})
    elif path=='/nvr/advanced' and route.request.post_data_json.get('action')=='archive-save':
        route.fulfill(json={'id':route.request.post_data_json['name'] or ids[1]})
    elif path=='/nvr/advanced' and route.request.post_data_json.get('action') in ('archive-check','test-archive'):
        request=route.request.post_data_json
        if request['action']=='archive-check' and request['name']==ids[1]:
            route.fulfill(json=drive_check)
        else:
            route.fulfill(json={'ok':True})
    elif path=='/nvr/advanced' and route.request.post_data_json.get('action')=='archive-oauth':
        assert route.request.post_data_json['name']==ids[1]
        route.fulfill(json={'authorizationUrl':google_authorization})
    elif path=='/nvr/advanced' and route.request.post_data_json.get('action') in ('archive-resume','archive-pause','archive-disable'):
        request=route.request.post_data_json
        assert request['name']==ids[1] and request['confirm']==request['action']
        settings[1]['backup_enabled']=request['action']=='archive-resume'
        route.fulfill(json={'ok':True})
    elif path=='/nvr/advanced' and route.request.post_data_json.get('action')=='archive-disconnect':
        request=route.request.post_data_json
        assert request['name']==ids[1] and request['confirm']=='archive-disconnect'
        settings[1]['disconnected']=True
        destinations[1]['status']='disconnected'
        route.fulfill(json={'ok':True})
    elif path=='/nvr/advanced' and route.request.post_data_json.get('action') in ('history','clear-archive-history'):
        request=route.request.post_data_json
        assert request['kind']=='archive'
        if request['action']=='clear-archive-history':
            assert request['confirm']=='CLEAR'
            hidden_jobs.update(job['id'] for job in history_jobs if job['state'] in ('done','cancelled','expired'))
        route.fulfill(json={'archives':ids,'archiveDestinations':destinations,
                            'archiveUploads':[{'dest':job['dest'],'progress':job['progress'],'file':job['payload']['file']}
                                              for job in history_jobs if job['state']=='running' and settings[1]['backup_enabled']],
                            'jobs':[job for job in history_jobs if job['id'] not in hidden_jobs
                                    and (not request.get('destination') or job['dest']==request['destination'])]})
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
        hidden_jobs.clear()
        settings[1]['disconnected']=False
        destinations[1]['status']='connected'
        page=browser.new_page(viewport={'width':width,'height':844},color_scheme='dark' if width==390 else 'light')
        errors=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.route('http://localhost:8088/**',mock)
        page.goto('http://localhost:8088/')
        expect(page.locator('#adminSession')).to_have_attribute('data-active','1')
        assert page.locator('[data-heading-icon]').count()==0
        footer=page.locator('footer')
        expect(footer.locator('#footerVersion')).to_have_text(Path('VERSION').read_text().strip())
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
        expect(page.locator('#archiveSystem')).to_have_count(0)
        expect(page.locator('#pbArchiveSource option').filter(has_text='S3 fixture')).to_have_count(1)
        assert page.locator('#pbArchiveSource').evaluate(
            "select => select.parentElement.nextElementSibling.id === 'refreshTimeline'")
        page.route(re.compile(r'/nvr/archive/file/'),lambda route:route.fulfill(status=503))
        page.evaluate("switchTab('playback')")
        page.evaluate("(source) => playArchive({id:'f'.repeat(32), quality:'sd', copies:[{id:source}]}, source)",ids[1])
        message=page.locator('#pbMessage')
        expect(message).to_have_text('HTTP 503')
        expect(message).to_have_class(re.compile('playback-error'))
        assert message.evaluate("el => getComputedStyle(el).color") in ('rgb(229, 83, 75)','rgb(201, 59, 52)')
        page.evaluate("stopPlayback()")
        expect(message).not_to_have_class(re.compile('playback-error'))
        show_system(page)
        page.locator('#systemLogsView').click()
        refresh_status(page)
        expect(local).to_be_hidden()
        page.locator('#systemOverview').click()
        expect(local).to_be_visible()
        assert page.evaluate('document.documentElement.scrollWidth === window.innerWidth')
        expect(page.locator('#updateBanner')).to_have_count(0)
        hdr_update=page.locator('#sbFooter #headerUpdate')
        expect(hdr_update).to_be_hidden()
        namespace['fixture']['update']={'current':'2.9.11','latest':'2.9.12','status':'update-available','updateAvailable':True,
            'releaseUrl':'https://github.com/binhtph/mini-nvr/releases/tag/v2.9.12','platform':'homeassistant','catalogReady':False}
        refresh_status(page)
        if width>720:
            expect(hdr_update).to_be_visible()
        expect(hdr_update).to_have_text('↑ v2.9.12')
        expect(hdr_update).to_have_attribute('href','https://github.com/binhtph/mini-nvr/releases/tag/v2.9.12')
        expect(hdr_update).to_have_attribute('target','_blank')
        expect(hdr_update).to_have_attribute('title',re.compile(r'Home Assistant OS: đã có trên GitHub, catalog chưa cập nhật\.'))
        expect(page.locator('#uiBellBadge')).to_be_visible()
        page.locator('#uiBellBtn').click()
        expect(page.locator('#uiBellPanel')).to_be_visible()
        expect(page.locator('#uiBellList')).to_contain_text('Bản mới Mini NVR 2.9.12')
        page.locator('#uiBellClear').click()
        expect(page.locator('#uiBellList')).to_contain_text('Không có thông báo quan trọng.')
        page.locator('#uiBellBtn').click()
        assert page.evaluate('document.documentElement.scrollWidth === window.innerWidth')
        page.locator('#uiLanguage').click()
        expect(hdr_update).to_have_text('↑ v2.9.12')
        expect(hdr_update).to_have_attribute('title',re.compile(r'Home Assistant OS: available on GitHub; catalog not updated yet\.'))
        page.locator('#uiLanguage').click()
        namespace['fixture']['update']['catalogReady']=True
        refresh_status(page)
        expect(hdr_update).to_have_attribute('title',re.compile(r'Home Assistant OS: có thể cập nhật trong App Store\.'))
        namespace['fixture']['update'].update(platform='docker',catalogReady=None)
        refresh_status(page)
        expect(hdr_update).to_have_attribute('title',re.compile(r'Docker Compose: cập nhật tag image mới rồi recreate container\.'))
        namespace['fixture']['update']['platform']='standalone'
        refresh_status(page)
        expect(hdr_update).to_have_attribute('title',re.compile(r'Standalone: nâng cấp bằng upgrade-version\.sh hoặc gói ZIP trong cửa sổ bảo trì\.'))
        # Dismiss pill with × button -> hides update pill and stays hidden on next refresh.
        if width>720:
            page.locator('#sbUpdateDismiss').click()
            expect(page.locator('#sbUpdateWrap')).to_be_hidden()
            refresh_status(page)
            expect(page.locator('#sbUpdateWrap')).to_be_hidden()
            page.evaluate("localStorage.removeItem('mini-nvr-ui-dismissed-update');localStorage.removeItem('mini-nvr-ui-dismissed-alerts');uiDismissedAlerts.clear();")
            refresh_status(page)
            expect(hdr_update).to_be_visible()
        # Upgrading to latest automatically removes obsolete update:* alerts from the bell.
        namespace['fixture']['update'].update(current='2.9.12',status='up-to-date',updateAvailable=False,releaseUrl=None)
        refresh_status(page)
        expect(hdr_update).to_be_hidden()
        expect(page.locator('#uiBellList')).not_to_contain_text('2.9.12')
        namespace['fixture'].pop('update',None)
        page.locator('[data-tab=storage]').click()
        page.locator('[data-subtab=storage] [data-sub=st-overview]').click()
        disk=page.locator('[data-subpanel=st-overview]')
        expect(disk.locator('#storageUsed')).to_have_text('19.5 KiB')
        expect(disk).not_to_contain_text(namespace['fixture']['storagePath'])
        expect(disk.locator('#quotaStatus')).to_have_count(0)
        expect(disk.locator('#refreshStorage')).to_be_visible()
        expect(disk.locator('#openDeleteModal')).to_be_visible()
        assert disk.evaluate("""disk => {
            const nav = document.querySelector('[data-subtab="storage"]').getBoundingClientRect();
            const tools = disk.querySelector('.storage-actions').getBoundingClientRect();
            const stats = disk.querySelector('.stats-strip').getBoundingClientRect();
            const refresh = disk.querySelector('#refreshStorage').getBoundingClientRect();
            return tools.top >= nav.bottom && tools.bottom < stats.top && refresh.left > tools.left + tools.width / 2;
        }""")
        if output_dir := os.getenv('NVR_UI_SCREENSHOTS'):
            output = Path(output_dir)
            output.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=output / f'disk-actions-{width}.png',animations='disabled')
        page.locator('[data-subtab=storage] [data-sub=st-backup]').click()
        editor=page.locator('#archiveDestinations')
        expect(editor).to_be_visible()
        expect(page.locator('#refreshStorage')).to_be_hidden()
        expect(page.locator('#openDeleteModal')).to_be_hidden()
        nas_card=editor.locator('#archive-summary-'+ids[0])
        s3_card=editor.locator('#archive-summary-'+ids[2])
        drive_card=editor.locator('#archive-summary-'+ids[1])
        expect(nas_card).to_contain_text('Quota Mini NVR 4.0 KiB / 8.0 KiB')
        expect(s3_card).to_contain_text('Quota Mini NVR 2.0 KiB / 16.0 KiB')
        expect(drive_card).to_contain_text('Drive fixture')
        expect(drive_card).to_contain_text('Google Drive')
        expect(drive_card).to_contain_text('Ước tính sao lưu Khoảng 7.5 ngày')
        expect(nas_card).to_contain_text('Ước tính sao lưu Chưa đủ mẫu')
        page.locator('#uiLanguage').click()
        expect(drive_card).to_contain_text('Estimated backup coverage About 7.5 days')
        page.locator('#uiLanguage').click()
        expect(drive_card).to_contain_text('Đã kết nối')
        expect(s3_card).to_contain_text('Chưa có số liệu nhà cung cấp')
        expect(s3_card).to_contain_text('Đang chờ sao lưu 2 · 3.0 KiB')
        expect(nas_card).to_contain_text('NAS còn trống 5.00 GiB')
        history=page.locator('[data-jobs=archive]')
        history.get_by_role('button',name='Làm mới',exact=True).click()
        expect(history.get_by_role('columnheader',name='Đích',exact=True)).to_be_visible()
        if screenshot_dir := os.getenv('NVR_UI_SCREENSHOTS'):
            output = Path(screenshot_dir)
            output.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=output / f'backup-history-{width}.png',animations='disabled')
            editor.scroll_into_view_if_needed()
            page.screenshot(path=output / f'backup-destinations-{width}.png',animations='disabled')
        selector=history.get_by_role('combobox',name='Lọc theo đích')
        expect(selector).to_have_value('')
        history_menu=history.locator('[data-history-menu]')
        paused=history.locator('tbody tr',has_text='NAS · NAS fixture')
        done=history.locator('tbody tr',has_text='Google Drive · Drive fixture').filter(has=page.locator('.pill.ok'))
        running=history.locator('tbody tr',has_text='2026-12-01_12-00-00.mp4')
        expect(running).to_contain_text('Đang tải lên 28%')
        expect(drive_card).to_contain_text('Đang tải lên 28%')
        card_color=drive_card.locator('.job-uploading').evaluate("el => getComputedStyle(el).color")
        assert card_color in ('rgb(91, 141, 239)','rgb(37, 99, 235)')
        expect(running.locator('.job-uploading')).to_have_css('color',card_color)
        expect(drive_card).not_to_contain_text('Đang xác minh')
        expect(running.locator('progress')).to_have_count(0)
        expect(drive_card.locator('.prog-line')).to_have_attribute('aria-valuenow','28')
        history_jobs[-1]['progress']=48
        expect(running).to_contain_text('Đang tải lên 48%')
        expect(drive_card.locator('.prog-line')).to_have_attribute('aria-valuenow','48')
        history_menu.click()
        history.get_by_role('switch',name='Tự làm mới lịch sử').uncheck()
        page.keyboard.press('Escape')
        history_jobs[-1]['progress']=28
        expect(running).to_contain_text('Đang tải lên 48%')
        page.wait_for_timeout(300)
        history.get_by_role('button',name='Làm mới',exact=True).click()
        expect(running).to_contain_text('Đang tải lên 28%')
        failed=history.locator('tbody tr',has_text='S3-compatible · S3 fixture')
        expect(paused.locator('.pill.warn')).to_have_text('Tạm dừng')
        expect(done.locator('.pill.ok')).to_have_text('Hoàn tất')
        expect(failed.locator('.pill.bad')).to_have_text('Lỗi')
        expect(paused.get_by_role('button',name='Xóa khỏi lịch sử')).to_have_count(0)
        expect(failed.get_by_role('button',name='Thử lại')).to_be_visible()
        expect(history.get_by_text('Đích không còn trong cấu hình')).to_be_visible()
        with page.expect_request(lambda req: req.method=='POST' and req.url.endswith('/nvr/advanced')
                                 and req.post_data_json.get('destination')==ids[1]):
            drive_card.get_by_role('button',name='Xem tác vụ').click()
        expect(selector).to_have_value(ids[1])
        expect(paused).to_be_hidden()
        expect(drive_card.locator('.dest-view-jobs')).to_have_attribute('aria-pressed','true')
        selector.select_option(ids[0])
        expect(running).to_be_hidden()
        history_jobs[-1]['progress']=39
        page.wait_for_timeout(300)
        history.get_by_role('button',name='Làm mới',exact=True).click()
        expect(drive_card.locator('.prog-line')).to_have_attribute('aria-valuenow','39')
        history_jobs[-1]['progress']=28
        history.get_by_role('button',name='Bỏ lọc theo đích',exact=True).click()
        expect(selector).to_have_value('')
        expect(paused).to_be_visible()
        if width<=600:
            more=running.locator('.job-detail-mobile')
            more.locator('summary').click()
            expect(more).to_have_attribute('open','')
            expect(more).to_contain_text('14.4 KiB')
        page.locator('#uiLanguage').click()
        expect(history.get_by_role('columnheader',name='Destination',exact=True)).to_be_visible()
        expect(paused.locator('.pill.warn')).to_have_text('Paused')
        expect(done.locator('.pill.ok')).to_have_text('Done')
        expect(history.get_by_text('Destination no longer configured')).to_be_visible()
        history_menu.click()
        page.once('dialog',lambda dialog:dialog.dismiss())
        remove_history=history.get_by_role('button',name='Clear completed history')
        assert remove_history.evaluate("""button => {
            const style = getComputedStyle(button);
            const icon = getComputedStyle(button,'::before');
            const warning = getComputedStyle(document.querySelector('[data-jobs=archive] .pill.bad'));
            return style.color === warning.color && icon.backgroundImage.includes('linear-gradient');
        }""")
        remove_history.press('Enter')
        expect(done).to_be_visible()
        history_menu.click()
        page.once('dialog',lambda dialog:dialog.accept())
        history.get_by_role('button',name='Clear completed history').press('Enter')
        expect(done).to_have_count(0)
        assert hidden_jobs=={2,4}
        expect(running).to_be_visible()
        expect(failed.get_by_role("button",name="Retry")).to_be_visible()
        page.locator('#uiLanguage').click()
        page.locator('[data-subtab=storage] [data-sub=st-backup]').click()
        rows=editor.locator('.archive-destination')
        expect(rows).to_have_count(5)
        expect(rows.locator(':scope > summary svg[data-provider=nas]')).to_have_count(2)
        colors=[
            rows.locator(f':scope > summary svg[data-provider={provider}]').first.evaluate(
                "(icon) => getComputedStyle(icon).color")
            for provider in kinds[:4]
        ]
        assert len(set(colors))==4
        settings_dialog=editor.locator('.archive-settings-dialog')
        nas_card.get_by_role('button',name='Tùy chọn đích').click()
        nas_card.get_by_role('button',name='Cài đặt').click()
        expect(settings_dialog).to_be_visible()
        assert settings_dialog.evaluate("""dialog => {
            const box = dialog.getBoundingClientRect();
            return Math.abs(box.left + box.width / 2 - innerWidth / 2) <= 2
                && Math.abs(box.top + box.height / 2 - innerHeight / 2) <= 2;
        }""")
        if output_dir := os.getenv('NVR_UI_SCREENSHOTS'):
            page.screenshot(path=Path(output_dir) / f'backup-settings-{width}.png',animations='disabled')
        expect(editor.locator('input[name=label]')).to_have_value('NAS fixture')
        expect(settings_dialog.locator('.archive-connection-card')).to_contain_text('test.example.invalid:/fixture · /mnt/fixture')
        expect(editor.locator('input[name=mount]')).to_be_hidden()
        settings_dialog.locator('summary').get_by_text('Nâng cao (tốc độ, độ ưu tiên)').click()
        expect(editor.locator('input[name=mount]')).to_have_value('/mnt/fixture')
        expect(settings_dialog.locator('input[name=rateKiBs]')).to_be_visible()
        expect(editor.locator('input[name=quota]')).to_be_hidden()
        expect(settings_dialog.get_by_role('button',name='Kiểm tra kết nối')).to_be_visible()
        page.keyboard.press('Escape')
        expect(page.locator('[data-dest-editor]:visible')).to_have_count(0)

        for index in (0, 2, 3):
            target_row=editor.locator('#archive-summary-'+ids[index])
            menu=target_row.locator('[data-archive-menu]')
            expect(target_row.get_by_role('switch')).to_have_count(0)
            menu.click()
            check=target_row.get_by_role('button',name='Kiểm tra kết nối',exact=True)
            expect(check.locator('svg')).to_have_count(0)
            if index==0:
                with page.expect_request(lambda req: req.url.endswith('/nvr/advanced') and
                                         req.post_data_json.get('action')=='archive-check') as checked:
                    check.press('Enter')
                assert checked.value.post_data_json['name']==ids[index]
                menu.click()
            target_row.get_by_role('button',name='Cài đặt',exact=True).click()
            expect(settings_dialog.get_by_role('switch',name='Log '+names[index],exact=True)).to_have_count(0)
            expect(settings_dialog.get_by_role('button',name='Kiểm tra kết nối',exact=True)).to_be_visible()
            save=settings_dialog.get_by_role('button',name='Lưu cấu hình',exact=True)
            with page.expect_request(lambda req: req.url.endswith('/nvr/advanced') and
                                     req.post_data_json.get('action')=='archive-save') as saved:
                save.press('Enter')
            data=saved.value.post_data_json
            assert data['name']==ids[index] and data['config']['kind']==kinds[index]
            expect(editor.locator('input[name=label]')).to_have_value(names[index])
            page.wait_for_function('!archiveLoadPending && !archiveFormHost.inert')
            page.keyboard.press('Escape')
            expect(settings_dialog).to_be_hidden()

        rows.locator(':scope > summary').filter(has_text='Drive fixture').click()
        account=editor.locator('.archive-connection-card')
        expect(account).to_contain_text('fixture@example.invalid · Mini NVR - Drive fixture')
        disconnect=account.get_by_role('button',name='Ngắt kết nối Google Drive',exact=True)
        expect(disconnect).to_be_visible()
        expect(editor.get_by_role('button',name='Ngắt sử dụng',exact=True)).to_have_count(0)
        connect=editor.locator('button.archive-drive-connect')
        expect(account.locator('.dest-connection')).to_have_text('Đã kết nối')
        expect(connect).to_be_hidden()
        drive_button=account.get_by_role('button',name='Kiểm tra kết nối',exact=True)
        row_count=history.locator('tbody tr').count()
        for ok,message in ((True,'Kết nối thành công'),(False,'Kết nối thất bại')):
            drive_check['ok']=ok
            drive_button.click()
            expect(account.get_by_role('status')).to_have_text(message)
            toast=settings_dialog.locator('#notice')
            expect(toast).to_have_text(message)
            assert toast.evaluate('''e => {
                const box = e.getBoundingClientRect();
                return e.contains(document.elementFromPoint(box.x+box.width/2, box.y+box.height/2));
            }''')
            expect(history.locator('tbody tr')).to_have_count(row_count)
            expect(page.locator('#uiBellList').get_by_text(message,exact=True)).to_have_count(0)
            settings_dialog.locator('#uiDismiss').click()
        drive_check['ok']=True
        destinations[1]['status']='needs-authorization'
        refresh_status(page)
        expect(connect).to_be_visible()
        expect(account.locator('.dest-connection')).to_have_text('Đang chờ cấp quyền')
        if width==390:
            page.context.route('https://accounts.google.com/**',lambda route:route.fulfill(body='Fixture consent'))
            with page.context.expect_page() as new_tab:
                connect.press('Enter')
            consent=new_tab.value
            consent.wait_for_url(google_authorization)
            expect(consent.locator('body')).to_have_text('Fixture consent')
            assert consent.evaluate('window.opener === null')
            consent.close()
            expect(editor.get_by_role('link',name='Mở Google để cấp quyền')).to_have_count(0)
        destinations[1]['status']='connected'
        refresh_status(page)
        expect(connect).to_be_hidden()
        expect(account.locator('.dest-connection')).to_have_text('Đã kết nối')
        page.evaluate("document.getElementById('uiLanguage').click()")
        expect(account.locator('.dest-connection')).to_have_text('Online')
        expect(account.get_by_role('button',name='Disconnect Google Drive',exact=True)).to_be_visible()
        page.evaluate("document.getElementById('uiLanguage').click()")
        expect(editor.locator('input[name=clientSecret]')).to_be_hidden()
        editor.get_by_text('Nâng cao (OAuth, tốc độ, độ ưu tiên)',exact=True).click()
        expect(editor.locator('input[name=clientSecret]')).to_have_attribute('type','password')
        expect(editor.locator('input[name=clientSecret]')).to_have_value('')
        if output_dir := os.getenv('NVR_UI_SCREENSHOTS'):
            page.screenshot(path=Path(output_dir) / f'backup-drive-connection-{width}.png',animations='disabled')
        expect(settings_dialog).to_be_visible()
        expect(editor.get_by_text('Bản ghi và bản sao hiện có',exact=True)).to_have_count(0)
        save=editor.get_by_role('button',name='Lưu cấu hình',exact=True)
        assert save.evaluate("""button => button.form.matches('.archive-form') &&
            button === button.parentElement.lastElementChild""")
        with page.expect_request(lambda req: req.url.endswith('/nvr/advanced') and
                                 req.post_data_json.get('action')=='archive-save') as request:
            save.press('Enter')
        data=request.value.post_data_json
        assert data['name']==ids[1] and data['config']['clientSecret']==''
        assert data['config']['types']==['sd'] and 'backup_enabled' not in data['config']
        expect(editor.get_by_text('Nâng cao (OAuth, tốc độ, độ ưu tiên)',exact=True)).to_be_visible()
        expect(editor.locator('input[name=clientSecret]')).to_be_hidden()
        expect(editor.locator('input[name=backup_enabled]')).to_have_count(0)
        expect(editor.get_by_role('button',name='Sao lưu video mới')).to_have_count(0)
        expect(editor.get_by_role('button',name='Tiếp tục')).to_have_count(0)
        page.wait_for_function('!archiveLoadPending && !archiveFormHost.inert')
        page.keyboard.press('Escape')
        menu=drive_card.locator('[data-archive-menu]')
        upload_status=drive_card.locator('.dest-row-meta').first
        for label, action in (('Tạm dừng tải lên','archive-pause'),('Tiếp tục tải lên','archive-resume')):
            menu.click()
            with page.expect_request(lambda req: req.url.endswith('/nvr/advanced') and
                                     req.post_data_json.get('action')==action) as sent:
                drive_card.get_by_role('button',name=label,exact=True).click()
            assert sent.value.post_data_json['name']==ids[1]
            page.wait_for_function('!archiveLoadPending && !archiveFormHost.inert')
            if action=='archive-pause':
                expect(upload_status).to_have_text('Tạm dừng tải lên')
                page.locator('#uiLanguage').click()
                expect(upload_status).to_have_text('Uploads paused')
                page.locator('#uiLanguage').click()
            else:
                expect(upload_status).not_to_have_text('Tạm dừng tải lên')
        drive_card.locator(':scope > summary').click()
        page.once('dialog',lambda dialog:dialog.dismiss())
        disconnect.press('Enter')
        expect(disconnect).to_be_visible()
        assert not settings[1]['disconnected']
        page.once('dialog',lambda dialog:dialog.accept())
        disconnect.click()
        expect(disconnect).to_have_count(0)
        expect(account).to_contain_text('fixture@example.invalid · Mini NVR - Drive fixture')
        expect(connect).to_be_visible()
        expect(account.locator('.dest-connection')).to_have_text('Mất kết nối')
        page.keyboard.press('Escape')

        rows.locator(':scope > summary').filter(has_text='Old NAS').click()
        old=editor.locator('[data-dest-editor=nas]')
        expect(old.locator('[data-field=mount]')).to_have_value('/mnt/old-fixture')
        assert old.locator('[data-save]').bounding_box()['y']>old.locator('[data-remove]').bounding_box()['y']
        old.locator('[data-field=mount]').fill('/mnt/changed')
        page.once('dialog',lambda dialog:dialog.accept())
        with page.expect_request(lambda req: req.url.endswith('/nvr/advanced') and
                                 req.post_data_json.get('action')=='save-section') as saved:
            old.locator('[data-save]').click()
        assert saved.value.post_data_json['config']['archives']['old-nas']['mount']=='/mnt/changed'
        expect(old).not_to_have_attribute('inert','')
        expect(old.locator('[data-badge]')).to_have_text('Đã bật')
        assert page.evaluate('document.documentElement.scrollWidth === window.innerWidth')
        page.keyboard.press('Escape')

        add_destination=editor.get_by_role('button',name='Thêm đích sao lưu',exact=True)
        draft=editor.locator('.archive-settings-dialog')
        cancel_draft=draft.get_by_role('button',name='Hủy',exact=True)
        submitted_drafts=[]
        page.on('request',lambda req: submitted_drafts.append(req)
                if req.url.endswith('/nvr/advanced') and req.method=='POST'
                and req.post_data_json.get('action')=='archive-save' else None)
        expect(add_destination).to_have_text('+ Thêm đích')
        add_destination.click()
        expect(cancel_draft).to_have_attribute('type','button')
        cancel_draft.press('Enter')
        expect(draft).to_be_hidden()
        expect(add_destination).to_be_focused()

        add_destination.click()
        draft.locator('input[name=label]').fill('Unsaved fixture')
        page.once('dialog',lambda dialog:dialog.dismiss())
        cancel_draft.click()
        expect(draft.locator('input[name=label]')).to_have_value('Unsaved fixture')
        page.once('dialog',lambda dialog:dialog.accept())
        cancel_draft.click()
        expect(draft.locator('.archive-form')).to_have_count(0)
        expect(draft).to_be_hidden()
        assert not submitted_drafts
        expect(editor.locator('#archive-summary-'+ids[1])).to_be_visible()

        add_destination.click()
        expect(draft.locator('input[name=label]')).to_have_value('')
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
                if req.url.endswith('/nvr/advanced') and req.method=='POST'
                and req.post_data_json.get('action')!='archive-estimate' else None)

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

        client['redirect_uris']=['https://nvr-fixture.example.com/nvr/archive/oauth',
                                 'https://other-fixture.example.com/ingress/example/nvr/archive/oauth']
        upload(json.dumps({'web':client}).encode())
        expect(form.locator('input[name=redirectUri]')).to_have_value('http://localhost:8088/nvr/archive/oauth')
        form.locator('input[name=redirectUri]').fill('')
        draft.get_by_role('button',name='Lưu cấu hình').click()
        expect(editor.get_by_text('Nhập hoặc chọn URI chuyển hướng trước khi lưu.',exact=True)).to_be_visible()
        assert not writes,writes
        form.get_by_label('Chọn URI đã đăng ký').select_option(client['redirect_uris'][1])
        expect(form.locator('input[name=redirectUri]')).to_have_value(client['redirect_uris'][1])
        assert page.evaluate('''() => !Object.values(localStorage).some(value => value.includes('dummy-client-secret'))
            && !Object.values(sessionStorage).some(value => value.includes('dummy-client-secret'))''')

        expect(editor.locator('input[name=quota]')).to_be_hidden()
        settings_dialog.get_by_role('button',name='Camera & loại clip').click()
        search=settings_dialog.get_by_role('searchbox',name='Tìm camera theo mã hoặc tên…')
        search.fill('cam01')
        search.press('Enter')
        expect(settings_dialog.locator('.archive-camera-option:visible')).to_have_count(1)
        expect(settings_dialog.locator('.archive-camera-rate:visible')).to_have_text('~2048 MiB/ngày')
        settings_dialog.get_by_role('checkbox',name=re.compile('cam01')).check()
        expect(settings_dialog.get_by_text('Đã chọn 1 camera')).to_be_visible()
        search.fill('cam02')
        expect(settings_dialog.get_by_text('Đã chọn 1 camera')).to_be_visible()
        settings_dialog.get_by_role('button',name='SD',exact=True).click()
        settings_dialog.get_by_role('button',name='EVENT HD',exact=True).click()
        expect(settings_dialog.get_by_role('button',name='EVENT HD',exact=True)).to_have_attribute('aria-pressed','true')
        search.fill('')
        if output_dir := os.getenv('NVR_UI_SCREENSHOTS'):
            page.screenshot(path=Path(output_dir) / f'backup-camera-types-{width}.png',animations='disabled')
        settings_dialog.get_by_role('button',name='Chính sách lưu',exact=True).click()
        settings_dialog.locator('input[name=quota]').fill('4')
        expect(settings_dialog.locator('.archive-policy-estimate')).to_have_text(
            'Ước tính từ clip đã chọn: khoảng 2.0 ngày với quota 4 GiB.')
        expect(settings_dialog.get_by_text('Gợi ý Drive',exact=False)).to_have_count(0)
        assert not writes,writes
        expect(editor.locator('input[name=autoCleanup]')).to_be_disabled()
        editor.locator('select[name=deleteMode]').select_option('trash')
        expect(editor.locator('input[name=autoCleanup]')).to_be_enabled()
        if output_dir := os.getenv('NVR_UI_SCREENSHOTS'):
            page.screenshot(path=Path(output_dir) / f'backup-retention-{width}.png',animations='disabled')
        assert page.evaluate("""() => {
            const root = parseFloat(getComputedStyle(document.documentElement).fontSize);
            return Array.from(document.querySelectorAll('input[type=checkbox]')).every(input => {
                const style = getComputedStyle(input);
                if(input.closest('.archive-camera-option,.archive-policy-option')){
                    return style.appearance === 'auto' && parseFloat(style.width) === root;
                }
                return style.appearance === 'none' && style.backgroundImage.includes('radial-gradient')
                    && parseFloat(style.width) === 2.25 * root && parseFloat(style.height) === 1.25 * root;
            });
        }""")
        assert page.evaluate('document.documentElement.scrollWidth === window.innerWidth')
        page.evaluate("document.getElementById('uiLanguage').click()")
        expect(editor.locator('.panel-title')).to_have_text('Backup destinations')
        expect(draft.get_by_role('button',name='Cancel',exact=True)).to_be_visible()
        expect(draft.get_by_role('button',name='Retention policy',exact=True)).to_be_visible()
        draft.get_by_role('button',name='Connection',exact=True).click()
        expect(form.get_by_label('Import OAuth settings from JSON')).to_be_visible()
        with page.expect_request(lambda req: req.url.endswith('/nvr/advanced') and
                                 req.post_data_json.get('action')=='archive-save') as submitted:
            draft.get_by_role('button',name='Save settings',exact=True).click()
        data=submitted.value.post_data_json['config']
        assert data['redirectUri']==client['redirect_uris'][1] and data['clientSecret']==client['client_secret']
        assert 'backup_enabled' not in data
        assert data['cameras']==['cam01'] and data['types']==['sd','event_hd']
        assert data['quotaBytes']==4*1024**3
        assert data['folderId']=='fixture_folder' and 'auth_uri' not in data and 'file' not in data
        page.wait_for_function('!archiveLoadPending && !archiveFormHost.inert')
        page.keyboard.press('Escape')
        expect(history.get_by_role('heading',name='Job history',exact=True)).to_be_visible()
        expect(history.get_by_role('button',name='Refresh',exact=True)).to_be_visible()
        show_system(page)
        expect(local).to_contain_text('Local storage')
        page.locator('[data-tab=storage]').click()
        page.locator('[data-subtab=storage] [data-sub=st-backup]').click()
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

    destinations[1]['status']='needs-authorization'
    for url,expected in (
        ('https://nvr.example.com:9443/gateway/nvr/?page=storage#fixture',
         'https://nvr.example.com:9443/gateway/nvr/nvr/archive/oauth'),
        ('http://localhost:32770/','http://localhost:32770/nvr/archive/oauth'),
        ('http://[::1]:8088/','http://[::1]:8088/nvr/archive/oauth'),
        ('http://nvr.example.com/',''),
        ('http://nvr-lan:8088/',''),
        ('http://192.0.2.10:8088/',''),
        ('https://192.0.2.10/',''),
        ('https://192.0.2.10/api/hassio_ingress/fixture-session/',''),
        ('https://ha.example.com/api/hassio_ingress/fixture-session/',
         'https://ha.example.com/local/mini-nvr-drive-oauth.html'),
    ):
        page=browser.new_page(viewport={'width':1280,'height':844})
        loads=[]
        errors=[]
        page.on('pageerror',lambda error:errors.append(str(error)))
        page.on('request',lambda req: loads.append(req.post_data_json.get('action'))
                if req.url.endswith('/nvr/advanced') and req.method=='POST' else None)
        page.route('**/*',mock)
        page.goto(url)
        expect(page.locator('#adminSession')).to_have_attribute('data-active','1')
        page.locator('[data-tab=storage]').click()
        page.locator('[data-subtab=storage] [data-sub=st-backup]').click()
        editor=page.locator('#archiveDestinations')
        expect(editor.locator('.archive-destination'),f'{url}: {loads}, {errors}').to_have_count(5)
        expect(editor.locator('.archive-destination[open]')).to_have_count(0)
        assert loads.count('archive-settings')==1
        editor.locator('.archive-destination > summary').filter(has_text='Drive fixture').click()
        editor.get_by_text('Nâng cao (OAuth, tốc độ, độ ưu tiên)',exact=True).click()
        expect(editor.locator('input[name=redirectUri]')).to_have_value('http://localhost:8088/nvr/archive/oauth')
        if '/api/hassio_ingress/' not in url:
            editor.locator('.archive-drive-connect').click()
            expect(editor.get_by_text('Mở lại Mini NVR tại địa chỉ sau để kết nối Google Drive. http://localhost:8088/',exact=True)).to_be_visible()
            assert 'archive-oauth' not in loads and len(page.context.pages)==1
        if '/api/hassio_ingress/' in url:
            download=editor.get_by_role('link',name='Tải tệp callback Drive')
            expect(download).to_have_attribute('href',urlsplit(url).path+'nvr/archive/drive-oauth-file')
            warning='trang callback Drive trong /local/'
            editor.locator('.archive-drive-connect').click()
            expect(editor.get_by_role('status').filter(has_text=warning)).to_be_visible()
            assert 'archive-oauth' not in loads and len(page.context.pages)==1
        page.keyboard.press('Escape')
        editor.get_by_role('button',name='Thêm đích sao lưu',exact=True).click()
        editor.locator('select[name=kind]').select_option('drive')
        callback=editor.locator('input[name=redirectUri]')
        expect(callback).to_have_value(expected)
        if '/api/hassio_ingress/' in url:
            ingress=url+'nvr/archive/oauth'
            client={'client_id':'test-web.apps.googleusercontent.com','client_secret':'synthetic-secret',
                    'redirect_uris':[ingress]}
            file=editor.get_by_label('Nhập cấu hình OAuth từ JSON')

            def import_client():
                file.set_input_files({'name':'oauth-fake.json','mimeType':'application/json',
                                      'buffer':json.dumps({'web':client}).encode()})

            import_client()
            expect(editor.locator('.archive-oauth-result')).to_contain_text(warning)
            expect(callback).to_have_value(expected)
            expect(editor.locator('input[name=clientId]')).to_have_value(client['client_id'])
            callback.fill(ingress)
            editor.get_by_label('Tên đích').fill('HA fixture')
            editor.get_by_role('button',name='Lưu cấu hình').click()
            expect(editor.get_by_role('status').filter(has_text=warning)).to_have_count(2)
            assert 'archive-save' not in loads
            if expected:
                client['redirect_uris'].append(expected)
                import_client()
                expect(callback).to_have_value(expected)
                expect(editor.locator('.archive-oauth-result')).to_contain_text('Đã đọc cấu hình OAuth')
        elif not expected:
            file=editor.get_by_label('Nhập cấu hình OAuth từ JSON')
            client={'client_id':'test-web.apps.googleusercontent.com','client_secret':'synthetic-secret'}
            registered='https://nvr.example.com:9443/gateway/nvr/nvr/archive/oauth'
            another='https://another.example.com/nvr/archive/oauth'

            def import_direct(uris):
                client['redirect_uris']=uris
                file.set_input_files({'name':'oauth-fake.json','mimeType':'application/json',
                                      'buffer':json.dumps({'web':client}).encode()})

            expect(editor.get_by_text('Google không chấp nhận callback từ địa chỉ LAN',exact=False)).to_be_visible()
            editor.locator('select[name=kind]').select_option('nas')
            editor.locator('select[name=kind]').select_option('drive')
            expect(callback).to_have_value('')
            callback.fill('https://192.0.2.10/nvr/archive/oauth')
            editor.get_by_label('Tên đích').fill('Fixture')
            editor.get_by_role('button',name='Lưu cấu hình').click()
            expect(editor.get_by_text('URI chuyển hướng cần dùng tên miền HTTPS',exact=False)).to_be_visible()
            assert 'archive-save' not in loads
            callback.fill('')
            import_direct([registered,another])
            if urlsplit(url).hostname=='nvr.example.com':
                expect(callback).to_have_value(registered)
            else:
                expect(callback).to_have_value('')
                editor.get_by_label('Chọn URI đã đăng ký').select_option(registered)
                expect(callback).to_have_value(registered)
            import_direct(['https://192.0.2.10/nvr/archive/oauth',another])
            expect(callback).to_have_value(another)
        elif url.startswith('https://nvr.example.com:'):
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
    attempts=[]

    def login(route):
        global active
        attempts.append(route.request.post_data_json['adminPassword'])
        active=True
        route.fulfill(json={'ok':True})

    page.route('**/nvr/auth/login',login)
    page.goto('https://nvr.example.com/')
    page.locator('[data-tab=storage]').click()
    page.locator('[data-subtab=storage] [data-sub=st-backup]').click()
    editor=page.locator('#archiveDestinations')
    expect(editor.get_by_text('Đăng nhập Admin để cấu hình đích sao lưu.',exact=True)).to_be_visible()
    expect(editor.get_by_role('button',name='Thêm đích sao lưu',exact=True)).to_be_hidden()
    assert 'archive-settings' not in loads
    page.locator('#adminSession').click()
    dialog=page.locator('#adminDialog')
    field=dialog.locator('#adminInput')
    expect(field).to_have_attribute('type','password')
    field.fill('fixture-admin-password')
    dialog.get_by_role('button',name='Hiện mật khẩu').press('Space')
    expect(field).to_have_attribute('type','text')
    expect(field).to_have_value('fixture-admin-password')
    dialog.get_by_role('button',name='Ẩn mật khẩu').click()
    expect(field).to_have_attribute('type','password')
    field.press('Escape')
    expect(field).to_have_value('')
    assert not attempts
    page.locator('#adminSession').click()
    expect(field).to_have_attribute('type','password')
    field.fill('fixture-admin-password')
    field.press('Enter')
    expect(dialog).to_be_hidden()
    expect(field).to_have_value('')
    expect(editor.locator('.archive-destination')).to_have_count(5)
    expect(editor.get_by_role('button',name='Thêm đích sao lưu',exact=True)).to_be_visible()
    assert loads.count('archive-settings')==1
    assert attempts==['fixture-admin-password']
    page.close()

    configured=destinations[:]
    destinations.clear()
    page=browser.new_page()
    page.route('http://nvr.test/**',mock)
    page.goto('http://nvr.test/')
    show_system(page)
    expect(page.locator('#systemLocalStorage')).to_be_visible()
    expect(page.locator('#archiveSystem')).to_have_count(0)
    expect(page.locator('footer')).not_to_contain_text('Kho cục bộ')
    namespace['fixture']['storageOK']=False
    refresh_status(page)
    expect(page.locator('#systemLocalStorage')).to_contain_text('MOUNT ERROR')
    expect(page.locator('#systemLocalStorage')).not_to_contain_text('25.00 GiB')
    page.locator('[data-tab=storage]').click()
    page.locator('[data-subtab=storage] [data-sub=st-overview]').click()
    expect(page.locator('#storageMeta')).to_contain_text('MOUNT ERROR')
    namespace['fixture']['storageOK']=True
    page.close()
    destinations.extend(configured)

    origin='https://ha.example.com:8123'
    prefix='/api/hassio_ingress/fixture-session'
    relay=origin+'/local/mini-nvr-drive-oauth.html'
    pending='A'*43
    authorization=google_authorization.split('?')[0]+'?'+urlencode({'state':pending,'redirect_uri':relay})
    code='lab-code'
    submitted=[]
    cookie='ingress_session=ha-fixture; Path=/api/hassio_ingress/; Secure; SameSite=Strict'
    settings[1]['redirectUri']=relay
    context=browser.new_context(viewport={'width':1440,'height':844})

    def mock_relay(route):
        path=urlsplit(route.request.url).path
        if route.request.url==origin+'/panel-fixture':
            route.fulfill(body=f'<iframe src="{prefix}/" style="width:100%;height:800px"></iframe>',
                          headers={'Content-Type':'text/html','Set-Cookie':cookie})
        elif route.request.url==authorization:
            callback=relay+'?'+urlencode({'state':pending,'code':code})
            route.fulfill(status=302,headers={'Location':callback})
        elif path=='/local/mini-nvr-drive-oauth.html':
            route.fulfill(body=Path('deploy/haos/mini-nvr-drive-oauth.html').read_bytes(),
                          content_type='text/html; charset=utf-8')
        elif path==prefix+'/nvr/advanced' and route.request.post_data_json['action']=='archive-oauth':
            route.fulfill(json={'authorizationUrl':authorization},headers={
                'Set-Cookie':f'nvr_archive_oauth=browser-fixture; Path={prefix}/nvr/; Secure; HttpOnly; SameSite=Lax'})
        elif path==prefix+'/nvr/archive/oauth':
            headers=route.request.all_headers()
            assert route.request.method=='POST' and headers['origin']==origin and headers['x-nvr-action']=='1'
            assert 'ingress_session=ha-fixture' in headers['cookie'] and 'nvr_archive_oauth=browser-fixture' in headers['cookie']
            submitted.append(route.request.post_data_json)
            route.fulfill(json={'ok':True})
        else:
            mock(route)

    context.route('**/*',mock_relay)
    namespace['fixture']['update']={'current':'2.9.11','latest':'2.9.12','status':'update-available','updateAvailable':True,
        'releaseUrl':'https://github.com/binhtph/mini-nvr/releases/tag/v2.9.12','platform':'homeassistant','catalogReady':False}
    page=context.new_page()
    page.goto(origin+'/panel-fixture')
    frame=page.frame_locator('iframe')
    expect(frame.locator('#sbFooter #headerUpdate')).to_be_visible()
    expect(frame.locator('#sbFooter #headerUpdate')).to_have_text('↑ v2.9.12')
    expect(frame.locator('#sbFooter #headerUpdate')).to_have_attribute('href','https://github.com/binhtph/mini-nvr/releases/tag/v2.9.12')
    namespace['fixture'].pop('update',None)
    frame.locator('[data-tab=storage]').click()
    frame.locator('[data-subtab=storage] [data-sub=st-backup]').click()
    frame.locator('.archive-destination > summary').filter(has_text='Drive fixture').click()
    with page.expect_popup() as popup_info:
        frame.locator('.archive-drive-connect').click()
    popup=popup_info.value
    expect(popup.get_by_role('status')).to_contain_text('Drive connected')
    assert popup.url==relay and submitted==[{'state':pending,'code':code}]
    popup.reload()
    expect(popup.get_by_role('status')).to_contain_text('Drive connection failed')
    assert len(submitted)==1
    context.close()

    # Verify history 504/503 error resilience, single-flight, pagination, clear count and orphan cleanup UI.
    page=browser.new_page(viewport={'width':1440,'height':844})
    orphan_mode={'state':'queued','cleared':False,'history_calls':0,'fail_code':0}
    def mock_history(route):
        path=urlsplit(route.request.url).path
        if path=='/nvr/advanced':
            req=route.request.post_data_json
            act=req.get('action')
            if act=='history':
                orphan_mode['history_calls']+=1
                if orphan_mode['fail_code']==504:
                    route.fulfill(status=504,body='<html>504 Gateway Time-out</html>',content_type='text/html')
                    return
                if orphan_mode['fail_code']==503:
                    route.fulfill(status=503,json={'error':'Task database is busy (SQLite lock); try again shortly.'})
                    return
                jobs=[] if orphan_mode['cleared'] else [
                    {'id':101,'created':1796600010,'dest':'gone-dest','state':orphan_mode['state'],'payload':{'path':'cam01','file':'clip.mp4'}},
                    {'id':102,'created':1796600011,'dest':ids[0],'state':'queued','payload':{'path':'cam01','file':'valid.mp4'}},
                ]
                counts={'all':2649,'queued':2,'failed':1,'done':2646}
                selected=req.get('jobFilter','all')
                if selected=='failed':
                    assert req.get('offset',0)==0
                    jobs=[{'id':1,'created':1796500010,'dest':ids[0],'state':'failed','payload':{'path':'cam01','file':'old-failure.mp4'}}]
                route.fulfill(json={'archives':ids,'archiveDestinations':destinations,'jobs':jobs,
                                    'counts':counts,'total':counts[selected],'limit':50,
                                    'offset':req.get('offset',0),'hasMore':selected=='all' and req.get('offset',0)==0})
                return
            if act=='archive-orphan-preview':
                total=1 if orphan_mode['state']=='queued' else 0
                route.fulfill(json={'token':'tok-1','total':total,'destinations':[{'dest':'gone-dest','count':1}] if total else []})
                return
            if act=='archive-orphan-cancel':
                assert req['token']=='tok-1' and req['confirm']=='CANCEL ORPHANS'
                orphan_mode['state']='cancelled'
                route.fulfill(json={'cancelled':1,'destinations':['gone-dest']})
                return
            if act=='clear-archive-history':
                orphan_mode['cleared']=True
                route.fulfill(json={'archives':ids,'archiveDestinations':destinations,'jobs':[
                    {'id':102,'created':1796600011,'dest':ids[0],'state':'queued','payload':{'path':'cam01','file':'valid.mp4'}}
                ],'total':1,'limit':50,'offset':0,'hasMore':False,'deleted':1})
                return
        mock(route)
    page.route('http://localhost:8088/**',mock_history)
    page.goto('http://localhost:8088/')
    page.locator('[data-tab=storage]').click()
    page.locator('[data-subtab=storage] [data-sub=st-backup]').click()
    hist_panel=page.locator('[data-jobs=archive]')
    hist_btn=hist_panel.get_by_role('button',name='Làm mới',exact=True)
    # Entering Backup auto-loads history; rapid clicks within 250ms coalesce to a single request.
    expect(hist_panel.locator('tbody tr')).to_have_count(2)
    before_clicks=orphan_mode['history_calls']
    hist_btn.click()
    hist_btn.click()
    expect(hist_panel.locator('tbody tr')).to_have_count(2)
    assert orphan_mode['history_calls']==before_clicks+1
    expect(hist_panel.locator('[data-pager]')).to_contain_text('Hiển thị 1–2 / 2649')
    page.set_viewport_size({'width':390,'height':844})
    expect(hist_panel.locator('[data-jf=all]')).to_contain_text('2649')
    expect(hist_panel.locator('[data-jf=done]')).to_contain_text('2646')
    hist_panel.locator('[data-jf=failed]').click()
    expect(hist_panel.locator('tbody tr')).to_have_count(1)
    expect(hist_panel.locator('tbody tr')).to_contain_text('old-failure.mp4')
    expect(hist_panel.locator('[data-jf=all]')).to_contain_text('2649')
    hist_panel.locator('[data-jf=all]').click()
    expect(hist_panel.locator('tbody tr')).to_have_count(2)
    page.set_viewport_size({'width':1440,'height':844})
    # HTTP 504 and 503 preserve the previously loaded table and display distinct status messages.
    orphan_mode['fail_code']=504
    page.wait_for_timeout(300)
    hist_btn.click()
    expect(hist_panel.locator('[data-history-status]')).to_contain_text('HTTP 504')
    expect(hist_panel.locator('tbody tr')).to_have_count(2)
    orphan_mode['fail_code']=503
    page.wait_for_timeout(300)
    hist_btn.click()
    expect(hist_panel.locator('[data-history-status]')).to_contain_text('khóa SQLite')
    expect(hist_panel.locator('tbody tr')).to_have_count(2)
    orphan_mode['fail_code']=0
    # Orphan preview -> confirm -> clear history -> repeat preview shows 0.
    hist_panel.locator('[data-history-menu]').click()
    hist_panel.get_by_role('button',name='Dọn tác vụ mất đích').click()
    preview_box=hist_panel.locator('[data-orphan-preview]')
    expect(preview_box).to_be_visible()
    expect(preview_box).to_contain_text('gone-dest')
    expect(preview_box).to_contain_text('1 tác vụ')
    preview_box.get_by_role('button',name='Xác nhận hủy tác vụ mất đích').click()
    expect(preview_box).to_be_hidden()
    expect(hist_panel.locator('[data-history-status]')).to_contain_text('Đã chuyển 1 tác vụ mất đích sang Đã hủy')
    page.once('dialog',lambda d:d.accept())
    hist_panel.locator('[data-history-menu]').click()
    hist_panel.get_by_role('button',name='Xóa lịch sử đã kết thúc').click()
    expect(hist_panel.locator('[data-history-status]')).to_contain_text('Đã xóa 1 tác vụ đã kết thúc')
    expect(hist_panel.locator('tbody tr')).to_have_count(1)
    hist_panel.locator('[data-history-menu]').click()
    hist_panel.get_by_role('button',name='Dọn tác vụ mất đích').click()
    expect(hist_panel.locator('[data-history-status]')).to_contain_text('Không có tác vụ đang chờ nào bị mất đích')
    page.close()
    browser.close()
print('PASS archive UI, update banner, history 504/503/paging, orphan cleanup, OAuth JSON, HA callback and VI/EN (mock API)')
