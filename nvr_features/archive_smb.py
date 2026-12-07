"""SMB 3 archive operations over individually scoped, encrypted sessions."""

import contextlib
import errno
import secrets
import stat

from .archive import capacity, copy_digest, object_name


class SMB:
    def __init__(self, cfg):
        import smbclient

        self.smb = smbclient
        self.share = '\\\\' + cfg['host'] + '\\' + cfg['share']
        parts = cfg.get('directory','').split('/') if cfg.get('directory') else []
        self.root = '\\'.join([self.share,*parts])
        self.parents = ['\\'.join([self.share,*parts[:count]]) for count in range(len(parts)+1)]
        self.namespace = cfg['_namespace']
        self.options = {'username': (cfg['domain']+'\\' if cfg.get('domain') else '')+cfg['username'],
                        'password': cfg['password'], 'port': cfg.get('port',445),
                        'encrypt': True, 'connection_timeout': 8}

    @contextlib.contextmanager
    def session(self):
        cache = {}
        opts = dict(self.options, connection_cache=cache)
        try:
            for path in self.parents:
                info = self.smb.stat(path, follow_symlinks=False, **opts)
                if info.st_reparse_tag or not stat.S_ISDIR(info.st_mode):
                    raise OSError('Invalid SMB directory')
            yield opts
        finally:
            for connection in cache.values():
                with contextlib.suppress(Exception):
                    connection.disconnect(close=False)

    def key(self,digest,recording):
        return self.root+'\\mini-nvr-'+object_name(digest,self.namespace,recording)

    def read(self,key,opts):
        info = self.smb.stat(key,follow_symlinks=False,**opts)
        if info.st_reparse_tag or not stat.S_ISREG(info.st_mode):
            raise OSError('Invalid SMB object')
        return self.smb.open_file(key,'rb',share_access='r',**opts)

    def put(self,src,digest,recording):
        key = self.key(digest,recording)
        with self.session() as opts:
            try:
                existing = self.read(key,opts)
            except OSError as exc:
                if exc.errno != errno.ENOENT:
                    raise
            else:
                with existing:
                    if copy_digest(existing)!=digest:
                        raise OSError('Existing SMB object has a different checksum')
                return {'key':key}
            temp = key+'.'+secrets.token_hex(8)+'.partial'
            try:
                with self.smb.open_file(temp,'xb',**opts) as out:
                    if copy_digest(src,out)!=digest:
                        raise OSError('Clip changed during copy')
                with self.read(temp,opts) as saved:
                    if copy_digest(saved)!=digest:
                        raise OSError('SMB read-back checksum mismatch')
                self.smb.rename(temp,key,**opts)
            except Exception:
                with contextlib.suppress(OSError):
                    self.smb.unlink(temp,**opts)
                raise
        return {'key':key}

    @contextlib.contextmanager
    def media(self,recording,digest,locator,start,length,size):
        key = self.key(digest,recording)
        if locator.get('key')!=key:
            raise ValueError('Archive identity changed')
        with self.session() as opts, self.read(key,opts) as src:
            if src.seek(0,2)!=size:
                raise OSError('Archive size changed')
            src.seek(start)
            yield src

    def capacity(self):
        with self.session() as opts:
            fs=self.smb.stat_volume(self.root,**opts)
            return capacity(fs.total_size,fs.total_size-fs.actual_available_size,
                            fs.caller_available_size,'smb:'+self.share.casefold())

    def test(self):
        with self.session() as opts:
            name=self.root+'\\.nvr-test-'+secrets.token_hex(12)
            with self.smb.open_file(name,'xb',**opts) as out:
                out.write(b'NVR')
            self.smb.unlink(name,**opts)

    def delete(self,recording,digest,locator,mode):
        key=self.key(digest,recording)
        if locator.get('key')!=key or mode!='permanent':
            raise ValueError('Unsupported archive deletion')
        with self.session() as opts:
            try:
                src=self.read(key,opts)
            except OSError as exc:
                if exc.errno!=errno.ENOENT:
                    raise
                return
            with src:
                if copy_digest(src)!=digest:
                    raise OSError('Archive object changed')
            self.smb.unlink(key,**opts)
