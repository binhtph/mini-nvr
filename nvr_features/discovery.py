"""Read-only Home Assistant MQTT Discovery. Owns only this installation's topics."""
import json
import os
import re
import ssl
import threading
import time
import uuid
from pathlib import Path


def resource_usage(previous, proc=Path('/proc'), groups=Path('/sys/fs/cgroup')):
    """Sample host counters or the process's cgroup v2 limits."""
    cpu = memory = None
    current = None
    try:
        membership = (proc / 'self/cgroup').read_text().splitlines()
        member = next((line[3:] for line in membership if line.startswith('0::')), None)
        group = groups / member.lstrip('/') if member and '..' not in Path(member).parts else groups
        if not (group / 'cpu.stat').exists():
            group = groups  # cgroup namespace with the delegated group mounted as root
        if (group / 'cpu.stat').exists():
            ancestors = [group]
            while ancestors[-1] != groups:
                ancestors.append(ancestors[-1].parent)
            cores = float(len(os.sched_getaffinity(0)))
            for folder in ancestors:
                budget = folder / 'cpu.max'
                if budget.exists():
                    quota, period = budget.read_text().split()
                    if quota != 'max':
                        cores = min(cores, int(quota) / int(period))
            stats = dict(line.split() for line in (group / 'cpu.stat').read_text().splitlines())
            current = ('group', int(stats['usage_usec']), time.monotonic(), cores)
            if previous and previous[0] == 'group' and previous[3] == cores:
                cpu = (current[1] - previous[1]) / (current[2] - previous[2]) / (cores * 10000)
            memory = int((group / 'memory.current').read_text())
        elif member is None and any(':' in line and line.split(':')[1] for line in membership):
            pass  # v1 counters unavailable to this sampler
        else:
            totals = list(map(int, (proc / 'stat').read_text().splitlines()[0].split()[1:9]))
            current = ('host', sum(totals), totals[3] + totals[4])
            if previous and previous[0] == 'host':
                cpu = 100 * (1 - (current[2] - previous[2]) / (current[1] - previous[1]))
            values = {k: int(v.split()[0]) for k, v in
                      (line.split(':', 1) for line in (proc / 'meminfo').read_text().splitlines())}
            memory = (values['MemTotal'] - values['MemAvailable']) * 1024
    except (OSError, ValueError, ZeroDivisionError, KeyError, IndexError):
        pass
    return current, None if cpu is None else round(max(0, min(100, cpu)), 1), memory


def telemetry(nvr, media_api, previous):
    safe = nvr.storage_ok()
    sample, cpu, ram = resource_usage(previous)
    values = {'availability': True, 'storage_ok': safe, 'cpu': cpu, 'ram_bytes': ram,
              'disk_free': None, 'inodes_free': None}
    if safe:
        fs = os.statvfs(nvr.root)
        values.update(disk_free=fs.f_bavail * fs.f_frsize,
                      inodes_free=fs.f_favail if fs.f_files else None)
    try:
        states = {p['name']: p for p in media_api('/paths/list?itemsPerPage=100')['items']}
        config = {p['name']: p for p in media_api('/config/paths/list?itemsPerPage=100')['items']}
    except Exception:
        states = config = None
    events = nvr.events.status()['cameras']
    # Populated by the existing quota worker. Never trigger a filesystem scan here.
    latest, scanned = nvr.segment_evidence
    fresh = bool(scanned and time.monotonic() - scanned < 100)
    now = time.time()
    for cam in nvr.cams:
        if nvr.registry.get(cam, {}).get('archived'):
            continue
        event = events.get(cam, {})
        key = cam + '_'
        values[key + 'provider'] = event.get('health', {}).get('state')
        values[key + 'fallback'] = event.get('fallback')
        online = []
        for quality, path in [('sd', cam), ('hd', cam + 'hd')]:
            if path not in nvr.paths:
                continue
            st = (states or {}).get(path, {})
            live = None if states is None else bool(st.get('online', st.get('ready')))
            online.append(live)
            flag = (config or {}).get(path, {}).get('record')
            rec = None
            if safe and flag is not None and fresh:
                rec = bool(flag and 0 <= now - latest.get(path, 0) < 180)
            values[key + quality + '_online'] = live
            values[key + 'rec_' + quality] = rec
        values[key + 'availability'] = None if states is None else any(online)
    return sample, values


