#!/usr/bin/env python3
import getpass,json,os,re,sys
from urllib.parse import quote
from pathlib import Path
host=input('DVR hostname/IP: ').strip()
port=int(input('RTSP port [554]: ').strip() or '554')
if not re.fullmatch(r'[a-zA-Z0-9.-]+',host) or not 1<=port<=65535: raise SystemExit('Invalid host/port')
user=quote(input('RTSP username: ').strip(),safe=''); pw=quote(getpass.getpass('RTSP password: '),safe='')
if not user or not pw: raise SystemExit('Credentials required')
base=f'rtsp://{user}:{pw}@{host}:{port}/Streaming/Channels/'
registry={f'cam{i:02d}':{'label':f'CAM{i:02d}','channel':str(c),'sd':base+str(c*100+2),'hd':base+str(c*100+1),'mode':'SD'} for i,c in enumerate([1,2,3,4,5,6,7,9],1)}
if len(sys.argv)!=2: raise SystemExit('Usage: preset.py /absolute/path/cameras.json')
p=Path(sys.argv[1]); fd=os.open(p,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
with os.fdopen(fd,'w') as f: json.dump(registry,f,indent=2)
print('8 cameras configured. Credentials saved in root-only registry.')
