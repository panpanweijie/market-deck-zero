"""Phone editor exists only while W is open. Mutations are applied on the UI thread."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import parse_qs,urlparse
import json,secrets,threading,socket,queue
from .domain import ROOT,parse_list,ALIAS
class PhoneManager:
 def __init__(self):self.server=None;self.token='';self.inbox=queue.Queue();self.snapshot={};self.names={};self.extra_names={};self.name_requests=queue.Queue();self.activity=0
 def start(self,codes,names):
  if self.server:return
  self.token=secrets.token_hex(24);self.update(codes,names);manager=self
  class Handler(BaseHTTPRequestHandler):
   def log_message(self,*args):pass
   def send(self,status,value,content='application/json; charset=utf-8'):
    raw=value.encode() if isinstance(value,str) else json.dumps(value,ensure_ascii=False).encode()
    self.send_response(status);self.send_header('Content-Type',content);self.send_header('Content-Length',str(len(raw)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('X-Frame-Options','DENY');self.end_headers();self.wfile.write(raw)
   def do_GET(self):
    import time
    manager.activity=time.monotonic();path=urlparse(self.path).path
    if path=='/':return self.send(200,(ROOT/'assets/phone.html').read_text(encoding='utf-8'),'text/html; charset=utf-8')
    if path=='/api/watchlist':return self.send(200,{**manager.snapshot,'csrf':manager.token})
    if path=='/api/names':
     try:codes=parse_list(parse_qs(urlparse(self.path).query).get('symbols',[''])[0])[:8]
     except ValueError:return self.send(400,{'error':'Invalid symbols'})
     for c in codes:
      if c not in manager.names:manager.name_requests.put(c)
     return self.send(200,{'names':{c:manager.names[c] for c in codes if c in manager.names}})
    self.send(404,{'error':'Not found'})
   def do_POST(self):
    if urlparse(self.path).path!='/api/watchlist':return self.send(404,{'error':'Not found'})
    try:
     length=int(self.headers.get('Content-Length','0'))
     if not 0<length<=100000:return self.send(413,{'error':'List too large'})
     self.connection.settimeout(8);data=parse_qs(self.rfile.read(length).decode(),keep_blank_values=True)
     if not secrets.compare_digest(data.get('csrf',[''])[0],manager.token):return self.send(403,{'error':'Please reopen W and retry'})
     codes=parse_list(data.get('symbols',[''])[0]);event=threading.Event();result={};manager.inbox.put((codes,event,result))
     if not event.wait(4):return self.send(503,{'error':'Device busy; retry'})
     return self.send(200 if result.get('ok') else 507,result)
    except (ValueError,UnicodeError):return self.send(400,{'error':'Invalid watchlist'})
  self.server=ThreadingHTTPServer(('0.0.0.0',8787),Handler);self.server.daemon_threads=True
  threading.Thread(target=self.server.serve_forever,daemon=True,name='phone-editor').start()
 def update(self,codes,names):
  self.names={**self.extra_names,**{c:n for c,n in names.items() if n}}
  for c in codes:
   if c in ALIAS:self.names[c]=ALIAS[c]['name']
  from pathlib import Path
  import hashlib
  machine=Path('/etc/machine-id');identity=machine.read_text(encoding='utf-8').strip() if machine.exists() else socket.gethostname()
  self.snapshot={'symbols':','.join(codes),'names':self.names,'device':hashlib.sha256(identity.encode()).hexdigest()[:16]}
 def url(self):
  from pathlib import Path
  try:
   import fcntl, struct
   with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
    for interface in sorted(Path('/sys/class/net').glob('*')):
     if not (interface/'wireless').exists() and not (interface/'phy80211').exists():
      continue
     try:
      address=fcntl.ioctl(sock,0x8915,struct.pack('256s',interface.name.encode()[:15]))
      return f'http://{socket.inet_ntoa(address[20:24])}:8787/'
     except OSError:
      continue
  except ImportError:
   pass
  try:
   with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as sock:
    sock.connect(('192.0.2.1',9))
    host=sock.getsockname()[0]
    if host and not host.startswith('127.'):
     return f'http://{host}:8787/'
  except OSError:
   pass
  return ''
 def stop(self):
  if self.server:self.server.shutdown();self.server.server_close();self.server=None;self.token=''
