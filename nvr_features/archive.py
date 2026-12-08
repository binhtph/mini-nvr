"""Archive completed clips to a verified NAS mount or S3 and restore by SHA-256."""
import argparse
import contextlib
import hashlib
import json
import os
import re
import secrets
import stat
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

BLOCK = 1024 * 1024
DIGEST = re.compile('[0-9a-f]{64}')


def object_name(digest, namespace='', recording=''):
    if not DIGEST.fullmatch(digest):
        raise ValueError('Invalid archive digest')
    if namespace:
        if not re.fullmatch(r'[0-9a-f]{32}-[0-9a-f]{64}', namespace) or not re.fullmatch(r'[0-9a-f]{32}', recording):
            raise ValueError('Invalid archive identity')
        return f'{namespace}-{recording}-{digest}.mp4'
    return digest + '.mp4'


def capacity(total=None, used=None, free=None, pool=None):
    return {'total': total, 'used': used, 'free': free, 'pool': pool}


def missing_object(error):
    response=getattr(error,'response',None)
    code=response.get('Error',{}).get('Code') if isinstance(response,dict) else None
    return isinstance(error,FileNotFoundError) or code in {'404','NoSuchKey','NoSuchVersion','NotFound'}


def copy_digest(src, out=None):
    digest = hashlib.sha256()
    while True:
        block = src.read(BLOCK)
        if not block:
            return digest.hexdigest()
        digest.update(block)
        if out is not None:
            out.write(block)


class LimitedReader:
    """Pace reads from one immutable file without buffering the full segment."""

    def __init__(self,source,bytes_per_second,progress=None):
        self.source=source
        self.rate=bytes_per_second
        self.progress=progress
        self.deadline=time.monotonic()

    def __getattr__(self,name):
        return getattr(self.source,name)

    def read(self,size=BLOCK):
        data=self.source.read(size if size>=0 else BLOCK)
        if self.rate and data:
            now=time.monotonic()
            self.deadline=max(now,self.deadline)+len(data)/self.rate
            time.sleep(self.deadline-now)
        if self.progress and data:
            self.progress(self.source.tell())
        return data


def mount_source(path):
    def decode(value):
        return re.sub(r'\\([0-7]{3})', lambda m:chr(int(m[1],8)),value)
    for line in reversed(Path('/proc/self/mountinfo').read_text().splitlines()):
        pre,post=line.split(' - ',1)
        fields=pre.split()
        if decode(fields[4])==str(path):
            fs,source,*_=post.split()
            return int(fields[0]), fs, decode(source)
    raise OSError('NAS mount missing')


