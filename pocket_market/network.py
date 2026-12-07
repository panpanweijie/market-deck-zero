"""NetworkManager adapter: retain OS profiles/roaming, never manage wpa_supplicant."""
from dataclasses import dataclass
import shutil,subprocess
class NetworkError(Exception):pass
@dataclass(frozen=True)
class AccessPoint:
 ssid:str
 signal:int
 secure:bool
 active:bool

def split_escaped(line):
 fields=[];value=[];escape=False
 for c in line:
  if escape:value.append(c);escape=False
  elif c=='\\':escape=True
  elif c==':':fields.append(''.join(value));value=[]
  else:value.append(c)
 if escape:value.append('\\')
 fields.append(''.join(value));return fields

def parse_scan(text):
 aps={}
 for line in text.splitlines():
  f=split_escaped(line)
  if len(f)!=4 or not f[0]:continue
  try:signal=max(0,min(100,int(f[1])))
  except ValueError:continue
  ap=AccessPoint(f[0],signal,f[2] not in ('','--'),f[3]=='*')
  previous=aps.get(ap.ssid)
  if not previous or (ap.active,ap.signal)>(previous.active,previous.signal):aps[ap.ssid]=ap
 return sorted(aps.values(),key=lambda a:(not a.active,-a.signal,a.ssid))

class NetworkManager:
 def __init__(self,runner=None):self.runner=runner or subprocess.run
 def available(self):return bool(shutil.which('nmcli'))
 def scan(self):
  if not self.available():raise NetworkError('Use launcher Settings > Wi-Fi')
  opts=dict(capture_output=True,text=True,timeout=12)
  # A busy rescan can still leave a usable OS scan cache; always read it.
  try:self.runner(['nmcli','--wait','8','device','wifi','rescan'],**opts)
  except subprocess.TimeoutExpired:pass
  try:
   r=self.runner(['nmcli','-t','-f','SSID,SIGNAL,SECURITY,IN-USE','device','wifi','list','--rescan','no'],**opts)
  except (OSError,subprocess.TimeoutExpired) as e:raise NetworkError('Scan failed. R to retry') from e
  if r.returncode:raise NetworkError('Scan failed. R to retry')
  return parse_scan(r.stdout)
 def connect(self,ssid,password='',hidden=False):
  if not self.available():raise NetworkError('System Wi-Fi manager unavailable')
  if not ssid or len(ssid.encode())>32 or any(c in ssid for c in ('\n','\r','\0')):raise NetworkError('Invalid Wi-Fi name')
  if len(password)>128 or any(c in password for c in ('\n','\r','\0')):raise NetworkError('Invalid password')
  args=['nmcli','--ask','--wait','20','device','wifi','connect',ssid]
  if hidden:args+=['hidden','yes']
  # --ask reads credentials from stdin. Do not expose passwords in argv or logs.
  try:r=self.runner(args,input=password+'\n',capture_output=True,text=True,timeout=28)
  except (OSError,subprocess.TimeoutExpired) as e:raise NetworkError('Connection timed out') from e
  if r.returncode:
   denied=any(word in ((r.stderr or '')+' '+(r.stdout or '')).lower() for word in ('not authorized','permission denied','insufficient privileges'))
   raise NetworkError('Wi-Fi permission denied. Use system Settings' if denied else 'Connection failed. Check password')
  return True
