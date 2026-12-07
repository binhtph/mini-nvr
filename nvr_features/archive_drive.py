"""Google Drive file-scoped OAuth and verified archive storage."""

import contextlib
import re
import threading
import time
from urllib.parse import urlsplit

from .archive import capacity, copy_digest, object_name


API = 'https://www.googleapis.com/drive/v3'
UPLOAD = 'https://www.googleapis.com/upload/drive/v3/files'
SCOPE = 'https://www.googleapis.com/auth/drive.file'
FOLDER = 'application/vnd.google-apps.folder'
IDENTIFIER = re.compile(r'[A-Za-z0-9_-]{1,160}')
CHUNK = 1024 * 1024
META = 'id,name,parents,trashed,size,sha256Checksum,appProperties,mimeType'
AUTH_LOCK = threading.RLock()
AUTH_CACHE = {}


class AuthorizationRequired(OSError):
    pass


def oauth_flow(config, state=None, verifier=None):
    from google_auth_oauthlib.flow import Flow

    client = {'client_id':config['clientId'],'client_secret':config['clientSecret'],
              'auth_uri':'https://accounts.google.com/o/oauth2/v2/auth',
              'token_uri':'https://oauth2.googleapis.com/token'}
    return Flow.from_client_config({'web':client}, scopes=[SCOPE], state=state,
                                   redirect_uri=config['redirectUri'], code_verifier=verifier,
                                   autogenerate_code_verifier=verifier is None)


