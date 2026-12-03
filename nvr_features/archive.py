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
from pathlib import Path
from urllib.parse import urlsplit

BLOCK = 1024 * 1024
DIGEST = re.compile('[0-9a-f]{64}')


def copy_digest(src, out=None):
    digest = hashlib.sha256()
    while True:
        block = src.read(BLOCK)
        if not block:
            return digest.hexdigest()
        digest.update(block)
        if out is not None:
            out.write(block)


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

    @contextlib.contextmanager
    def folder(self):
        if not self.path.is_absolute() or self.path==Path('/') or self.path.resolve()!=self.path:
            raise OSError('Invalid NAS mount')
        mount_id,fs,source=mount_source(self.path)
        if fs not in ('nfs','nfs4','cifs','smb3') or source!=self.source:
            raise OSError('NAS identity mismatch')
        fd=os.open(self.path,os.O_DIRECTORY|os.O_RDONLY|os.O_NOFOLLOW)
        try:
            info=Path(f'/proc/self/fdinfo/{fd}').read_text()
            if not re.search(rf'^mnt_id:\s*{mount_id}$',info,re.M) or os.fstatvfs(fd).f_flag & os.ST_RDONLY:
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

    def put(self,src,digest):
        key='mini-nvr-'+digest+'.mp4'
        with self.folder() as fd:
            try:
                with self.read(fd,key) as existing:
                    if copy_digest(existing)!=digest:
                        raise OSError('Existing NAS object has a different checksum')
                return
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

    def restore(self,digest,out):
        with self.folder() as fd, self.read(fd,'mini-nvr-'+digest+'.mp4') as src:
            return copy_digest(src,out)


class S3:
    def __init__(self,cfg):
        import boto3
        from botocore.config import Config
        u=urlsplit(cfg['endpoint'])
        if u.scheme!='https' or not u.hostname or u.username or u.password or u.query or u.fragment:
            raise ValueError('S3 requires an HTTPS endpoint')
        self.client=boto3.client('s3',endpoint_url=cfg['endpoint'],region_name=cfg['region'],
            aws_access_key_id=cfg['accessKey'],aws_secret_access_key=cfg['secretKey'],
            config=Config(connect_timeout=5,read_timeout=30,retries={'max_attempts':2},
                          s3={'addressing_style':'path'},signature_version='s3v4'))
        self.bucket=cfg['bucket']

    def test(self):
        self.client.head_bucket(Bucket=self.bucket)

    def restore(self,digest,out):
        result=self.client.get_object(Bucket=self.bucket,Key='mini-nvr/'+digest+'.mp4')
        with contextlib.closing(result['Body']) as src:
            return copy_digest(src,out)

    def put(self,src,digest):
        from botocore.exceptions import ClientError
        try:
            actual=self.restore(digest,None)
        except ClientError as exc:
            if exc.response.get('Error',{}).get('Code') not in ('NoSuchKey','404','NotFound'):
                raise
            # Single immutable object key; retry after an indeterminate PUT checks the object first.
            self.client.put_object(Bucket=self.bucket,Key='mini-nvr/'+digest+'.mp4',
                                   Body=src,ContentType='video/mp4',Metadata={'sha256':digest})
            actual=self.restore(digest,None)
        if actual!=digest:
            raise OSError('S3 read-back checksum mismatch')


def destination(cfg):
    if cfg.get('kind')=='nas':
        return NAS(cfg)
    if cfg.get('kind')=='s3':
        return S3(cfg)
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
