#!/usr/bin/env python3
"""Read gzip tar on stdin; extract regular allowlisted files into an empty stage only."""
import os,sys,tarfile,shutil
from pathlib import Path,PurePosixPath
ROOT_FILES={'.env','.fresh-nvr','.storage-mount','docker-compose.yml','docker-compose.override.yml','mediamtx.yml','cleanup.py','status.sh','README.md','VERSION','backup-project.sh','resume-install.sh','uninstall.sh'}
WEB_FILES={'webui/docker-compose.yml','webui/nginx.conf','webui/.htpasswd','webui/html/index.html','webui/html/nvr.css','webui/html/nvr.js'}
REQUIRED={'.env','.fresh-nvr','.storage-mount','docker-compose.yml','mediamtx.yml','cleanup.py','config/storage.json','config/cameras.json','webui/docker-compose.yml','webui/nginx.conf','webui/.htpasswd','webui/html/index.html'}
def unpack(stream,root):
    if not root.is_dir() or root.is_symlink() or any(root.iterdir()):raise ValueError('Stage must be an empty directory')
    seen=set(); total=0
    with tarfile.open(fileobj=stream,mode='r|gz') as archive:
        for item in archive:
            name=item.name.rstrip('/'); path=PurePosixPath(name)
            if path.is_absolute() or not name or any(part in ('..','.') for part in name.split('/')) or '\\' in name or name in seen or len(seen)>=4096:raise ValueError('Unsafe archive path')
            if not (name in ROOT_FILES or name in WEB_FILES or name in ('webui','webui/html') or path.parts[0] in ('config','backend','system')):raise ValueError('Unexpected archive member: '+name)
            if not item.isdir() and not item.isfile():raise ValueError('Archive links or special files are not permitted')
            total+=item.size
            if total>64*1024**2:raise ValueError('Archive exceeds configuration limit 64 MiB')
            seen.add(name); out=root.joinpath(*path.parts)
            if item.isdir():out.mkdir(parents=True,exist_ok=True,mode=0o700);continue
            out.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
            fd=os.open(out,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            with os.fdopen(fd,'wb') as target,archive.extractfile(item) as src:shutil.copyfileobj(src,target)
            os.chmod(out,0o700 if item.mode&0o100 else 0o600)
            if name in WEB_FILES:os.chmod(out,0o644)
    if not REQUIRED <= seen:raise ValueError('Missing required files: '+', '.join(sorted(REQUIRED-seen)))
    os.chmod(root/'webui/html',0o755)
if __name__=='__main__':
    try:
        unpack(sys.stdin.buffer,Path(sys.argv[1]))
        while sys.stdin.buffer.read(65536):pass
        print('Configuration archive extracted to stage only.')
    except Exception as e:print('Restore rejected:',str(e),file=sys.stderr);sys.exit(1)