class NAS:
    def __init__(self,cfg):
        self.path=Path(cfg['mount'])
        self.source=cfg['source']
        self.namespace=cfg.get('_namespace','')

    @contextlib.contextmanager
    def folder(self, writable=True):
        if not self.path.is_absolute() or self.path==Path('/') or self.path.resolve()!=self.path:
            raise OSError('Invalid NAS mount')
        mount_id,fs,source=mount_source(self.path)
        if fs not in ('nfs','nfs4','cifs','smb3') or source!=self.source:
            raise OSError('NAS identity mismatch')
        fd=os.open(self.path,os.O_DIRECTORY|os.O_RDONLY|os.O_NOFOLLOW)
        try:
            info=Path(f'/proc/self/fdinfo/{fd}').read_text()
            if not re.search(rf'^mnt_id:\s*{mount_id}$',info,re.M) or (writable and os.fstatvfs(fd).f_flag & os.ST_RDONLY):
                raise OSError('NAS mount changed or read-only')
            yield fd
        finally:
            os.close(fd)

    def test(self):
        with self.folder() as fd:
            name='.nvr-test-'+secrets.token_hex(12)
            with os.fdopen(os.open(name,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600,dir_fd=fd),'wb') as out:
                out.write(b'NVR')
            os.unlink(name,dir_fd=fd)

    @staticmethod
    def read(fd,key):
        src=os.fdopen(os.open(key,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd),'rb')
        if not stat.S_ISREG(os.fstat(src.fileno()).st_mode):
            src.close()
            raise OSError('Invalid archive object')
        return src

    def key(self,digest,recording=''):
        return 'mini-nvr-' + object_name(digest,self.namespace,recording)

    def put(self,src,digest,recording=''):
        key=self.key(digest,recording)
        with self.folder() as fd:
            try:
                with self.read(fd,key) as existing:
                    if copy_digest(existing)!=digest:
                        raise OSError('Existing NAS object has a different checksum')
                return {'key':key}
            except FileNotFoundError:
                pass
            temp='.'+key+'.'+secrets.token_hex(6)
            try:
                with os.fdopen(os.open(temp,os.O_EXCL|os.O_CREAT|os.O_WRONLY,0o600,dir_fd=fd),'wb') as out:
                    if copy_digest(src,out)!=digest:
                        raise OSError('Clip changed during copy')
                    out.flush()
                    os.fsync(out.fileno())
                with self.read(fd,temp) as saved:
                    if copy_digest(saved)!=digest:
                        raise OSError('NAS read-back checksum mismatch')
                os.replace(temp,key,src_dir_fd=fd,dst_dir_fd=fd)
            finally:
                try:
                    os.unlink(temp,dir_fd=fd)
                except FileNotFoundError:
                    pass
        return {'key':key}

    def restore(self,digest,out):
        with self.folder(writable=False) as fd, self.read(fd,'mini-nvr-'+object_name(digest)) as src:
            return copy_digest(src,out)

    @contextlib.contextmanager
    def media(self,recording,digest,locator,start,length,size):
        key=self.key(digest,recording)
        if locator.get('key') != key:
            raise ValueError('Archive identity changed')
        with self.folder(writable=False) as fd, self.read(fd,key) as src:
            if os.fstat(src.fileno()).st_size != size:
                raise OSError('Archive size changed')
            src.seek(start)
            yield src

    def capacity(self):
        with self.folder(writable=False) as fd:
            fs=os.fstatvfs(fd)
            return {**capacity(fs.f_blocks*fs.f_frsize,(fs.f_blocks-fs.f_bfree)*fs.f_frsize,
                               fs.f_bavail*fs.f_frsize, 'nas:'+str(os.fstat(fd).st_dev)),
                    'writable':not bool(fs.f_flag & os.ST_RDONLY)}

    def delete(self,recording,digest,locator,mode):
        key=self.key(digest,recording)
        if not self.namespace or locator.get('key') != key or mode != 'permanent':
            raise ValueError('Unsupported archive deletion')
        with self.folder() as fd:
            try:
                src=self.read(fd,key)
            except FileNotFoundError:
                return
            with src:
                if copy_digest(src)!=digest or not os.path.samestat(os.fstat(src.fileno()),os.stat(key,dir_fd=fd,follow_symlinks=False)):
                    raise OSError('Archive object changed')
                os.unlink(key,dir_fd=fd)


