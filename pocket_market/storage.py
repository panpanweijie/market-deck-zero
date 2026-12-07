"""Atomic, user-owned configuration; version upgrades never replace a watchlist."""
import json,os,tempfile
from pathlib import Path
from zoneinfo import ZoneInfo,ZoneInfoNotFoundError
from .domain import DEFAULTS,parse_list
DEFAULT_SETTINGS={'interval':5,'brightness':20,'screen_timeout':0,'motion':False,'heat_motion':False,'motion_axis':0,'motion_sign':1,'motion_calibrated':False,'timezone':'Asia/Shanghai','line':False,'green_up':False,'eco':False,'idle_dim':False,'language':'en'}
TIMEOUTS=[2,5,10,30,60,300,1800,3600,0]
def safe_settings(raw):
 result=dict(DEFAULT_SETTINGS)
 if not isinstance(raw,dict):return result
 for name,allowed in [('interval',[5,10,30,60,300]),('screen_timeout',TIMEOUTS),('motion_axis',[0,1]),('motion_sign',[-1,1]),('brightness',[20,40,60,80,100])]:
  value=raw.get(name)
  if type(value) is int and value in allowed:result[name]=value
 for name in ('motion','heat_motion','line','motion_calibrated','green_up','eco','idle_dim'):
  if type(raw.get(name)) is bool:result[name]=raw[name]
 if type(raw.get('line')) is not bool and type(raw.get('line_5d')) is bool:result['line']=raw['line_5d']
 if raw.get('language') in ('en','zh'):result['language']=raw['language']
 zone=raw.get('timezone')
 if isinstance(zone,str):
  try:ZoneInfo(zone);result['timezone']=zone
  except (ValueError,ZoneInfoNotFoundError):pass
 return result
class Store:
 def __init__(self,path=None):
  self.path=Path(path or os.environ.get('POCKET_MARKET_CONFIG',Path.home()/'.config/pocket-market-zero/config.json'))
  self.data={'watchlist':list(DEFAULTS),'settings':dict(DEFAULT_SETTINGS)}
  if self.path.exists():
   try:
    d=json.loads(self.path.read_text(encoding='utf-8'))
    if not isinstance(d,dict) or not isinstance(d.get('watchlist',DEFAULTS),list):raise ValueError('Invalid config')
    codes=parse_list(','.join(d.get('watchlist',DEFAULTS)));settings=safe_settings(d.get('settings',{}))
    self.data.update(watchlist=codes,settings=settings)
   except (OSError,ValueError,TypeError):self.error='Configuration unreadable; original file preserved until an explicit save'
 @property
 def codes(self):return self.data['watchlist']
 @property
 def settings(self):return self.data['settings']
 def save(self):
  self.path.parent.mkdir(parents=True,exist_ok=True);fd,name=tempfile.mkstemp(prefix='.config-',dir=self.path.parent)
  try:
   with os.fdopen(fd,'w',encoding='utf-8') as f:json.dump(self.data,f,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
   os.chmod(name,0o600);os.replace(name,self.path)
  finally:
   if os.path.exists(name):os.unlink(name)
 def replace(self,codes):
  clean=parse_list(','.join(codes));old=self.data['watchlist'];self.data['watchlist']=clean
  try:self.save()
  except OSError:self.data['watchlist']=old;raise
