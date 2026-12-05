"""Admin-invoked WS-Discovery and ONVIF Media profile preview."""
import errno
import fcntl
import ipaddress
import json
import os
import re
import secrets
import socket
import struct
import subprocess
import threading
import time
import uuid
import xml.etree.ElementTree as ET
from urllib.parse import quote, urlsplit, urlunsplit
from xml.sax.saxutils import escape

LAN = tuple(map(ipaddress.ip_network, ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')))
MEDIA = 'http://www.onvif.org/ver10/media/wsdl'


def lan(address):
    value = ipaddress.IPv4Address(address)
    if not any(value in network for network in LAN):
        raise ValueError('Select a private LAN IPv4 address')
    return value


def interfaces():
    try:
        names = [name for _, name in socket.if_nameindex()]
    except OSError as exc:
        if exc.errno != errno.EAFNOSUPPORT:
            raise
        # Standalone's systemd unit blocks the AF_NETLINK socket used by if_nameindex().
        names = os.listdir('/sys/class/net')
    result = {}
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        for name in names:
            request = struct.pack('256s', name.encode()[:15])
            try:
                ip, mask = [socket.inet_ntoa(fcntl.ioctl(sock, op, request)[20:24]) for op in (0x8915,0x891b)]
                lan(ip)
                result[name] = ipaddress.IPv4Interface(ip+'/'+mask)
            except (OSError, ValueError):
                continue
    return result


def endpoint(uri):
    u = urlsplit(uri)
    if u.scheme not in ('http','https') or u.username is not None or u.query or u.fragment or not u.hostname:
        raise ValueError('Invalid ONVIF device URL')
    lan(u.hostname)
    if u.port == 0 or re.search(r'[\s\x00-\x1f]', uri):
        raise ValueError('Invalid ONVIF device URL')
    return u


def discover(interface):
    selected = interfaces().get(interface)
    if selected is None:
        raise ValueError('Select a listed LAN interface')
    token = 'urn:uuid:'+str(uuid.uuid4())
    probe = f"""<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope"
      xmlns:a="http://schemas.xmlsoap.org/ws/2004/08/addressing"
      xmlns:d="http://schemas.xmlsoap.org/ws/2005/04/discovery"
      xmlns:n="http://www.onvif.org/ver10/network/wsdl"><s:Header>
      <a:MessageID>{token}</a:MessageID><a:To>urn:schemas-xmlsoap-org:ws:2005:04:discovery</a:To>
      <a:Action>http://schemas.xmlsoap.org/ws/2005/04/discovery/Probe</a:Action></s:Header>
      <s:Body><d:Probe><d:Types>n:NetworkVideoTransmitter</d:Types></d:Probe></s:Body></s:Envelope>"""
    found = set()
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((str(selected.ip),0))
        sock.setsockopt(socket.IPPROTO_IP,socket.IP_MULTICAST_IF,selected.ip.packed)
        sock.setsockopt(socket.IPPROTO_IP,socket.IP_MULTICAST_TTL,1)
        sock.sendto(probe.encode(),('239.255.255.250',3702))
        end = time.monotonic()+2
        for _ in range(64):
            remaining = end-time.monotonic()
            if remaining <= 0:
                break
            sock.settimeout(remaining)
            try:
                raw,(ip,_) = sock.recvfrom(16384)
            except socket.timeout:
                break
            if ipaddress.ip_address(ip) not in selected.network or b'<!' in raw:
                continue
            try:
                tree = ET.fromstring(raw)
                if tree.findtext('.//{*}RelatesTo') != token:
                    continue
                for node in tree.findall('.//{*}XAddrs'):
                    for addr in (node.text or '').split()[:4]:
                        if endpoint(addr).hostname == ip:
                            found.add(addr)
            except (ValueError,ET.ParseError):
                continue
    return sorted(found)[:32]


def profiles(data, soap):
    url = str(data.get('url',''))
    origin = endpoint(url)
    cfg = {'username':str(data.get('username','')), 'password':str(data.get('password','')), 'tls':'verify'}
    if not cfg['username'] or not cfg['password'] or any(len(x)>512 or '\n' in x or '\r' in x for x in cfg.values()):
        raise ValueError('Enter camera credentials')
    caps = soap(cfg,url,'http://www.onvif.org/ver10/device/wsdl/GetCapabilities',
                '<tds:GetCapabilities><tds:Category>Media</tds:Category></tds:GetCapabilities>')
    media = caps.findtext('.//{*}Capabilities/{*}Media/{*}XAddr') or ''
    m = endpoint(media)
    if (m.scheme,m.netloc) != (origin.scheme,origin.netloc):
        raise ValueError('Media service origin differs from device origin')
    def call(action, body):
        return soap(cfg,media,MEDIA+'/'+action,f'<m:{action} xmlns:m="{MEDIA}" xmlns:t="http://www.onvif.org/ver10/schema">{body}</m:{action}>')
    entries = []
    for profile in call('GetProfiles','').findall('.//{*}Profiles')[:32]:
        token = profile.get('token')
        resolution = profile.find('{*}VideoEncoderConfiguration/{*}Resolution')
        if resolution is not None and token and len(token)<=256:
            width, height = [int(resolution.findtext('{*}'+x) or 0) for x in ('Width','Height')]
            if 0 < width <= 32768 and 0 < height <= 32768:
                entries.append((width*height,token,width,height))
    if not entries:
        raise ValueError('No usable video profiles')
    chosen = [min(entries)]
    if max(entries)[1] != chosen[0][1]:
        chosen.append(max(entries))
    mapping = {}
    for quality, (_,token,width,height) in zip(('sd','hd'),chosen):
        body = ('<m:StreamSetup><t:Stream>RTP-Unicast</t:Stream><t:Transport><t:Protocol>RTSP</t:Protocol>'
                '</t:Transport></m:StreamSetup><m:ProfileToken>'+escape(token)+'</m:ProfileToken>')
        stream = urlsplit(call('GetStreamUri',body).findtext('.//{*}Uri') or '')
        if stream.scheme not in ('rtsp','rtsps') or stream.hostname != origin.hostname or stream.fragment:
            raise ValueError('RTSP profile does not match selected device')
        authority = quote(cfg['username'],safe='')+':'+quote(cfg['password'],safe='')+'@'+stream.hostname
        if stream.port:
            authority += ':'+str(stream.port)
        uri = urlunsplit((stream.scheme,authority,stream.path,stream.query,''))
        if re.search(r"[\s'\\\x00-\x1f]",uri):
            raise ValueError('Invalid profile URI')
        mapping[quality] = {'url':uri,'width':width,'height':height}
    return mapping


def probe_stream(uri):
    # Give the private URI to ffprobe through stdin, never through argv or logs.
    proc = subprocess.run(['ffprobe','-v','error','-protocol_whitelist','pipe,rtsp,rtp,tcp,udp,tls',
        '-f','concat','-safe','0','-i','pipe:0','-select_streams','v:0','-read_intervals','%+#4',
        '-show_packets','-show_entries','packet=size','-of','json'],
        input=("ffconcat version 1.0\nfile '"+uri+"'\noption rtsp_transport tcp\n").encode(),
        stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=12)
    if proc.returncode or not json.loads(proc.stdout).get('packets'):
        raise ValueError('No live video packets from profile')


def stream_key(url):
    u = urlsplit(url)
    return (u.hostname, u.port or 554, u.path, u.query)


class Wizard:
    def __init__(self):
        self.lock = threading.Lock()
        self.previews = {}

    def run(self, action, data, nvr, soap):
        if action=='interfaces':
            return {'interfaces':{k:str(v) for k,v in interfaces().items()}}
        if not self.lock.acquire(False):
            raise ValueError('Camera wizard busy')
        try:
            self.previews = {k:v for k,v in self.previews.items() if v[0]>time.monotonic()}
            if action=='discover':
                return {'devices':discover(data.get('interface'))}
            if action=='preview':
                if len(self.previews)>=8:
                    raise ValueError('Too many pending previews')
                mapping = profiles(data,soap)
                for stream in mapping.values():
                    probe_stream(stream['url'])
                token = secrets.token_urlsafe(24)
                self.previews[token]=(time.monotonic()+180,mapping)
                return {'token':token,'profiles':{k:{x:v[x] for x in ('width','height')} for k,v in mapping.items()}}
            if action=='save' and data.get('confirm')=='ADD':
                entry = self.previews.pop(str(data.get('token')),None)
                if not entry:
                    raise ValueError('Preview expired')
                urls = {k:v['url'] for k,v in entry[1].items()}
                with nvr.mode_lock:
                    if any(stream_key(v)==stream_key(u) for cam in nvr.registry.values()
                           for u in (cam.get('sd'),cam.get('hd')) if u for v in urls.values()):
                        raise ValueError('Camera profile already registered')
                    return nvr.add_camera({**urls,'label':data.get('label'),'mode':'OFF','confirm':'ADD'})
            raise ValueError('Invalid wizard action')
        finally:
            self.lock.release()
