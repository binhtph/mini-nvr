#!/usr/bin/env python3
import importlib.util,io,tarfile,tempfile
from pathlib import Path
spec=importlib.util.spec_from_file_location('unpack','unpack-project-backup.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
def archive(extra=None):
    f=io.BytesIO()
    with tarfile.open(fileobj=f,mode='w:gz') as t:
        for name in mod.REQUIRED:
            i=tarfile.TarInfo(name);i.size=1;t.addfile(i,io.BytesIO(b'x'))
        if extra:t.addfile(extra,io.BytesIO(b'x') if extra.size else None)
    f.seek(0);return f
with tempfile.TemporaryDirectory() as t:
    root=Path(t)/'stage';root.mkdir();mod.unpack(archive(),root);assert (root/'.env').stat().st_mode&0o777==0o600
    assert (root/'webui/.htpasswd').stat().st_mode&0o777==0o644
    for name,typ in [('../escape',tarfile.REGTYPE),('/etc/passwd',tarfile.REGTYPE),('config/link',tarfile.SYMTYPE),('recordings/video.mp4',tarfile.REGTYPE)]:
        p=Path(tempfile.mkdtemp(dir=t));i=tarfile.TarInfo(name);i.type=typ;i.size=0
        try:mod.unpack(archive(i),p);raise AssertionError(name)
        except ValueError:pass
    assert not (Path(t)/'escape').exists()
print('PASS staged archive extraction, permissions, reject traversal/absolute/symlink/video members')