class Drive:
    def __init__(self,cfg):
        self.cfg=cfg
        self.folder=cfg.get('folderId')
        self.namespace=cfg.get('_namespace','')
        self.id_store=cfg.get('_drive_id')

    def access_token(self):
        from google.auth.exceptions import RefreshError
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials

        cfg=self.cfg
        refresh=cfg.get('refreshToken')
        if not refresh:
            raise AuthorizationRequired('Drive authorization required')
        cache_key=(cfg['clientId'],refresh,cfg['clientSecret'])
        with AUTH_LOCK:
            cached=AUTH_CACHE.get(cache_key)
            if cached and cached[1]>time.monotonic():
                return cached[0]
            credential=Credentials(None,refresh_token=refresh,token_uri='https://oauth2.googleapis.com/token',
                                   client_id=cfg['clientId'],client_secret=cfg['clientSecret'],scopes=[SCOPE])
            request=Request()
            try:
                credential.refresh(lambda *args,**kwargs: request(*args,**dict(kwargs,timeout=20)))
            except RefreshError as exc:
                if getattr(exc,'retryable',False):
                    raise OSError('Drive token endpoint unavailable') from None
                raise AuthorizationRequired('Drive authorization expired or revoked') from None
            finally:
                request.session.close()
            if credential.refresh_token!=refresh and cfg.get('_rotate_token'):
                cfg['_rotate_token'](refresh,credential.refresh_token)
                cache_key=(cfg['clientId'],credential.refresh_token,cfg['clientSecret'])
            AUTH_CACHE[cache_key]=(credential.token,time.monotonic()+240)
            while len(AUTH_CACHE)>32:
                del AUTH_CACHE[next(iter(AUTH_CACHE))]
            return credential.token

    def request(self,method,url,*,expected=(200,),token=None,headers=None,**args):
        import requests

        address=urlsplit(url)
        if address.scheme!='https' or address.netloc!='www.googleapis.com' or not address.path.startswith(('/drive/v3/','/upload/drive/v3/')):
            raise ValueError('Invalid Drive service URL')
        response=requests.request(method,url,headers={'Authorization':'Bearer '+(token or self.access_token()),**(headers or {})},
                                  timeout=(5,25),allow_redirects=False,**args)
        if response.status_code in expected:
            return response
        status=response.status_code
        response.close()
        if status==401:
            raise AuthorizationRequired('Drive authorization expired or revoked')
        if status==404:
            raise FileNotFoundError('Drive file missing')
        raise OSError(f'Drive HTTP {status}')

    def json(self,method,route,**kwargs):
        with self.request(method,API+'/'+route,**kwargs) as response:
            return response.json()

    def account(self,token=None):
        return self.json('GET','about',params={'fields':'user(permissionId,emailAddress),storageQuota'},token=token)

    def check_folder(self,folder,token=None):
        if not IDENTIFIER.fullmatch(folder or ''):
            raise ValueError('Invalid Drive folder ID')
        result=self.json('GET','files/'+folder,params={'fields':'id,name,trashed,mimeType,capabilities(canAddChildren)'},token=token)
        if result.get('trashed') or result.get('mimeType')!=FOLDER or not result.get('capabilities',{}).get('canAddChildren'):
            raise OSError('Drive folder is not writable')
        return result

    def create_folder(self,name,token=None):
        return self.json('POST','files',params={'fields':'id,name'},token=token,
                         json={'name':name,'mimeType':FOLDER})

    def capacity(self):
        account=self.account()
        if account['user']['permissionId']!=self.cfg['accountId']:
            raise AuthorizationRequired('Drive account changed')
        self.check_folder(self.folder)
        quota=account.get('storageQuota',{})
        total=int(quota['limit']) if 'limit' in quota else None
        used=int(quota['usage']) if 'usage' in quota else None
        free=max(0,total-used) if total is not None and used is not None else None
        return capacity(total,used,free,'drive:'+account['user']['permissionId'])

    def test(self):
        if self.account()['user']['permissionId']!=self.cfg['accountId']:
            raise AuthorizationRequired('Drive account changed')
        self.check_folder(self.folder)

    def allocate(self):
        file_id=self.json('GET','files/generateIds',params={'count':1,'space':'drive'})['ids'][0]
        if not IDENTIFIER.fullmatch(file_id):
            raise OSError('Invalid generated Drive ID')
        return file_id

    def owned(self,file_id,recording,digest,allow_trashed=False):
        if not IDENTIFIER.fullmatch(file_id):
            raise ValueError('Invalid Drive file ID')
        info=self.json('GET','files/'+file_id,params={'fields':META})
        if (self.folder not in info.get('parents',[]) or info.get('trashed') and not allow_trashed or
                info.get('appProperties')!={'nvr_namespace':self.namespace,'nvr_recording':recording} or
                info.get('sha256Checksum')!=digest):
            raise OSError('Drive object failed identity or checksum verification')
        return info

    def put(self,src,digest,recording):
        name=object_name(digest,self.namespace,recording)
        file_id=self.id_store(self.allocate)
        try:
            self.owned(file_id,recording,digest)
        except FileNotFoundError:
            size=src.seek(0,2)
            src.seek(0)
            metadata={'id':file_id,'name':name,'parents':[self.folder],
                      'appProperties':{'nvr_namespace':self.namespace,'nvr_recording':recording}}
            with self.request('POST',UPLOAD,params={'uploadType':'resumable'},json=metadata,
                              headers={'X-Upload-Content-Type':'video/mp4','X-Upload-Content-Length':str(size)}) as response:
                location=response.headers['Location']
            for offset in range(0,size,CHUNK):
                data=src.read(min(CHUNK,size-offset))
                if len(data)!=min(CHUNK,size-offset):
                    raise OSError('Source truncated during Drive upload')
                end=offset+len(data)-1
                expected=(200,201) if end==size-1 else (308,)
                with self.request('PUT',location,headers={'Content-Type':'video/mp4','Content-Range':f'bytes {offset}-{end}/{size}'},
                                  expected=expected,data=data) as uploaded:
                    if uploaded.status_code==308 and uploaded.headers.get('Range')!=f'bytes=0-{end}':
                        raise OSError('Drive did not commit the uploaded range')
            self.owned(file_id,recording,digest)
        with self.request('GET',API+'/files/'+file_id,params={'alt':'media'},stream=True) as response:
            if copy_digest(response.raw)!=digest:
                raise OSError('Drive read-back checksum mismatch')
        return {'key':file_id}

    @contextlib.contextmanager
    def media(self,recording,digest,locator,start,length,size):
        key=locator['key']
        if int(self.owned(key,recording,digest)['size'])!=size:
            raise OSError('Drive object size changed')
        end=start+length-1
        with self.request('GET',API+'/files/'+key,params={'alt':'media'},stream=True,
                          expected=(206,),headers={'Range':f'bytes={start}-{end}'}) as response:
            if response.headers.get('Content-Range')!=f'bytes {start}-{end}/{size}':
                raise OSError('Invalid Drive byte range')
            yield response.raw

    def delete(self,recording,digest,locator,mode):
        key=locator['key']
        try:
            info=self.owned(key,recording,digest,allow_trashed=mode=='trash')
        except FileNotFoundError:
            return
        if mode=='trash':
            if not info.get('trashed'):
                self.json('PATCH','files/'+key,json={'trashed':True})
        elif mode=='permanent':
            with self.request('DELETE',API+'/files/'+key,expected=(204,)):
                pass
        else:
            raise ValueError('Choose the Drive deletion mode')
