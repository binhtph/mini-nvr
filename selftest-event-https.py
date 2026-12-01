#!/usr/bin/env python3
"""Local HTTPS/digest challenge and multipart streaming test. No external DVR."""
import base64,hashlib,http.server,json,ssl,subprocess,tempfile,threading,time
from pathlib import Path
import server
with tempfile.TemporaryDirectory() as tmp:
    d=Path(tmp); (d/'rec').mkdir(); (d/'lock').touch()
    subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-days','1','-subj','/CN=localhost','-keyout',str(d/'key.pem'),'-out',str(d/'cert.pem')],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True)
    pub=subprocess.check_output(['openssl','x509','-in',str(d/'cert.pem'),'-pubkey','-noout']); der=subprocess.check_output(['openssl','pkey','-pubin','-outform','DER'],input=pub); pin='sha256//'+base64.b64encode(hashlib.sha256(der).digest()).decode()
    received=[]
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_GET(self):
            auth=self.headers.get('Authorization','')
            if not auth.startswith('Digest '):
                self.send_response(401);self.send_header('WWW-Authenticate','Digest realm="test", nonce="abcdefgh", qop="auth", algorithm=MD5');self.send_header('Content-Length','0');self.end_headers();return
            received.append(auth.startswith('Digest username="viewer"'))
            if self.path.endswith('/motionDetection'):
                payload=b'<MotionDetection xmlns="http://www.isapi.org/ver20/XMLSchema"><enabled>true</enabled></MotionDetection>'
            elif self.path.endswith('/VMD-1'):
                payload=b'<EventTrigger><id>VMD-1</id><eventType>VMD</eventType><videoInputChannelID>1</videoInputChannelID><EventTriggerNotificationList><EventTriggerNotification><notificationMethod>center</notificationMethod></EventTriggerNotification></EventTriggerNotificationList></EventTrigger>'
            elif self.path.endswith('/VMD_video1'):
                payload=('<Schedule><id>VMD_video1</id><eventType>VMD</eventType><TimeBlockList>'+''.join(f'<TimeBlock><dayOfWeek>{i}</dayOfWeek><TimeRange><beginTime>00:00</beginTime><endTime>24:00</endTime></TimeRange></TimeBlock>' for i in range(1,8))+'</TimeBlockList></Schedule>').encode()
            else:payload=None
            if payload is not None:
                self.send_response(200);self.send_header('Content-Type','application/xml');self.send_header('Content-Length',str(len(payload)));self.end_headers();self.wfile.write(payload);return
            self.send_response(200);self.send_header('Content-Type','multipart/mixed; boundary=boundary');self.end_headers()
            payload=b'--boundary\r\nContent-Type: application/xml\r\n\r\n<EventNotificationAlert xmlns="http://www.hikvision.com/ver20/XMLSchema"><channelID>0</channelID><eventType>videoloss</eventType><eventState>inactive</eventState></EventNotificationAlert>\r\n--boundary\r\nContent-Type: application/xml\r\n\r\n<EventNotificationAlert><channelID>1</channelID><eventType>VMD</eventType><eventState>active</eventState></EventNotificationAlert>\r\n'
            try:
                for i in range(0,len(payload),19):self.wfile.write(payload[i:i+19]);self.wfile.flush();time.sleep(.005)
                time.sleep(2)
            except (OSError,ssl.SSLError):pass
    httpd=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler);httpd.daemon_threads=True; ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain(d/'cert.pem',d/'key.pem');httpd.socket=ctx.wrap_socket(httpd.socket,server_side=True);threading.Thread(target=httpd.serve_forever,daemon=True).start()
    n=server.NVR({'recordings':str(d/'rec'),'mount':'/','hardGiB':20,'state':str(d/'state'),'cache':str(d/'cache'),'lock':str(d/'lock'),'adminHash':'unused'})
    cfg={'enabled':True,'url':f'https://127.0.0.1:{httpd.server_port}','username':'viewer','password':'test-password','tls':'pin','pin':pin,'post':30,'mapping':{'cam01':1},'confirm':'SAVE EVENT'}
    sid=n.events.save(cfg)['id']; threading.Thread(target=n.events.listener,daemon=True).start()
    deadline=time.monotonic()+6
    while time.monotonic()<deadline and not n.events.status()['active']:time.sleep(.05)
    assert n.events.status()['connected'] and 'cam01' in n.events.status()['active'] and received and all(received),n.events.status()
    deadline=time.monotonic()+8
    while time.monotonic()<deadline and n.events.status()['cameras']['cam01']['health']['state']!='READY':time.sleep(.05)
    assert n.events.status()['cameras']['cam01']['health']['state']=='READY',n.events.status()
    n.events.save({'id':sid,'action':'disable','confirm':'SAVE EVENT'});httpd.shutdown();httpd.server_close(); print('PASS real curl HTTPS public-key pin, Digest challenge, split multipart XML, heartbeat, VMD, actual read-only health GETs')