class S3:
    def __init__(self,cfg):
        import boto3
        from botocore.config import Config
        u=urlsplit(cfg['endpoint'])
        if u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment:
            raise ValueError('S3 requires an HTTPS endpoint')
        self.client=boto3.client('s3',endpoint_url=cfg['endpoint'],region_name=cfg['region'],
            aws_access_key_id=cfg['accessKey'],aws_secret_access_key=cfg['secretKey'],
            aws_session_token=cfg.get('sessionToken') or None,verify=cfg.get('caFile') or None,
            config=Config(connect_timeout=5,read_timeout=30,retries={'max_attempts':2},
                          s3={'addressing_style':cfg.get('addressingStyle','path')},signature_version='s3v4'))
        self.bucket=cfg['bucket']
        self.namespace=cfg.get('_namespace','')
        self.prefix=(cfg['prefix']+'/' if cfg.get('prefix') else '')+'mini-nvr/'

    def test(self):
        if not self.namespace:
            self.client.head_bucket(Bucket=self.bucket)
            return
        key=self.prefix+self.namespace+'-probe-'+secrets.token_hex(12)
        self.client.list_objects_v2(Bucket=self.bucket,Prefix=self.prefix+self.namespace,MaxKeys=1)
        placed=self.client.put_object(Bucket=self.bucket,Key=key,Body=b'NVR')
        version={'VersionId':placed['VersionId']} if placed.get('VersionId') else {}
        try:
            response=self.client.get_object(Bucket=self.bucket,Key=key,**version)
            with contextlib.closing(response['Body']) as body:
                if body.read(4)!=b'NVR':
                    raise OSError('S3 probe read-back mismatch')
        finally:
            self.client.delete_object(Bucket=self.bucket,Key=key,**version)

    def key(self,digest,recording=''):
        return self.prefix + object_name(digest,self.namespace,recording)

    def restore(self,digest,out):
        result=self.client.get_object(Bucket=self.bucket,Key=self.prefix+object_name(digest))
        with contextlib.closing(result['Body']) as src:
            return copy_digest(src,out)

    def put(self,src,digest,recording=''):
        from botocore.exceptions import ClientError
        key=self.key(digest,recording)
        try:
            response=self.client.get_object(Bucket=self.bucket,Key=key)
        except ClientError as exc:
            if exc.response.get('Error',{}).get('Code') not in ('NoSuchKey','404','NotFound'):
                raise
            # Single immutable object key; retry after an indeterminate PUT checks the object first.
            self.client.put_object(Bucket=self.bucket,Key=key,
                                   Body=src,ContentType='video/mp4',Metadata={'sha256':digest})
            response=self.client.get_object(Bucket=self.bucket,Key=key)
        with contextlib.closing(response['Body']) as body:
            actual=copy_digest(body)
        if actual!=digest:
            raise OSError('S3 read-back checksum mismatch')
        return {'key':key,'version':response.get('VersionId'),'etag':response.get('ETag')}

    def capacity(self):
        self.client.list_objects_v2(Bucket=self.bucket,Prefix=self.prefix+self.namespace,MaxKeys=1)
        return capacity()

    @contextlib.contextmanager
    def media(self,recording,digest,locator,start,length,size):
        key=self.key(digest,recording)
        if locator.get('key') != key:
            raise ValueError('Archive identity changed')
        extra={'VersionId':locator['version']} if locator.get('version') else {}
        end=start+length-1
        response=self.client.get_object(Bucket=self.bucket,Key=key,Range=f'bytes={start}-{end}',**extra)
        with contextlib.closing(response['Body']) as body:
            if (response.get('ContentRange')!=f'bytes {start}-{end}/{size}' or
                    response.get('ContentLength')!=length or response.get('ETag')!=locator.get('etag')):
                raise OSError('Archive byte range changed')
            yield body

    def delete(self,recording,digest,locator,mode):
        from botocore.exceptions import ClientError
        key=self.key(digest,recording)
        if not self.namespace or locator.get('key') != key or mode not in ('marker','permanent'):
            raise ValueError('Unsupported archive deletion')
        version=locator.get('version')
        extra={'VersionId':version} if mode=='permanent' and version else {}
        try:
            head=self.client.head_object(Bucket=self.bucket,Key=key,**extra)
        except ClientError as exc:
            if exc.response.get('Error',{}).get('Code') not in ('NoSuchKey','NoSuchVersion','404','NotFound'):
                raise
            return
        if head.get('ETag')!=locator.get('etag') or head.get('VersionId')!=version:
            raise OSError('Archive object changed')
        if any(head.get(field) for field in ('ObjectLockMode','ObjectLockRetainUntilDate','ObjectLockLegalHoldStatus')):
            raise OSError('Archive object is locked')
        # Without a version ID, do not allow an intervening replacement between HEAD and DELETE.
        if not extra:
            if 'IfMatch' not in self.client.meta.service_model.operation_model('DeleteObject').input_shape.members:
                raise OSError('Conditional S3 deletes require a newer boto3/botocore')
            extra['IfMatch']=head['ETag']
        self.client.delete_object(Bucket=self.bucket,Key=key,**extra)


def destination(cfg):
    if cfg.get('kind')=='nas':
        return NAS(cfg)
    if cfg.get('kind')=='s3':
        return S3(cfg)
    if cfg.get('kind')=='smb':
        from .archive_smb import SMB
        return SMB(cfg)
    if cfg.get('kind')=='drive':
        from .archive_drive import Drive
        return Drive(cfg)
    raise ValueError('Unknown archive backend')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--config',type=Path,required=True,help='Operator-owned advanced.json')
    p.add_argument('action',choices=('test','restore'))
    p.add_argument('backend')
    p.add_argument('--sha256')
    p.add_argument('--output',type=Path,help='New file outside the recording tree')
    args=p.parse_args()
    backend=destination(json.loads(args.config.read_text())['archives'][args.backend])
    if args.action=='test':
        backend.test()
        return
    if not DIGEST.fullmatch(args.sha256 or '') or not args.output:
        p.error('Restore requires --sha256 and --output')
    # The destination becomes visible only after verification and is never overwritten.
    import tempfile
    with tempfile.NamedTemporaryFile(dir=args.output.parent) as out:
        if backend.restore(args.sha256,out)!=args.sha256:
            raise OSError('Restore checksum mismatch')
        out.flush()
        os.fsync(out.fileno())
        os.link(out.name,args.output)
    print('Verified',args.sha256)


if __name__=='__main__':
    try:
        main()
    except Exception as error:
        sys.exit('Archive operation failed ('+type(error).__name__+')')
