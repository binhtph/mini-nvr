#!/usr/bin/env python3
"""Backup and restore shell flow, isolated temp project, mocked age/systemctl only.
No real encryption or system service changes. Requires root, like installed helpers.
"""
import os,tempfile,subprocess,shutil,json,tarfile
from pathlib import Path
if os.geteuid()!=0:raise SystemExit('Run this isolated mock test as root')
src=Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as tmp:
    t=Path(tmp);base=t/'runtime';base.mkdir();(base/'backups').mkdir();rec=t/'recordings';rec.mkdir();(rec/'never-backup.mp4').write_bytes(b'video')
    names=['.env','.fresh-nvr','.storage-mount','docker-compose.yml','docker-compose.override.yml','mediamtx.yml','cleanup.py','status.sh','config/storage.json','config/cameras.json','config/event-source-test.json','backend/server.py','system/mini-nvr.service','webui/docker-compose.yml','webui/nginx.conf','webui/.htpasswd','webui/html/index.html','webui/html/nvr.css','webui/html/nvr.js','README.md','VERSION','resume-install.sh','uninstall.sh']
    for name in names:
        p=base/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text('fixture')
    (base/'config/storage.json').write_text(json.dumps({'recordings':str(rec)}));shutil.copy(src/'backup-project.sh',base/'backup-project.sh')
    b=t/'bin';b.mkdir(); (b/'age').write_text('#!/bin/sh\nif [ "$1" = -d ]; then cat "$2"; else cat; fi\n');(b/'systemctl').write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$MOCKLOG"\nexit 0\n')
    for p in b.iterdir():p.chmod(0o755)
    env={**os.environ,'PATH':str(b)+':'+os.environ['PATH'],'MOCKLOG':str(t/'calls')};out=t/'test.tar.gz.age'
    subprocess.run(['bash',str(base/'backup-project.sh'),str(out)],env=env,check=True)
    with tarfile.open(out) as tar:
        members=tar.getnames();assert 'config/event-source-test.json' in members and not any(x.endswith('.mp4') for x in members)
    calls=(t/'calls').read_text();assert 'stop mini-nvr.service' in calls and 'start mini-nvr.service' in calls
    assert not list((base/'backups').glob('snapshot-*'))
    stage=t/'stage';subprocess.run(['bash',str(src/'restore-project.sh'),str(out),str(stage)],env=env,check=True);assert (stage/'config/event-source-test.json').read_text()=='fixture'
    assert (stage/'docker-compose.override.yml').read_text() == 'fixture'
    assert (rec/'never-backup.mp4').exists()
    print('PASS mock shell lifecycle: snapshot stops/resumes backend, excludes video, staging only, removes temp snapshot')