def descriptors(identity, values):
    base = 'mini_nvr/' + identity
    device = {'identifiers': [identity], 'name': 'Mini NVR ' + identity[:8]}
    units = {'cpu': '%', 'ram_bytes': 'B', 'disk_free': 'B', 'inodes_free': 'inodes'}
    result = {}
    for key in values:
        sensor = key in units or key.endswith('_provider')
        domain = 'sensor' if sensor else 'binary_sensor'
        payload = {'name': key.replace('_', ' '), 'unique_id': identity + '_' + key,
                   'state_topic': base + '/state', 'availability_topic': base + '/availability',
                   'value_template': "{{ value_json." + key + " if value_json." + key + " is not none else 'None' }}",
                   'device': device}
        if not sensor:
            payload.update(payload_on='ON', payload_off='OFF')
        if key in units:
            payload['unit_of_measurement'] = units[key]
        result[f'homeassistant/{domain}/{identity}/{key}/config'] = payload
    return result


class Discovery:
    def __init__(self, nvr, media_api, save):
        self.nvr, self.media_api, self.save = nvr, media_api, save
        self.file = nvr.state / 'mqtt-discovery.json'
        self.ledger = nvr.state / 'mqtt-discovery-topics.json'
        self.lock = threading.RLock()
        self.wake = threading.Event()
        self.message = 'disabled'

    def config(self):
        return json.loads(self.file.read_text()) if self.file.exists() else {}

    def public_settings(self):
        with self.lock:
            cfg = self.config()
            status = self.message
            if not cfg:
                status = 'unconfigured'
            elif cfg.get('enabled') and status == 'disabled':
                status = 'connecting'
            elif not cfg.get('enabled') and self.ledger.exists() and status != 'broker unavailable, MQTT transport or authentication failed':
                status = 'cleaning'
            return {k: cfg.get(k) for k in ('enabled', 'host', 'port', 'username', 'id')} | {
                'tls': cfg.get('tls', True), 'passwordSet': bool(cfg.get('password')), 'status': status}

    def viewer_status(self):
        try:
            settings = self.public_settings()
        except (AttributeError, OSError, ValueError):
            return {'enabled': None, 'status': 'error'}
        status = settings['status']
        return {'enabled': settings['enabled'] is True,
                'status': status if status in ('online', 'disabled', 'unconfigured', 'connecting', 'cleaning') else 'error'}

    @staticmethod
    def broker_settings(host, port, tls, username, password):
        if type(tls) is not bool:
            raise ValueError('Invalid MQTT TLS setting')
        if not isinstance(host, str) or not re.fullmatch(r'[A-Za-z0-9.:-]{1,253}', host):
            raise ValueError('Invalid broker host')
        if type(port) is not int or not 1 <= port <= 65535:
            raise ValueError('Invalid broker port')
        if (not isinstance(username, str) or len(username) > 256 or
                not isinstance(password, str) or len(password) > 2048):
            raise ValueError('Invalid MQTT credentials')
        if password in ('••••', '********'):
            raise ValueError('Enter a new password')
        return dict(host=host, port=port, tls=tls, username=username, password=password)

    def configure(self, data):
        with self.lock:
            cfg = self.config()
            if data.get('enabled') is False and cfg:
                cfg['enabled'] = False
            elif data.get('enabled') is True:
                host = data.get('host', cfg.get('host', ''))
                saved_tls = cfg.get('tls', True)
                tls = data.get('tls', saved_tls)
                port = data.get('port', cfg.get('port', 8883 if tls else 1883))
                if self.ledger.exists() and (host, port, tls) != (cfg.get('host'), cfg.get('port'), saved_tls):
                    raise ValueError('Disable discovery and wait for retained cleanup before changing broker or TLS')
                password = data.get('password', '')
                clear = data.get('clearPassword', False)
                if not isinstance(password, str) or type(clear) is not bool or (clear and password):
                    raise ValueError('Invalid password action')
                username = data.get('username', cfg.get('username', ''))
                cfg.update(self.broker_settings(host, port, tls, username,
                                                '' if clear else password or cfg.get('password', '')))
                cfg['enabled'] = True
                cfg.setdefault('id', uuid.uuid4().hex)
            elif data.get('enabled') is False:
                return
            else:
                raise ValueError('Invalid discovery settings')
            self.save(self.file, cfg)
            self.message = 'connecting' if cfg.get('enabled') else 'disabled'
            self.wake.set()

    def serve(self):
        while True:
            self.wake.clear()
            try:
                with self.lock:
                    cfg = self.config()
                if cfg.get('enabled') or self.ledger.exists():
                    self.session(cfg)
                else:
                    self.message = 'disabled'
            except Exception:
                self.message = 'broker unavailable, MQTT transport or authentication failed'
            self.wake.wait(5)

    def session(self, cfg):
        import paho.mqtt.client as mqtt
        identity = cfg['id']
        base = 'mini_nvr/' + identity
        client = mqtt.Client(client_id='nvr-' + identity)
        if cfg.get('tls', True):
            client.tls_set_context(ssl.create_default_context())
        if cfg.get('username'):
            client.username_pw_set(cfg['username'], cfg['password'])
        client.will_set(base + '/availability', 'offline', qos=1, retain=True)
        ready, birth = threading.Event(), threading.Event()
        def connected(cl, userdata, flags, code):
            if code == 0:
                cl.subscribe('homeassistant/status', qos=1)
                ready.set()
                birth.set()
        def received(cl, userdata, msg):
            if msg.topic == 'homeassistant/status' and msg.payload == b'online':
                birth.set()
        client.on_connect, client.on_message = connected, received
        def publish(topic, payload):
            info = client.publish(topic, payload, qos=1, retain=True)
            info.wait_for_publish(timeout=5)
            if not info.is_published():
                raise OSError('MQTT acknowledgement timeout')
        client.connect(cfg['host'], cfg['port'], keepalive=30)
        client.loop_start()
        try:
            if not ready.wait(8):
                raise OSError('MQTT connection refused')
            old = set(json.loads(self.ledger.read_text())) if self.ledger.exists() else set()
            if not cfg.get('enabled'):
                for topic in sorted(old | {base + '/state', base + '/availability'}):
                    publish(topic, b'')
                self.ledger.unlink(missing_ok=True)
                self.message = 'disabled'
                return
            previous, last = None, 0
            while client.is_connected() and not self.wake.is_set():
                force = birth.is_set()
                if force or time.monotonic() - last >= 15:
                    birth.clear()
                    previous, values = telemetry(self.nvr, self.media_api, previous)
                    topics = descriptors(identity, values)
                    active = set(topics)
                    # Persist intent before the first retained write so interruption is recoverable.
                    if active != old:
                        with self.lock:
                            if self.wake.is_set():
                                break
                            self.save(self.ledger, sorted(old | active))
                    for topic in old - active:
                        publish(topic, b'')
                    for topic in active if force else active - old:
                        publish(topic, json.dumps(topics[topic]))
                    if active != old:
                        self.save(self.ledger, sorted(active))
                    old = active
                    payload = {k: ('ON' if v else 'OFF') if type(v) is bool else v for k, v in values.items()}
                    publish(base + '/state', json.dumps(payload))
                    publish(base + '/availability', 'online')
                    self.message = 'online'
                    last = time.monotonic()
                self.wake.wait(0.5)
            if not client.is_connected() and not self.wake.is_set():
                self.message = 'broker unavailable, MQTT transport or authentication failed'
            if client.is_connected() and old:
                publish(base + '/availability', 'offline')
        finally:
            client.disconnect()
            client.loop_stop()
