"""Exercise Diagnostics 1.2 with temporary files and captured command output."""
import contextlib
import io
import tempfile
from pathlib import Path
from unittest.mock import patch

source = Path('status.sh').read_text(encoding='utf-8')
code = source.split("<<'PY'\n", 1)[1].rsplit('\nPY', 1)[0]
cli = {'__name__': 'diagnostics_fixture'}
exec(compile(code, 'status.sh', 'exec'), cli)

with tempfile.TemporaryDirectory() as name:
    root = Path(name).resolve()
    (root / '.fresh-nvr').touch()
    assert cli['runtime_dir'](None, root) == (root, 'installed script')
    assert cli['runtime_dir'](str(root), root.parent) == (root, '--project-dir')
    assert cli['runtime_dir'](str(root / 'missing'), root)[0] is None
    with patch.dict(cli, cmd=lambda args: (0, '123')), patch.object(
        Path, 'read_bytes', return_value=b'python3\0server.py\0--config\0' +
        str(root / 'config' / 'mini-nvr.json').encode() + b'\0'
    ):
        assert cli['runtime_dir'](None, root.parent)[0] == root

sample = '\n'.join([
    '12:00:00 ERR [muxer cam10] sample timestamp is impossible to handle',
    '12:00:01 WAR [path cam10hd] sample received too late, discarding',
    '12:00:02 ERR [path cam09hd] DTS is greater than PTS',
])
def command(args, timeout):
    return (0, sample if args[-1] == 'mediamtx' else '')

output = io.StringIO()
with patch.dict(cli, cmd=command), contextlib.redirect_stdout(output):
    report = cli['Report'](None)
    cli['logs'](report, 10)
    streams = [
        dict(path='cam01', state='IDLE', onDemand=True, record=False),
        dict(path='cam01hd', state='OFFLINE', onDemand=False, record=False),
    ]
    cli['cameras'](report, dict(api=True, cameras=[dict(name='cam01', streams=streams)]))
lines = output.getvalue().splitlines()
assert any(line.split()==['cam10','0','1','0','1','0','0'] for line in lines)
assert any(line.split()==['cam10hd','0','0','1','0','1','0'] for line in lines)
assert any(line.split()==['cam09hd','0','1','0','0','0','1'] for line in lines)
assert any('[PASS ] cam01 | state=ONDEMAND' in line for line in lines)
assert any('[FAIL ] cam01hd | state=OFFLINE' in line for line in lines)
print('PASS runtime discovery, per-path timestamp counts, OnDemand and Offline')
