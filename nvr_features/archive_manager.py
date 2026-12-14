"""Destination management, cached capacity, catalog and scoped archive operations."""

import contextlib
import datetime as dt
import hashlib
from importlib.util import find_spec
import json
import math
from pathlib import Path
import re
import secrets
import threading
import time
from urllib.parse import unquote, urlsplit
from uuid import uuid4

from .archive import destination, missing_object
from .archive_catalog import CAMERA_PATH, DESTINATION_ID, RECORDING_ID, SECRET_FIELDS, matches, storage_identity, visible_copy


TYPES = {'sd','hd','event_hd'}
MODES = {'nas':{'permanent'},'smb':{'permanent'},'drive':{'trash','permanent'},'s3':{'marker','permanent'}}
PROVIDER_MODULES = {'s3':'boto3','smb':'smbclient','drive':'google_auth_oauthlib'}
CONFIG_FIELDS = {
    'nas': {'mount','source'},
    'smb': {'host','port','share','directory','username','domain','password'},
    's3': {'endpoint','bucket','prefix','region','accessKey','secretKey','sessionToken','addressingStyle','caFile'},
    'drive': {'clientId','clientSecret','redirectUri','folderId'},
}
COMMON = {'kind','label','backup_enabled','required','cameras','types','days','quotaBytes','autoCleanup','deleteMode','priority','rateKiBs'}
MAX_QUEUE = 50000
DRIVE_HA_CALLBACK = '/local/mini-nvr-drive-oauth.html'
DRIVE_INGRESS_ERROR = 'Use the Home Assistant Drive callback page under /local/ or connect from the direct Mini NVR address.'


def backup_estimate(target, cameras, daily_bytes, managed_bytes, free_bytes):
    """Estimate how many days of the saved scope fit within its current limits."""
    scope = target.get('cameras') or cameras
    kinds = target.get('types') or TYPES
    rates = [sum(daily_bytes.get(camera, {}).get(kind, 0) for kind in kinds) for camera in scope]
    if not rates or any(rate <= 0 for rate in rates):
        return {'days': None, 'dailyBytes': None}

    daily = sum(rates)
    limits = []
    if target.get('quotaBytes'):
        limits.append(target['quotaBytes'] / daily)
    if free_bytes is not None:
        limits.append((managed_bytes + free_bytes) / daily)
    if target.get('autoCleanup') and target.get('days') and target.get('deleteMode') in MODES[target['kind']]:
        limits.append(target['days'])
    return {'days': min(limits) if limits else None, 'dailyBytes': daily}


def drive_ingress_redirect(uri):
    return '/api/hassio_ingress/' in unquote(urlsplit(uri).path)


def provider_kinds():
    return ['nas', *(kind for kind, module in PROVIDER_MODULES.items() if find_spec(module) is not None)]


def validate_target(data, cameras):
    kind=data.get('kind')
    if kind not in CONFIG_FIELDS or set(data)-COMMON-CONFIG_FIELDS[kind]:
        raise ValueError('Invalid archive provider')
    target=dict(data)
    for key in CONFIG_FIELDS[kind]-{'port'} | {'label'}:
        value=target.get(key,'')
        if not isinstance(value,str) or len(value)>2048 or any(ord(c)<32 for c in value):
            raise ValueError('Invalid archive settings')
        target[key]=value if key in SECRET_FIELDS else value.strip()
    if not target['label'] or len(target['label'])>80:
        raise ValueError('Enter a destination name')
    for key, values in [('cameras',cameras),('types',TYPES)]:
        value=target.get(key,[])
        if not isinstance(value,list) or any(not isinstance(v,str) or v not in values for v in value):
            raise ValueError('Invalid archive filter')
        target[key]=sorted(set(value))
    for key in ('backup_enabled','required','autoCleanup'):
        if type(target.get(key,False)) is not bool:
            raise ValueError('Invalid archive switch')
        target.setdefault(key,False)
    if target['required'] and ('hd' in target['types']) != ('event_hd' in target['types']):
        raise ValueError('Required backup must include both HD and EVENT HD, or neither')
    for key, high in [('days',36500),('quotaBytes',10**15),('priority',1000),('rateKiBs',1048576)]:
        value=target.get(key,100 if key=='priority' else 0)
        if type(value) is not int or not 0<=value<=high:
            raise ValueError('Invalid archive threshold')
        target[key]=value
    if 0<target['rateKiBs']<64:
        raise ValueError('Enter at least 64 KiB/s or use zero for no limit')
    if target.get('deleteMode','') not in MODES[kind] | {''}:
        raise ValueError('Invalid deletion mode')
    if target['autoCleanup'] and not target.get('deleteMode'):
        raise ValueError('Choose a deletion mode before enabling retention')
    if kind=='nas':
        path=Path(target['mount'])
        if not path.is_absolute() or path==Path('/') or '..' in path.parts or not target['source']:
            raise ValueError('Enter the NAS mount and source')
    if kind=='s3':
        url=urlsplit(target['endpoint'])
        if url.scheme!='https' or not url.hostname or url.netloc.endswith(':') or url.username or url.password or url.query or url.fragment:
            raise ValueError('Enter an HTTPS S3 endpoint')
        _=url.port
        if not re.fullmatch(r'[A-Za-z0-9._-]{1,255}',target['bucket']) or not target['region']:
            raise ValueError('Enter the S3 region and bucket')
        if target['addressingStyle'] not in ('','path','virtual','auto'):
            raise ValueError('Invalid S3 addressing style')
        target['addressingStyle']=target['addressingStyle'] or 'path'
        if target['caFile'] and (not Path(target['caFile']).is_absolute() or '..' in Path(target['caFile']).parts):
            raise ValueError('Invalid CA bundle path')
    if kind in ('s3','smb'):
        key='prefix' if kind=='s3' else 'directory'
        target[key]=target[key].strip('/')
        if target[key] and any(not re.fullmatch(r'[A-Za-z0-9_-][A-Za-z0-9 ._-]{0,79}',part) or part.endswith(('.', ' '))
                               for part in target[key].split('/')):
            raise ValueError('Invalid archive directory or prefix')
    if kind=='smb':
        if (not re.fullmatch(r'[A-Za-z0-9.-]{1,253}',target['host']) or
                not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9 _.$-]{0,79}',target['share']) or not target['username']):
            raise ValueError('Enter the SMB host, share and username')
        if type(target.get('port',445)) is not int or not 1<=target.get('port',445)<=65535:
            raise ValueError('Invalid SMB port')
        target.setdefault('port',445)
    if kind=='drive':
        from .archive_drive import IDENTIFIER

        redirect=urlsplit(target['redirectUri'])
        local=redirect.scheme=='http' and redirect.hostname in ('localhost','127.0.0.1','::1')
        callback=redirect.path.endswith('/nvr/archive/oauth') or (
            redirect.scheme=='https' and redirect.path==DRIVE_HA_CALLBACK)
        if ((redirect.scheme!='https' and not local) or not redirect.hostname or redirect.username or
                redirect.password or redirect.query or redirect.fragment or '..' in redirect.path.split('/') or
                not callback or not target['clientId']):
            raise ValueError('Enter the registered Drive OAuth client and callback URI')
        if target['folderId'] and not IDENTIFIER.fullmatch(target['folderId']):
            raise ValueError('Invalid Drive folder ID')
    return target


