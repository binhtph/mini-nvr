"""Event gallery backed by the existing event history and segment inventory."""
import contextlib
import hashlib
import json
import os
import re
import stat
import time
from pathlib import Path

IMAGE = re.compile(r'[a-f0-9]{32}\.jpg')
MIB = 1024 ** 2
MAX_DELAY_SECONDS = 120
CAPTURE_WINDOW_SECONDS = 12
DEFAULTS = {'enabled':False,'days':7,'mib':64,'delaySeconds':0}


def image_id(cam, event):
    identity = f"{cam}/{event['provider']}/{event['start']:.6f}"
    return hashlib.sha256(identity.encode()).hexdigest()[:32]+'.jpg'


@contextlib.contextmanager
def media_folder(nvr, name, create=False):
    nvr.guard()
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    root = os.open(nvr.root,flags)
    try:
        # Pin both the verified mount and its child across concurrent unmounts.
        if not os.path.samestat(os.fstat(root),os.stat(nvr.root)) or not nvr.storage_ok():
            raise OSError('Recording mount changed')
        if os.fstatvfs(root).f_flag & os.ST_RDONLY:
            raise OSError('Recording mount is read-only')
        if create:
            try:
                os.mkdir(name,0o700,dir_fd=root)
            except FileExistsError:
                pass
        folder = os.open(name,flags,dir_fd=root)
        try:
            if os.fstat(folder).st_dev != os.fstat(root).st_dev:
                raise OSError('Unexpected nested mount')
            yield folder
        finally:
            os.close(folder)
    finally:
        os.close(root)


class Gallery:
    def __init__(self, nvr, snapshot, save):
        self.nvr, self.snapshot, self.save = nvr,snapshot,save
        self.config = nvr.state/'event-stills.json'
        self.seen = {}
        self.last_prune = 0

    def settings(self):
        if self.config.exists():
            return {**DEFAULTS, **json.loads(self.config.read_text())}
        return DEFAULTS.copy()

    @staticmethod
    def validated_settings(data):
        if not isinstance(data,dict):
            raise ValueError('Invalid snapshot settings')
        days, mib = data.get('days'),data.get('mib')
        if (type(data.get('enabled')) is not bool or type(days) is not int or not 1<=days<=30
                or type(mib) is not int or not 1<=mib<=512):
            raise ValueError('Invalid snapshot quota or retention')
        delay=data.get('delaySeconds',0)
        if type(delay) is not int or not 0<=delay<=MAX_DELAY_SECONDS:
            raise ValueError('Invalid event snapshot delay')
        return {'enabled':data['enabled'],'days':days,'mib':mib,'delaySeconds':delay}

    def configure(self,data):
        cfg = self.validated_settings(data)
        with self.nvr.lock:
            self.save(self.config,cfg)
        return cfg

    def trim(self,folder,cfg,reserve=0):
        now = time.time()
        items = []
        for name in os.listdir(folder):
            if IMAGE.fullmatch(name):
                info = os.stat(name,dir_fd=folder,follow_symlinks=False)
                if stat.S_ISREG(info.st_mode):
                    items.append((info.st_mtime,info.st_size,name))
        total = sum(size for _,size,_ in items)
        for mtime,size,name in sorted(items):
            if mtime>=now-cfg['days']*86400 and total+reserve<=cfg['mib']*MIB:
                break
            os.unlink(name,dir_fd=folder)
            total -= size

    def capture(self,camera,name,cfg):
        data = self.snapshot(self.nvr,camera)
        with media_folder(self.nvr,'.nvr-event-stills',True) as folder:
            disk = os.fstatvfs(folder)
            if disk.f_bavail*disk.f_frsize < 2*1024**3:
                return
            self.trim(folder,cfg,len(data))
            temp = '.'+name+'.part'
            try:
                fd=os.open(temp,os.O_CREAT|os.O_TRUNC|os.O_NOFOLLOW|os.O_WRONLY,0o600,dir_fd=folder)
                with os.fdopen(fd,'wb') as out:
                    out.write(data)
                os.replace(temp,name,src_dir_fd=folder,dst_dir_fd=folder)
            finally:
                try:
                    os.unlink(temp,dir_fd=folder)
                except FileNotFoundError:
                    pass

    def tick(self):
        cfg=self.settings()
        if not cfg['enabled'] or not self.nvr.storage_ok():
            return
        now=time.time()
        if now-self.last_prune>=300:
            with media_folder(self.nvr,'.nvr-event-stills',True) as folder:
                self.trim(folder,cfg)
            self.last_prune=now
        delay=cfg['delaySeconds']
        window_start=now-delay-CAPTURE_WINDOW_SECONDS
        # Retain seen IDs across delay changes within the longest capture window.
        self.seen={name:start for name,start in self.seen.items()
                   if now-start<=MAX_DELAY_SECONDS+CAPTURE_WINDOW_SECONDS}
        ready=[]
        for cam in self.nvr.cams:
            if self.nvr.registry.get(cam,{}).get('archived'):
                continue
            for event in self.nvr.events.intervals(cam,window_start,now):
                start=event['start']
                if window_start<=start<=now-delay:
                    name=image_id(cam,event)
                    if name not in self.seen:
                        ready.append((start,name,cam))
        if ready:
            start,name,cam=min(ready)
            self.seen[name]=start
            self.capture(cam,name,cfg)  # one FFmpeg process across the whole gallery

    def serve(self):
        while True:
            try:
                self.tick()
            except Exception:
                pass  # Snapshot capture is best-effort and independent of the recorder.
            time.sleep(2)

    def image(self,name):
        if not IMAGE.fullmatch(name):
            raise FileNotFoundError()
        with media_folder(self.nvr,'.nvr-event-stills') as folder:
            fd=os.open(name,os.O_RDONLY|os.O_NOFOLLOW,dir_fd=folder)
            with os.fdopen(fd,'rb') as src:
                info=os.fstat(fd)
                if not stat.S_ISREG(info.st_mode) or not 0<info.st_size<=524288:
                    raise FileNotFoundError()
                return src.read(524288)

    def with_thumbnails(self,cam,events):
        if not events or not self.settings()['enabled']:
            return events
        try:
            with media_folder(self.nvr,'.nvr-event-stills') as folder:
                names=set(os.listdir(folder))
        except (OSError, ValueError):
            return events
        rows=[]
        for event in events:
            name=image_id(cam,event)
            rows.append({**event,'image':name} if name in names else event)
        return rows

    def rows(self,cam,start,end,provider):
        if cam not in self.nvr.cams or not 0<end-start<=86400:
            raise ValueError('Select a camera and a time range up to 24 hours')
        events = [e for e in self.nvr.events.intervals(cam,start,end)
                  if not provider or e['provider']==provider]
        inventory = self.nvr.scan() if self.nvr.storage_ok() else []
        paths = {path:[r for r in inventory if r['path']==path and r['playable']]
                 for path in (cam+'hd',cam)}
        rows=[]
        for e in reversed(events[-100:]):
            row={**e,'camera':cam,'clip':None,'quality':None,'image':None}
            image=image_id(cam,e)
            if (self.nvr.root/'.nvr-event-stills'/image).is_file() and self.nvr.storage_ok():
                row['image']=image
            for path,clips in paths.items():
                clip=next((r for r in clips if r['start']<=e['end'] and r['start']+r['duration']>e['start']),None)
                if clip:
                    row.update(clip=clip['id'],quality='HD' if path.endswith('hd') else 'SD fallback')
                    break
            rows.append(row)
        return rows
