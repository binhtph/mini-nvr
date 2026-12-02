import json
import time
from pathlib import Path
from server import execute_service_job, service_job

config=Path('/data/config/mini-nvr.json')
cfg=json.loads(config.read_text())
cfg['_configFile']=str(config)
job=service_job(cfg)
if job.get('state')=='queued':
    time.sleep(2)
    raise SystemExit(execute_service_job(cfg,job['id']))
