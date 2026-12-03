"""Integration with a mounted NFS export and an authenticated TLS S3-compatible server."""
import hashlib
from io import BytesIO
import os
from pathlib import Path
import secrets
import subprocess
import sys
from tempfile import TemporaryDirectory
from botocore.exceptions import ClientError
from archive import NAS, S3


def check(backend,clip):
    data=clip.read_bytes()
    digest=hashlib.sha256(data).hexdigest()
    backend.test()
    for _ in range(2):
        with clip.open('rb') as src:
            backend.put(src,digest)
    restored=BytesIO()
    assert backend.restore(digest,restored)==digest and restored.getvalue()==data
    decoded=subprocess.run(['ffmpeg','-v','error','-i','pipe:0','-frames:v','2','-f','framemd5','-'],
                           input=restored.getvalue(),capture_output=True,timeout=10,check=True)
    assert len([row for row in decoded.stdout.splitlines() if row.startswith(b'0,')])==2
    return digest


if __name__=='__main__':
    clip,mount=map(Path,sys.argv[1:3])
    nas=NAS({'mount':str(mount),'source':'127.0.0.1:'+sys.argv[3]})
    digest=check(nas,clip)
    assert len(list(mount.glob('mini-nvr-*.mp4')))==1
    class Interrupted(BytesIO):
        def read(self,size=-1):
            if self.tell():
                raise OSError('Simulated interruption')
            return super().read(256)
    try:
        nas.put(Interrupted(clip.read_bytes()),'0'*64)
    except OSError:
        pass
    else:
        raise AssertionError('Incomplete upload accepted')
    assert len(list(mount.iterdir()))==1
    (mount/('mini-nvr-'+digest+'.mp4')).write_bytes(b'injected checksum mismatch')
    try:
        nas.put(BytesIO(clip.read_bytes()),digest)
    except OSError:
        pass
    else:
        raise AssertionError('Corrupt object accepted')
    config={'bucket':'nvr-fixture','endpoint':os.environ['NVR_S3_URL'],'region':'us-east-1',
        'accessKey':os.environ['MINIO_ROOT_USER'],'secretKey':os.environ['MINIO_ROOT_PASSWORD']}
    s3=S3(config)
    s3.client.create_bucket(Bucket=config['bucket'])
    check(s3,clip)
    assert s3.client.list_objects_v2(Bucket=config['bucket'])['KeyCount']==1
    try:
        S3({**config,'secretKey':secrets.token_hex(32)}).test()
    except ClientError:
        pass
    else:
        raise AssertionError('Bad S3 credential accepted')
    s3.client.put_object(Bucket=config['bucket'],Key='mini-nvr/'+digest+'.mp4',Body=b'partial')
    try:
        s3.put(BytesIO(clip.read_bytes()),digest)
    except OSError:
        pass
    else:
        raise AssertionError('Corrupt S3 object accepted')
    print('PASS mounted NFS and TLS S3: write, retry, read-back, exact MP4 restore, mismatch and denied credentials')
