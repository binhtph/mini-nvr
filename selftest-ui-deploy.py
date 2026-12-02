#!/usr/bin/env python3
"""UI deploy simulation: mock Docker, inode, health; real temp copies and rollback. Root only."""
from pathlib import Path
import os, tempfile, subprocess, hashlib, shutil, re
if os.geteuid()!=0: raise SystemExit('Requires root; no production files used.')
src=Path(__file__).resolve().parent
# Avoid touching the production lock in the simulation; only this test copy is patched.
with tempfile.TemporaryDirectory(prefix='nvr-ui-test-') as d:
    root=Path(d); base=root/'runtime'; web=base/'webui/html'; web.mkdir(parents=True); (base/'backend').mkdir(); (base/'.fresh-nvr').touch(); (base/'VERSION').write_text('2.7.3.1\n'); (base/'status.sh').write_text('custom diagnostics\n'); shutil.copyfile(src/'server.py',base/'backend/server.py')
    for f in ['index.html','nvr.css','nvr.js']:(web/f).write_text('original '+f)
    bin=root/'bin';bin.mkdir()
    scripts={'docker':f'#!/bin/bash\nif [[ "$*" == *State.Pid* ]]; then echo 12345; else echo "{web} => /usr/share/nginx/html"; fi\n', 'stat':'#!/bin/bash\necho 1:2\n', 'curl':'#!/bin/bash\nif [[ "$*" == *8091* ]]; then echo \'{"ok": true, "storageOK": true}\'; else echo 401; fi\n', 'sha256sum':f'''#!/bin/bash\nargs=(); for arg in "$@"; do case "$arg" in /proc/12345/root/usr/share/nginx/html/*) args+=("{web}/${{arg##*/}}") ;; *) args+=("$arg") ;; esac; done; exec /usr/bin/sha256sum "${{args[@]}}"\n'''}
    for n,s in scripts.items():p=bin/n;p.write_text(s);p.chmod(0o755)
    checkout=root/'source';checkout.mkdir()
    for f in ['project-path.sh','UI-SHA256SUMS']:shutil.copyfile(src/f,checkout/f)
    shutil.copytree(src/'web',checkout/'web'); (checkout/'upgrade-ui.sh').write_text((src/'upgrade-ui.sh').read_text().replace('/run/mini-nvr-maintenance.lock',str(root/'lock')))
    env=dict(os.environ,PATH=str(bin)+':'+os.environ['PATH'])
    cmd=['bash',str(checkout/'upgrade-ui.sh'),'--project-dir',str(base)]
    run=lambda *args:subprocess.run(cmd+list(args),env=env,text=True,capture_output=True)
    res=run();assert res.returncode==0,res.stdout+res.stderr;backup=re.search(r'^Backup: (.+)$',res.stdout,re.M).group(1);assert (base/'VERSION').read_text().strip()=='2.8';assert all((web/f).read_bytes()==(src/'web'/f).read_bytes() for f in ['index.html','nvr.css','nvr.js']);assert (base/'status.sh').read_text()=='custom diagnostics\n'
    res=run('--rollback',backup);assert res.returncode==0,res.stdout+res.stderr;assert (base/'VERSION').read_text().strip()=='2.7.3.1';assert all((web/f).read_text()=='original '+f for f in ['index.html','nvr.css','nvr.js']);assert (base/'status.sh').read_text()=='custom diagnostics\n'
    (base/'backend/server.py').write_text('modified');res=run();assert res.returncode!=0 and 'Backend differs' in res.stderr+res.stdout
    print('PASS mock deploy, explicit rollback, custom diagnostics retained, backend mismatch rejected')
