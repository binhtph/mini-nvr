"""Disposable SOAP and WS-Discovery fixture sharing the synthetic RTSP server's IP."""
import base64
import hashlib
import hmac
import os
import socket
import struct
import threading
import uuid
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from xml.sax.saxutils import escape

IP=os.environ["FIXTURE_CAMERA_IP"]
URL=f"http://{IP}:8800"
PASSWORD=Path("/run/fixture-pass").read_text().strip()
ADDR="http://schemas.xmlsoap.org/ws/2004/08/addressing"
DISC="http://schemas.xmlsoap.org/ws/2005/04/discovery"


def multicast():
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM,socket.IPPROTO_UDP) as sock:
        sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        sock.bind(("",3702))
        sock.setsockopt(socket.IPPROTO_IP,socket.IP_ADD_MEMBERSHIP,
                        socket.inet_aton("239.255.255.250")+socket.inet_aton(IP))
        while True:
            raw,peer=sock.recvfrom(8192)
            try:
                if b"<!" in raw: continue
                root=ET.fromstring(raw)
                if root.find(".//{*}Probe") is None: continue
                ref=uuid.UUID(root.findtext(".//{*}MessageID").removeprefix("urn:uuid:"))
                response=(f'<s:Envelope xmlns:s="http://www.w3.org/2003/05/soap-envelope" xmlns:a="{ADDR}" xmlns:d="{DISC}">'
                          f'<s:Header><a:RelatesTo>urn:uuid:{ref}</a:RelatesTo></s:Header><s:Body>'
                          f'<d:ProbeMatches><d:ProbeMatch><d:XAddrs>{URL}/device</d:XAddrs></d:ProbeMatch></d:ProbeMatches>'
                          '</s:Body></s:Envelope>')
                sock.sendto(response.encode(),peer)
            except (ET.ParseError,ValueError,AttributeError): continue


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass

    def do_POST(self):
        try:
            size=int(self.headers.get("Content-Length","0"))
            if not 0<size<8192: raise ValueError()
            root=ET.fromstring(self.rfile.read(size))
            nonce=base64.b64decode(root.findtext(".//{*}Nonce"),validate=True)
            stamp=root.findtext(".//{*}Created").encode()
            expected=base64.b64encode(hashlib.sha1(nonce+stamp+PASSWORD.encode()).digest()).decode()
            if root.findtext(".//{*}Username")!="fixture" or not hmac.compare_digest(root.findtext(".//{*}Password"),expected):
                self.send_error(401);return
            if root.find(".//{*}GetCapabilities") is not None:
                result=f"<Capabilities><Media><XAddr>{URL}/media</XAddr></Media></Capabilities>"
            elif root.find(".//{*}GetProfiles") is not None:
                result="".join(f'<Profiles token="{q}"><VideoEncoderConfiguration><Resolution><Width>{w}</Width>'
                               f'<Height>{h}</Height></Resolution></VideoEncoderConfiguration></Profiles>'
                               for q,w,h in [("hd",320,192),("sd",160,96)])
            elif root.find(".//{*}GetStreamUri") is not None:
                profile=root.findtext(".//{*}ProfileToken")
                if profile not in ("sd","hd"): raise ValueError()
                result=f"<Uri>rtsp://{IP}:8554/{profile}</Uri>"
            else: raise ValueError()
            raw=("<Envelope><Body>"+result+"</Body></Envelope>").encode()
            self.send_response(200);self.send_header("Content-Length",str(len(raw)));self.end_headers()
            self.wfile.write(raw)
        except (ValueError,AttributeError,ET.ParseError):
            self.send_error(400)


threading.Thread(target=multicast,daemon=True).start()
ThreadingHTTPServer((IP,8800),Handler).serve_forever()
