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
        ('rw','tmpfs','rw',None), ('rw','autofs','rw',None)
    ]:
        table.write_text('41 1 0:2 / /media rw - autofs systemd-1 rw\n'
                         f'42 41 8:1 / /media {flags} - {fs} /dev/example {super_flags}\n')
        assert adapter.writable_mount_id('/media','42',table)==expected
        assert adapter.writable_mount_id('/media','41',table) is None
        assert adapter.writable_mount_id('/recordings','42',table) is None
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
