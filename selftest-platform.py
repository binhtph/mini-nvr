"""Container mount parsing fixtures. No host mounts are changed."""
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).parent/'deploy/docker'))
import platform_runtime as adapter

with tempfile.TemporaryDirectory() as tmp:
    directory=Path(tmp).resolve()
    table=directory/'mountinfo'
    for flags, fs, super_flags, expected in [
        ('rw','ext4','rw','42'), ('ro','ext4','rw',None),
        ('rw','ext4','ro',None), ('rw','overlay','rw',None),
        ('rw','tmpfs','rw',None)
    ]:
        table.write_text(f'42 1 8:1 / /media {flags} - {fs} /dev/example {super_flags}\n')
        assert adapter.mount_identity('/media',table)==expected
        assert adapter.mount_identity('/recordings',table) is None
    root=directory/'recordings'
    root.mkdir()
    cfg=dict(recordings=str(root),mount=str(directory),mountID='42',recordingInode=root.stat().st_ino)
    with patch.object(adapter,'mount_identity',return_value='42'):
        assert adapter.storage_safe(cfg)
        assert not adapter.storage_safe({**cfg,'mountID':'99'})
        assert not adapter.storage_safe({**cfg,'recordings':str(directory.parent)})
    with patch.object(adapter,'mount_identity',return_value=None):
        assert not adapter.storage_safe(cfg)
print('PASS mount identity, mount replacement, read-only, overlay, missing mount and path containment fixtures')