class ArchiveBusy(BlockingIOError):
    """The request conflicts with a current archive operation."""


class ArchiveManager:
    def __init__(self,ops):
        self.ops=ops
        self.secret_file=ops.nvr.state/'archive-credentials.json'
        self.lock=threading.RLock()
        self.dest_operations={}
        self.dest_readers={}
        self.plans={}
        self.orphan_plans={}
        self.flows={}
        self.summary=[]
        self.read_slots=threading.BoundedSemaphore(3)
        self.drive_check_lock=threading.Lock()

    def secrets(self):
        try:
            if self.secret_file.stat().st_mode & 0o077:
                raise ValueError('Set archive-credentials.json permissions to 0600')
            return json.loads(self.secret_file.read_text())
        except FileNotFoundError:
            return {}

    @contextlib.contextmanager
    def hold(self,name,*,allow_readers=False,delete_recording=None):
        if not DESTINATION_ID.fullmatch(name):
            raise ValueError('Invalid destination ID')
        with self.lock:
            if name in self.dest_operations:
                raise ArchiveBusy('Destination busy; try again')
            if not allow_readers and any(
                    dest==name and (delete_recording is None or recording==delete_recording)
                    for dest,recording in self.dest_readers):
                raise ArchiveBusy('Archive playback is active; try again')
            self.dest_operations[name]=(allow_readers,delete_recording)
        try:
            yield
        finally:
            with self.lock:
                del self.dest_operations[name]

    @contextlib.contextmanager
    def update_policy(self,name,recording=None):
        # Keep short catalog/config edits atomic with admission of deletion and
        # connection changes. An ongoing upload uses its captured settings.
        with self.lock:
            if self._blocks_read(name,recording):
                raise ArchiveBusy('Destination busy; try again')
            yield

    def _blocks_read(self,name,recording):
        allow_readers,delete_recording=self.dest_operations.get(name,(True,None))
        return not allow_readers and (delete_recording is None or recording is None or delete_recording==recording)

    def reserve_drive_id(self,key,allocate):
        with self.ops.db() as db:
            stored=db.execute('SELECT value FROM observed WHERE name=?',(key,)).fetchone()
        if stored is not None:
            return stored[0]
        file_id=allocate()
        with self.ops.db() as db:
            db.execute('INSERT OR IGNORE INTO observed VALUES(?,?,?)',(key,file_id,time.time()))
            return db.execute('SELECT value FROM observed WHERE name=?',(key,)).fetchone()[0]

    def reserve_drive_folder(self,namespace,parts,allocate):
        if len(parts)==1:
            legacy_key=f'archive-drive-stream/{namespace}/{parts[0]}'
            with self.ops.db() as db:
                stored=db.execute('SELECT value FROM observed WHERE name=?',(legacy_key,)).fetchone()
            if stored is not None:
                return stored[0]
        key=f'archive-drive-folder/{namespace}/'+'/'.join(parts)
        return self.reserve_drive_id(key,allocate)

    def rotate_drive_folder(self,namespace,parts,old_id,allocate):
        new_id=allocate()
        key=f'archive-drive-folder/{namespace}/'+'/'.join(parts)
        with self.ops.db() as db:
            db.execute('DELETE FROM observed WHERE name=?',(key,))
            if len(parts)==1:
                db.execute('DELETE FROM observed WHERE name=?',(f'archive-drive-stream/{namespace}/{parts[0]}',))
            db.execute('INSERT OR REPLACE INTO observed VALUES(?,?,?)',(key,new_id,time.time()))
        return new_id

    def release_drive_folder(self,namespace,folder_id):
        with self.ops.db() as db:
            db.execute('DELETE FROM observed WHERE (name LIKE ? OR name LIKE ?) AND value=?',
                       (f'archive-drive-folder/{namespace}/%',f'archive-drive-stream/{namespace}/%',folder_id))

    def record_drive_prune(self,name,identity,status):
        with self.ops.db() as db:
            db.execute('INSERT OR REPLACE INTO observed VALUES(?,?,?)',
                       (f'archive-drive-prune/{name}/{identity}',json.dumps(status),time.time()))

    def _drive_recording_date(self,payload):
        tz=getattr(self.ops.nvr,'tz',None) or dt.datetime.now().astimezone().tzinfo
        start=payload.get('start')
        if type(start) in (int,float) and math.isfinite(start) and start>0:
            d=dt.datetime.fromtimestamp(start,tz)
            return (f'{d.year:04d}',f'{d.month:02d}',f'{d.day:02d}')
        filename=payload.get('file','')
        if isinstance(filename,str):
            m=re.match(r'^(\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}-\d{1,6})(?:_(Z|[+-]\d{2}:?\d{2}))?(?:\.|$)',filename)
            if m and m[2]:
                off='+0000' if m[2]=='Z' else m[2].replace(':','')
                try:
                    d=dt.datetime.strptime(m[1]+'_'+off,'%Y-%m-%d_%H-%M-%S-%f_%z').astimezone(tz)
                    return (f'{d.year:04d}',f'{d.month:02d}',f'{d.day:02d}')
                except ValueError:
                    pass
            m=re.match(r'^([0-9]{4})-(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])(?:[_T.-]|$)',filename)
            if m:
                return (m[1],m[2],m[3])
        return None

    def backend(self,name,target,job=None):
        cfg=dict(target)
        if target.get('managed'):
            cfg.update(self.secrets().get(target.get('credentialRef'),{}))
            cfg['_namespace']=name+'-'+storage_identity(target)
        if target['kind']=='drive':
            def rotate(previous,new):
                with self.lock:
                    store=self.secrets()
                    entry=store.get(target.get('credentialRef'),{})
                    if entry.get('refreshToken')==previous:
                        entry['refreshToken']=new
                        self.ops.save(self.secret_file,store)

            cfg['_rotate_token']=rotate
            ns=cfg.get('_namespace','')
            if ns:
                cfg['_drive_folder_id']=lambda parts,allocate:self.reserve_drive_folder(ns,parts,allocate)
                cfg['_drive_rotate_folder']=lambda parts,old_id,allocate:self.rotate_drive_folder(ns,parts,old_id,allocate)
                cfg['_drive_release_folder']=lambda folder_id:self.release_drive_folder(ns,folder_id)
                identity=storage_identity(target)
                cfg['_drive_record_prune']=lambda status:self.record_drive_prune(name,identity,status)
            if job is not None and job['kind']=='archive':
                key='archive-drive-id/'+str(job['id'])
                cfg['_drive_id']=lambda allocate:self.reserve_drive_id(key,allocate)
                payload=json.loads(job['payload'])
                path=payload['path']
                if not CAMERA_PATH.fullmatch(path):
                    raise ValueError('Invalid Drive recording path')
                cfg['_drive_stream']=path
                cfg['_drive_camera']=path.removesuffix('hd')
                cfg['_drive_type']=payload.get('type') or ('hd' if path.endswith('hd') else 'sd')
                filename=payload.get('file','')
                if filename:
                    cfg['_drive_filename']=filename
                date_parts=self._drive_recording_date(payload)
                if date_parts:
                    cfg['_drive_date']=date_parts
                folder_key=f'archive-drive-stream/{cfg["_namespace"]}/{path}'
                cfg['_drive_stream_id']=lambda allocate:self.reserve_drive_id(folder_key,allocate)
                if re.match(r'^[0-9]{4}-(?:0[1-9]|1[0-2])-',filename):
                    cfg['_drive_month']=filename[:7]
                cfg['_drive_month_id']=lambda month,allocate:self.reserve_drive_id(folder_key+'/'+month,allocate)
        return destination(cfg)

    def list_settings(self):
        targets=self.ops.config().get('archives',{})
        credentials=self.secrets()
        return {'providers':provider_kinds(),'destinations':[
            {'id':name,**{k:v for k,v in target.items() if k not in SECRET_FIELDS | {'credentialRef','since'}},
             'secretSet':{k:True for k in SECRET_FIELDS if target.get(k) or credentials.get(target.get('credentialRef'),{}).get(k)}}
            for name,target in targets.items()]}

    def save_target(self,name,data):
        name=name or uuid4().hex
        revised=validate_target(data,self.ops.nvr.cams)
        if revised['kind'] not in provider_kinds():
            raise ValueError('Provider dependency unavailable')
        cleanup = self.ops.nvr.cleanup_lock() if revised['required'] else contextlib.nullcontext()
        with cleanup, self.lock, self.ops.nvr.lock:
            cfg=self.ops.config()
            targets=cfg.setdefault('archives',{})
            old=targets.get(name)
            if revised['kind']=='drive' and revised['redirectUri']!=(old or {}).get('redirectUri'):
                if drive_ingress_redirect(revised['redirectUri']):
                    raise ValueError(DRIVE_INGRESS_ERROR)
            if old is None and len(targets)>=16:
                raise ValueError('Too many archive destinations')
            if old is not None and not old.get('managed'):
                raise ValueError('Edit legacy destinations in their original panel')
            ref=uuid4().hex
            draft={**revised,'managed':True,'enabled':True,'disconnected':False,'credentialRef':ref}
            if old and 'backup_enabled' not in data:
                draft['backup_enabled']=old.get('backup_enabled',old.get('enabled',False))
            if old and old['kind']=='drive' and draft['kind']=='drive':
                draft['folderId']=draft['folderId'] or old.get('folderId','')
                if old.get('folderId')==draft.get('folderId'):
                    draft['accountId']=old.get('accountId','')
                    draft['accountName']=old.get('accountName','')
                    draft['folderName']=old.get('folderName','')
            store=self.secrets()
            old_ref=old.get('credentialRef') if old else None
            entry=dict(store.get(old_ref,{}))
            changed=old is None or storage_identity(old)!=storage_identity(draft)
            if changed and draft['kind']!='drive':
                entry={}
            if draft['kind']=='drive' and (changed or old and old.get('clientId')!=draft['clientId']):
                entry.pop('refreshToken',None)
            for field in SECRET_FIELDS & draft.keys():
                value=draft.pop(field)
                if value:
                    if value=='••••':
                        raise ValueError('Enter a credential, not the placeholder')
                    entry[field]=value
            required={'s3':('accessKey','secretKey'),'smb':('password',),'drive':('clientSecret',),'nas':()}[draft['kind']]
            if any(not entry.get(field) for field in required):
                raise ValueError('Enter destination credentials')
            if draft['kind']=='drive' and not entry.get('refreshToken'):
                draft['disconnected']=True
            if old and old.get('required'):
                if (not draft['required'] or changed or any(draft[k] != old.get(k,[]) for k in ('cameras','types'))):
                    raise ValueError('Cannot remove or narrow an active required backup policy')
            elif draft['required']:
                if draft['disconnected'] or not draft['backup_enabled']:
                    raise ValueError('Connect and enable backup before making the destination required')
                self.ops.nvr.require_native_deletion_disabled()
            same_connection=(not changed and old_ref and entry==store.get(old_ref)
                             and bool(old.get('disconnected'))==draft['disconnected']
                             and all(old.get(field)==draft.get(field)
                                     for field in CONFIG_FIELDS[draft['kind']]-SECRET_FIELDS))
            guard=self.update_policy(name) if same_connection else self.hold(name)
            with guard:
                if same_connection:
                    draft['credentialRef']=old_ref
                else:
                    # Keep references stable for active readers when only policy changes.
                    store[ref]=entry
                    self.ops.save(self.secret_file,store)
                targets[name]=draft
                self.ops.save(self.ops.path,cfg)
                if old_ref in store and not any(t.get('credentialRef')==old_ref for t in targets.values()):
                    del store[old_ref]
                    self.ops.save(self.secret_file,store)
                if old and changed:
                    with self.ops.db() as db:
                        db.execute("UPDATE jobs SET state='paused',error='IdentityChanged' WHERE kind LIKE 'archive%' AND dest=? AND endpoint=? AND state IN ('queued','failed')",
                                   (name,storage_identity(old)))
                        db.execute("UPDATE jobs SET state='queued',error=NULL,attempts=0,due=0 WHERE kind='archive' AND dest=? AND endpoint=? AND error='IdentityChanged'",
                                   (name,storage_identity(draft)))
        return {'id':name}

    def oauth_start(self,name,session):
        from .archive_drive import oauth_flow

        with self.hold(name), self.lock:
            cfg=self.ops.config()['archives'][name]
            if cfg['kind']!='drive' or not session:
                raise ValueError('Drive authorization requires an Admin session')
            if drive_ingress_redirect(cfg['redirectUri']):
                raise ValueError(DRIVE_INGRESS_ERROR)
            secret=self.secrets()[cfg['credentialRef']]['clientSecret']
            flow=oauth_flow(dict(cfg,clientSecret=secret))
            state=secrets.token_urlsafe(32)
            url,_=flow.authorization_url(state=state,access_type='offline',prompt='consent')
            now=time.monotonic()
            self.flows={key:value for key,value in self.flows.items() if value[0]>now}
            if len(self.flows)>=16:
                raise ValueError('Too many pending authorizations')
            browser=secrets.token_urlsafe(32)
            self.flows[state]=(now+600,hashlib.sha256(browser.encode()).digest(),session,name,cfg,flow.code_verifier)
            return {'authorizationUrl':url,'_oauthCookie':browser,'_oauthSecure':cfg['redirectUri'].startswith('https:')}

    def oauth_finish(self,state,code,browser,active_session,*,relay_session=None):
        from .archive_drive import Drive, oauth_flow

        if not isinstance(state,str) or not isinstance(code,str) or not code or len(code)>4096 or not browser:
            raise ValueError('Drive authorization session expired')
        with self.lock:
            data=self.flows.get(state)
            if (not data or data[0]<time.monotonic() or
                    not secrets.compare_digest(data[1],hashlib.sha256(browser.encode()).digest())):
                raise ValueError('Drive authorization session expired')
            relay=urlsplit(data[4]['redirectUri']).path==DRIVE_HA_CALLBACK
            if (relay and relay_session!=data[2]) or (not relay and relay_session is not None):
                raise ValueError('Drive authorization session expired')
            del self.flows[state]
        if not active_session(data[2]):
            raise ValueError('Drive authorization session expired')
        _,_,_,name,original,verifier=data
        with self.hold(name):
            cfg=self.ops.config()
            target=cfg['archives'][name]
            if target!=original:
                raise ValueError('Destination changed during authorization')
            ref=target['credentialRef']
            secret=self.secrets()[ref]['clientSecret']
            flow=oauth_flow(dict(target,clientSecret=secret),state,verifier)
            flow.fetch_token(code=code,timeout=20)
            credentials=flow.credentials
            if not credentials.refresh_token:
                raise ValueError('Google did not grant offline access')
            drive=Drive(target)
            user=drive.account(credentials.token)['user']
            if target.get('accountId') and target['accountId']!=user['permissionId']:
                raise ValueError('Connect a different account as a new destination')
            if target.get('folderId'):
                folder=drive.check_folder(target['folderId'],credentials.token)
            else:
                account_key=hashlib.sha256(user['permissionId'].encode()).hexdigest()
                key=f'archive-drive-folder/{name}/{account_key}'
                # Save the ID before creating the folder so a lost reply can be retried.
                folder_id=self.reserve_drive_id(key,lambda:drive.allocate(credentials.token))
                folder=drive.create_folder(folder_id,'Mini NVR - '+target['label'],credentials.token)
            with self.lock, self.ops.nvr.lock:
                latest=self.ops.config()
                if latest['archives'].get(name)!=original:
                    raise ValueError('Destination changed during authorization')
                store=self.secrets()
                store[ref]['refreshToken']=credentials.refresh_token
                self.ops.save(self.secret_file,store)
                target.update(accountId=user['permissionId'],accountName=user.get('emailAddress',''),
                              folderId=folder['id'],folderName=folder.get('name',''),disconnected=False)
                latest['archives'][name]=target
                self.ops.save(self.ops.path,latest)
            with self.ops.db() as db:
                db.execute("UPDATE jobs SET state='queued',due=0,attempts=0 WHERE kind IN ('archive','archive-check','archive-delete') AND dest=? AND endpoint=? AND state='failed' AND error='AuthorizationRequired'",
                           (name,storage_identity(target)))

    def change_state(self,name,op):
        guard=self.update_policy(name) if op in ('archive-pause','archive-resume') else self.hold(name)
        with guard, self.lock, self.ops.nvr.lock:
            cfg=self.ops.config()
            target=cfg['archives'][name]
            if not target.get('managed'):
                raise ValueError('Use the legacy destination settings')
            if op=='archive-remove':
                if target.get('required'):
                    raise ValueError('Cannot remove a required backup destination')
                del cfg['archives'][name]
                self.ops.save(self.ops.path,cfg)
                with self.ops.db() as db:
                    db.execute("UPDATE jobs SET state='cancelled',error='DestinationRemoved' WHERE kind IN ('archive','archive-check','archive-delete') AND dest=? AND state IN ('queued','failed','paused')",(name,))
            elif op=='archive-disconnect':
                target['disconnected']=True
                self.ops.save(self.ops.path,cfg)
            elif op=='archive-disable':
                target['backup_enabled']=False
                self.ops.save(self.ops.path,cfg)
                with self.ops.db() as db:
                    for row in db.execute("SELECT id FROM jobs WHERE kind IN ('archive','archive-check','archive-delete') AND dest=? AND state='running'",(name,)).fetchall():
                        self.ops.upload_progress.pop(row['id'],None)
                    db.execute("UPDATE jobs SET state='cancelled',error='DestinationDisabled',history_hidden=1 WHERE kind IN ('archive','archive-check','archive-delete') AND dest=? AND state IN ('queued','running','failed','paused')",(name,))
                    db.execute("UPDATE jobs SET history_hidden=1 WHERE kind IN ('archive','archive-check','archive-delete') AND dest=?",(name,))
                    db.execute("DELETE FROM observed WHERE name IN (?,?)",('delivery/archive/'+name+'/success','delivery/archive/'+name+'/error'))
            else:
                target['backup_enabled']=op=='archive-resume'
                self.ops.save(self.ops.path,cfg)
            if op in ('archive-remove','archive-disconnect'):
                store=self.secrets()
                ref=target.get('credentialRef')
                if not any(t.get('credentialRef')==ref and not t.get('disconnected') for t in cfg['archives'].values()):
                    if op=='archive-disconnect' and target['kind']=='drive':
                        store.get(ref,{}).pop('refreshToken',None)
                    else:
                        store.pop(ref,None)
                self.ops.save(self.secret_file,store)
            return {'ok':True}

    def rows(self,path,start,end,source='auto'):
        targets=self.ops.config().get('archives',{})
        if not targets or source=='local' or not self.ops.db_path.exists():
            return []
        with self.ops.db() as db:
            rows=db.execute('''SELECT * FROM archive_copies WHERE path=? AND start>=? AND start<?
                               AND start+duration>? AND availability='available' ORDER BY start LIMIT 5000''',
                            (path,start-600,end,start)).fetchall()
        result={}
        for row in rows:
            if (source!='auto' and row['dest']!=source) or not visible_copy(row,targets):
                continue
            entry=result.setdefault(row['recording'],{
                'id':row['recording'],'start':row['start'],'duration':row['duration'],'bytes':row['size'],
                'playable':True,'protected':bool(row['protected']),'remote':True,'codec':row['codec'],'type':row['type'],'copies':[]})
            entry['copies'].append({'id':row['dest'],'label':targets[row['dest']].get('label',row['dest']),
                                    'protected':bool(row['protected']),'managed':bool(targets[row['dest']].get('managed'))})
        return list(result.values())

    def candidates(self,recording,source):
        targets=self.ops.config().get('archives',{})
        with self.ops.db() as db:
            copies=[dict(row) for row in db.execute("SELECT * FROM archive_copies WHERE recording=? AND availability='available'",(recording,))
                    if (source=='auto' or row['dest']==source) and visible_copy(row,targets)]
        return sorted(copies,key=lambda row:(targets[row['dest']]['kind'] not in ('nas','smb'),
                                             targets[row['dest']].get('priority',100),row['dest']))

    @contextlib.contextmanager
    def media(self,row,start,length):
        name=row['dest']
        if not DESTINATION_ID.fullmatch(name):
            raise ValueError('Invalid destination ID')
        if not self.read_slots.acquire(timeout=1):
            raise ArchiveBusy('Archive playback is busy')
        claimed=False
        reader=(name,row['recording'])
        try:
            with self.lock:
                if self._blocks_read(*reader):
                    raise ArchiveBusy('Destination busy; try again')
                self.dest_readers[reader]=self.dest_readers.get(reader,0)+1
                claimed=True
            target=self.ops.config().get('archives',{}).get(name)
            if not target or not visible_copy(row,{name:target}):
                raise FileNotFoundError('Archive destination unavailable')
            with self.ops.db() as db:
                current=db.execute('''SELECT * FROM archive_copies WHERE recording=? AND dest=? AND identity=?
                                      AND availability='available' ''',(row['recording'],name,row['identity'])).fetchone()
            if current is None or current['locator']!=row['locator']:
                raise FileNotFoundError('Archive copy changed')
            backend=self.backend(name,target)
            with contextlib.ExitStack() as stack:
                try:
                    stream=stack.enter_context(backend.media(row['recording'],row['digest'],json.loads(row['locator']),start,length,row['size']))
                except Exception as error:
                    if target['kind'] in ('drive','s3') and missing_object(error):
                        self.record_availability(row,target,'missing')
                    raise
                yield stream
        finally:
            if claimed:
                with self.lock:
                    self.dest_readers[reader]-=1
                    if not self.dest_readers[reader]:
                        del self.dest_readers[reader]
            self.read_slots.release()

    def refresh(self,db,cfg,daily_bytes):
        result=[]
        cameras=self.ops.nvr.cams
        now=time.time()
        for name,target in cfg.get('archives',{}).items():
            identity=storage_identity(target)
            active=not target.get('disconnected') and (target.get('managed') or target.get('enabled'))
            key='archive-capacity/'+name+'/'+identity
            last=db.execute('SELECT value,stamp FROM observed WHERE name=?',(key,)).fetchone()
            error=db.execute('SELECT value,stamp FROM observed WHERE name=?',(key+'/error',)).fetchone()
            freshness=max(last['stamp'] if last else 0,error['stamp'] if error else 0)
            if active and now-freshness>=180 and not db.execute('''SELECT 1 FROM jobs
                    WHERE kind='archive-check' AND dest=? AND endpoint=? AND history_hidden=1
                      AND state IN ('queued','running') LIMIT 1''',(name,identity)).fetchone():
                self.ops.enqueue(db,'archive-check',name,target,{},str(int(now//180)))
            usage=db.execute("SELECT COALESCE(SUM(size),0),COUNT(*),MIN(start) FROM archive_copies WHERE dest=? AND identity=? AND availability='available'",(name,identity)).fetchone()
            pending=db.execute("""SELECT COUNT(*),COALESCE(SUM(json_extract(payload,'$.size')),0),MIN(created) FROM jobs
                                  WHERE kind='archive' AND dest=? AND endpoint=? AND state IN ('queued','running','failed')""",
                               (name,self.ops.job_identity('archive',target))).fetchone()
            failed=bool(error and (not last or error['stamp']>=last['stamp']))
            latest_capacity=json.loads(last['value']) if last else None
            status=('disconnected' if not active else 'needs-authorization' if failed and error['value']=='AuthorizationRequired'
                    else 'error' if failed else 'connected' if last else 'checking')
            if status=='connected' and latest_capacity.get('writable') is False:
                status='read-only'
            stale=bool(last and (failed or now-last['stamp']>360))
            free_bytes=latest_capacity.get('free') if status=='connected' and not stale else None
            estimate=backup_estimate(target,cameras,daily_bytes,usage[0],free_bytes)
            result.append({'id':name,'label':target.get('label',name),'kind':target['kind'],'status':status,
                           'backupEnabled':self.ops.backup_enabled(target),'managed':bool(target.get('managed')),'required':bool(target.get('required')),
                           'managedBytes':usage[0],'files':usage[1],
                           'oldest':usage[2],'quotaBytes':target.get('quotaBytes') or None,'pending':pending[0],
                           'pendingBytes':pending[1],'oldestPending':pending[2],'capacity':latest_capacity,
                           'updatedAt':last['stamp'] if last else None,'stale':stale,'backupEstimate':estimate})
            if active and target.get('managed') and target.get('autoCleanup'):
                self.retention(db,name,target,usage[0],now)
        self.summary=result

    def record_availability(self,row,target,availability):
        with self.ops.db() as db:
            updated=db.execute('''UPDATE archive_copies SET availability=?
                WHERE recording=? AND dest=? AND identity=? AND locator=?
                AND availability IN ('available','missing')''',
                (availability,row['recording'],row['dest'],row['identity'],row['locator']))
            if updated.rowcount and availability=='missing':
                endpoint=self.ops.job_identity('archive',target)
                self.ops.delete_archive_history(db,missing_copy=f"archive/{row['dest']}/{endpoint}/{row['recording']}")

    def reconcile(self,backend,name,target):
        """Check a small page of catalogued copies without listing an entire provider."""
        identity=storage_identity(target)
        cursor_key='archive-reconcile/'+name+'/'+identity
        with self.ops.db() as db:
            cursor=db.execute('SELECT value FROM observed WHERE name=?',(cursor_key,)).fetchone()
            rows=db.execute('''SELECT * FROM archive_copies WHERE dest=? AND identity=?
                               AND recording>? AND availability IN ('available','missing') ORDER BY recording LIMIT 3''',
                            (name,identity,cursor[0] if cursor else '')).fetchall()
        for row in rows:
            try:
                with backend.media(row['recording'],row['digest'],json.loads(row['locator']),0,1,row['size']) as stream:
                    if len(stream.read(1))!=1:
                        raise OSError('Archive copy is incomplete')
            except Exception as error:
                if not missing_object(error):
                    continue
                available='missing'
            else:
                available='available'
            self.record_availability(row,target,available)
        with self.ops.db() as db:
            db.execute('INSERT OR REPLACE INTO observed VALUES(?,?,?)',
                       (cursor_key,rows[-1]['recording'] if len(rows)==3 else '',time.time()))

    def select(self,db,name,target,data):
        camera=data.get('camera','')
        if camera and (not isinstance(camera,str) or camera not in self.ops.nvr.cams):
            raise ValueError('Invalid camera selection')
        if data.get('all') is True:
            start,end=0,32503680000
        else:
            start,end=data.get('start'),data.get('end')
            if (type(start) not in (int,float) or type(end) not in (int,float) or not all(map(math.isfinite,(start,end))) or
                    not 0<=start<end<=32503680000):
                raise ValueError('Select a valid date range')
        return db.execute('''SELECT * FROM archive_copies WHERE dest=? AND identity=? AND availability='available'
                             AND start>=? AND start+duration<=? AND (?='' OR path IN (?,?)) ORDER BY start LIMIT 501''',
                          (name,storage_identity(target),start,end,camera,camera,camera+'hd')).fetchall()

    @staticmethod
    def retention_mode(target):
        mode=target.get('deleteMode')
        if target.get('managed') and target.get('autoCleanup') and mode in MODES[target['kind']]:
            return mode
        return None

    def retention_allows(self,db,name,target,row,now):
        if not self.retention_mode(target) or not matches(target,row['path'],row['type']):
            return False
        days,quota=target.get('days',0),target.get('quotaBytes',0)
        if days and row['start']<now-days*86400:
            return True
        if not quota:
            return False
        used=db.execute("SELECT COALESCE(SUM(size),0) FROM archive_copies WHERE dest=? AND identity=? AND availability='available'",
                        (name,row['identity'])).fetchone()[0]
        return used>quota

    @staticmethod
    def retention_scope(name,target):
        query=["dest=?","identity=?","availability='available'","protected=0"]
        params=[name,storage_identity(target)]
        if target.get('cameras'):
            paths=[path for cam in target['cameras'] for path in (cam,cam+'hd')]
            query.append(f"path IN ({','.join('?' for _ in paths)})")
            params.extend(paths)
        if target.get('types'):
            query.append(f"type IN ({','.join('?' for _ in target['types'])})")
            params.extend(target['types'])
        return query,params

    def reclaimable_before(self,db,name,target,start):
        if not self.retention_mode(target):
            return 0
        query,params=self.retention_scope(name,target)
        query.append('start<?')
        params.append(start)
        return db.execute('SELECT COALESCE(SUM(size),0) FROM archive_copies WHERE '+' AND '.join(query),params).fetchone()[0]

    def retention(self,db,name,target,used,now):
        if not self.retention_mode(target):
            return
        days,quota=target.get('days',0),target.get('quotaBytes',0)
        if not days and (not quota or used<=quota):
            return
        identity=storage_identity(target)
        query,params=self.retention_scope(name,target)
        cutoff=now-days*86400 if days else None
        if not quota or used<=quota:
            query.append('start<?')
            params.append(cutoff)
        rows=db.execute('SELECT recording,size,start,verified_at FROM archive_copies WHERE '+
                        ' AND '.join(query)+' ORDER BY start,recording LIMIT 100',params).fetchall()
        for row in rows:
            if (cutoff is None or row['start']>=cutoff) and (not quota or used<=quota):
                break
            recording=row['recording']
            key=f"retention/{recording}/{row['verified_at']}"
            payload={'id':recording,'identity':identity,'origin':'retention'}
            self.ops.enqueue(db,'archive-delete',name,target,payload,key)
            # A still-existing copy can become eligible again under a later policy.
            db.execute("UPDATE jobs SET state='queued',attempts=0,due=0,error=NULL WHERE jobkey=? AND state='cancelled' AND error='ArchiveDeleteSkipped'",
                       (f'archive-delete/{name}/{identity}/{key}',))
            used-=row['size']

    def action(self,data,session):
        op=data['action']
        name=data.get('name','')
        if not isinstance(name,str) or name and not DESTINATION_ID.fullmatch(name):
            raise ValueError('Invalid destination ID')
        if op=='archive-settings':
            return self.list_settings()
        if op=='archive-save':
            return self.save_target(name,data['config'])
        if op=='archive-oauth':
            return self.oauth_start(name,session)
        if op in ('archive-disconnect','archive-remove','archive-pause','archive-resume','archive-disable'):
            if not name or data.get('confirm')!=op:
                raise ValueError('Confirm destination action')
            return self.change_state(name,op)
        if op=='archive-orphan-preview':
            return self.orphan_preview(session)
        if op=='archive-orphan-cancel':
            return self.orphan_cancel(data,session)
        cfg=self.ops.config()
        target=cfg.get('archives',{}).get(name)
        if not target or target.get('disconnected'):
            raise ValueError('Archive destination unavailable')
        if op=='archive-check':
            if target['kind']=='drive':
                if not self.drive_check_lock.acquire(blocking=False):
                    return {'ok':False}
                try:
                    self.backend(name,target).test()
                    return {'ok':True}
                except (OSError,ValueError,KeyError,ImportError):
                    return {'ok':False}
                finally:
                    self.drive_check_lock.release()
            with self.ops.db() as db:
                self.ops.enqueue(db,'archive-check',name,target,{'test':True},'manual/'+str(int(time.time()//15)))
            return {'queued':True}
        if op=='archive-protect':
            recording=data.get('id','')
            if not RECORDING_ID.fullmatch(recording) or type(data.get('protected')) is not bool:
                raise ValueError('Invalid archive protection')
            with self.update_policy(name,recording), self.ops.db() as db:
                latest=self.ops.config().get('archives',{}).get(name)
                if not latest or latest.get('disconnected') or storage_identity(latest)!=storage_identity(target):
                    raise ValueError('Archive destination unavailable')
                db.execute('UPDATE archive_copies SET protected=? WHERE dest=? AND identity=? AND recording=?',
                           (data['protected'],name,storage_identity(latest),recording))
            return {'ok':True}
        if op in ('archive-backfill-preview','archive-backfill'):
            return self.backfill(data,name,target)
        if not target.get('managed'):
            raise ValueError('Legacy archive objects are excluded from deletion')
        if op=='archive-delete-preview':
            mode=data.get('mode')
            if mode not in MODES[target['kind']]:
                raise ValueError('Choose the deletion mode')
            with self.ops.db() as db:
                rows=self.select(db,name,target,data)
            if len(rows)>500:
                raise ValueError('Select a smaller range (maximum 500 copies)')
            rows=[row for row in rows if not data.get('id') or row['recording']==data['id']]
            allowed=[row for row in rows if not row['protected']]
            token=secrets.token_urlsafe(24)
            identity=storage_identity(target)
            with self.lock:
                now=time.monotonic()
                self.plans={key:value for key,value in self.plans.items() if value[0]>now}
                while len(self.plans)>=20:
                    del self.plans[next(iter(self.plans))]
                self.plans[token]=(now+120,session,name,identity,mode,[row['recording'] for row in allowed])
            return {'token':token,'count':len(allowed),'bytes':sum(row['size'] for row in allowed),
                    'protected':len(rows)-len(allowed),'mode':mode,'label':target.get('label',name)}
        if op=='archive-delete' and data.get('confirm')=='DELETE':
            with self.lock:
                plan=self.plans.pop(data.get('token'),None)
            identity=storage_identity(target)
            if not plan or plan[0]<time.monotonic() or plan[1:4]!=(session,name,identity):
                raise ValueError('Preview has expired or destination changed')
            with self.ops.db() as db:
                for recording in plan[5]:
                    payload={'id':recording,'identity':identity,'mode':plan[4],'origin':'manual'}
                    self.ops.enqueue(db,'archive-delete',name,target,payload,'manual/'+recording+'/'+plan[4])
            return {'queued':len(plan[5])}
        raise ValueError('Unknown archive action')

    def backfill(self,data,name,target):
        start,end=data.get('start'),data.get('end')
        camera=data.get('camera','')
        if (type(start) not in (int,float) or type(end) not in (int,float) or not all(map(math.isfinite,(start,end))) or
                not 0<=start<end or end-start>90*86400 or camera and camera not in self.ops.nvr.cams):
            raise ValueError('Select a camera and a range up to 90 days')
        rows=[r for r in self.ops.nvr.scan() if start<=r['start']<end and r['playable'] and not r['protected'] and
              r['file'].endswith('.mp4') and (not camera or r['path'].removesuffix('hd')==camera)]
        rows=[(row,self.ops.archive_type(row)) for row in rows]
        rows=[(row,kind) for row,kind in rows if matches(target,row['path'],kind)]
        if len(rows)>5000:
            raise ValueError('Select a smaller range (maximum 5000 segments)')
        if data['action']=='archive-backfill':
            if data.get('confirm')!='BACKUP' or not self.ops.backup_enabled(target):
                raise ValueError('Enable backup and confirm the backfill')
            with self.ops.db() as db:
                queued=db.execute("SELECT COUNT(*) FROM jobs WHERE kind='archive' AND state IN ('queued','running','failed')").fetchone()[0]
                if queued+len(rows)>MAX_QUEUE:
                    raise ValueError('Archive backlog is full')
                for row,kind in rows:
                    self.ops.enqueue_archive(db,name,target,row,kind)
        return {'count':len(rows),'bytes':sum(row['size'] for row,_ in rows)}

    def orphan_preview(self,session):
        cfg=self.ops.config()
        configured=set(cfg.get('archives',{}))
        if not self.ops.db_path.exists():
            return {'token':'','total':0,'destinations':[]}
        with self.ops.db() as db:
            rows=db.execute(
                "SELECT dest,COUNT(*) FROM jobs WHERE state='queued' AND kind IN ('archive','archive-check','archive-delete') GROUP BY dest"
            ).fetchall()
        missing=[{'dest':row[0],'count':row[1]} for row in sorted(rows,key=lambda item:item[0]) if row[0] not in configured and row[1]>0]
        total=sum(item['count'] for item in missing)
        token=''
        if total:
            token=secrets.token_urlsafe(24)
            with self.lock:
                now=time.monotonic()
                self.orphan_plans={key:value for key,value in self.orphan_plans.items() if value[0]>now}
                while len(self.orphan_plans)>=20:
                    del self.orphan_plans[next(iter(self.orphan_plans))]
                self.orphan_plans[token]=(now+120,session,tuple(item['dest'] for item in missing))
        return {'token':token,'total':total,'destinations':missing}

    def orphan_cancel(self,data,session):
        if data.get('confirm')!='CANCEL ORPHANS':
            raise ValueError('Confirm orphan cleanup')
        token=data.get('token')
        with self.lock:
            plan=self.orphan_plans.pop(token,None) if isinstance(token,str) else None
            if not plan or plan[0]<time.monotonic() or plan[1]!=session:
                raise ValueError('Preview has expired or destination changed')
            configured=set(self.ops.config().get('archives',{}))
            eligible=[dest for dest in plan[2] if dest not in configured]
            if not eligible or not self.ops.db_path.exists():
                return {'cancelled':0,'destinations':[]}
            with self.ops.db() as db:
                cur=db.execute(
                    f"UPDATE jobs SET state='cancelled',error='DestinationRemoved' "
                    f"WHERE state='queued' AND kind IN ('archive','archive-check','archive-delete') "
                    f"AND dest IN ({','.join('?' for _ in eligible)})",
                    eligible,
                )
                return {'cancelled':cur.rowcount,'destinations':eligible}
