"""Keyboard-first Zero app. One render thread, bounded workers and nonblocking navigation."""
from __future__ import annotations
import argparse,json,math,os,queue,signal,sys,time
from collections import OrderedDict,deque
from datetime import datetime
from zoneinfo import ZoneInfo
from . import __version__
from .domain import *
from .storage import Store,TIMEOUTS
from .provider import Jobs,quote_batch,market_feed,premarket,chart,search_remote
from .hardware import Hardware,HeatmapTilt,Motion,calibrate_tilt
from .layout import ESC_EXIT_SECONDS,HEATMAP_TRANSITION_SECONDS,heatmap_levels,heatmap_pan,heatmap_shape,heatmap_viewport
from .phone import PhoneManager
from .display import Display
from .network import NetworkManager
from .view import View,pg,BG,ACCENT

class App:
 def __init__(self,config=None,scale=1,headless=False,backend='auto'):
  self.store=Store(config);self.hw=Hardware();self.network=NetworkManager();self.wifi_aps=[];self.wifi_cursor=0;self.wifi_status='';self.wifi_ssid='';self.wifi_password='';self.wifi_hidden=False;self.wifi_scan_at=0;self.motion=Motion();self.heat_tilt=HeatmapTilt();self.view=View();self.jobs=Jobs();self.phone=PhoneManager();self.feed=MarketFeed()
  self.codes=list(self.store.codes);self.quotes={c:Quote(c,name=ALIAS.get(c,{}).get('name','')) for c in self.codes}
  self.page='list';self.return_page='list';self.stack=[];self.selected=0;self.position=0.;self.target=0.;self.restart=False;self.card_key=None;self.card_pressed_at=0.;self.card_velocity=0.;self.card_slide=None;self.running=True;self.sleeping=False;self.dimmed=False;self.dirty=True
  self.last_activity=time.monotonic();self.menu_cursor=0;self.manage_cursor=0;self.heat_zoom=0;self.heat_previous=None;self.heat_origin=(0.,0.);self.heat_moved_at=0.;self.heat_manual_until=0.;self.heat_scan_at=0.;self.period=0;self.zoom=1500;self.zoom_by_period=[1500,60,60,24,30];self.chart_cache=OrderedDict();self.chart_attempt={};self.chart_errors={};self.chart_force=set();self.query='';self.hits=[];self.search_cursor=0;self.cn=True;self.search_status='';self.search_ticket=''
  self.words=json.loads((ROOT/'assets/pinyin.json').read_text(encoding='utf-8'));self.candidate_page=0;self.phone_status='';self.feed_attempt=0;self.pre_attempt={};self.quote_attempt={};self.boundary_at=0;self.boundary_direction=0;self.escape_since=None;self.toast='';self.toast_until=0;self.tilt_supported=self.hw.imu is not None
  self.ignore_text=False;self.command_keys=set();self.tilt_step=0;self.tilt_samples=[];self.tilt_buffer=deque(maxlen=10);self.motion.configure(self.store.settings.get('motion_axis',0),self.store.settings.get('motion_sign',1));self.scale=scale;self.headless=headless;self.display=Display(scale,headless,backend);self.hw.light(self.store.settings['brightness'])
  self.guide_first_network()
 def guide_first_network(self):
  if not self.headless and sys.platform.startswith('linux') and not self.store.path.exists() and self.network.available() and not self.hw.status()[0]:self.open('wifi')
 def notify(self,text):self.dirty=True;self.toast=text;self.toast_until=time.monotonic()+2.5
 def save_settings(self):
  try:self.store.save()
  except OSError:self.notify('Settings not saved')
 def refresh(self):
  self.heat_scan_at=0.
  for c in self.visible_codes():self.quote_attempt[c]=-999;self.pre_attempt[c]=-999
  if self.page=='chart':
   period=PERIODS[self.period];key=(self.current_code(),period);self.chart_force.add(key);self.chart_errors.pop(key,None)
 def current_code(self):return self.codes[self.selected%len(self.codes)] if self.codes else ''
 def visible_codes(self):
  if not self.codes:return []
  if self.page=='cards':return list(dict.fromkeys(self.codes[(self.selected+d)%len(self.codes)] for d in (0,-1,1)))
  if self.page=='chart':return [self.current_code()]
  if self.page=='heatmap':return self.codes
  first=self.selected//3*3;return self.codes[first:first+3]
 def set_sleep(self,value):
  self.dirty=True;self.sleeping=value;self.dimmed=False;self.heat_tilt.reset()
  if value:self.jobs.cancel();self.hw.light(0)
  else:self.hw.light(self.store.settings['brightness']);self.refresh()
  self.last_activity=time.monotonic()
 def replace_watchlist(self,codes):
  self.dirty=True;current=self.current_code();self.store.replace(codes);self.codes=list(self.store.codes)
  self.quotes={c:self.quotes.get(c,Quote(c,name=ALIAS.get(c,{}).get('name') or self.phone.extra_names.get(c,''))) for c in self.codes}
  self.selected=self.codes.index(current) if current in self.codes else min(self.selected,max(0,len(self.codes)-1))
  self.position=self.target=float(self.selected);self.card_slide=None;self.heat_previous=None;self.jobs.cancel()
  self.chart_errors={k:v for k,v in self.chart_errors.items() if k[0] in self.quotes};self.chart_attempt={k:v for k,v in self.chart_attempt.items() if k[0] in self.quotes}
  self.chart_cache=OrderedDict((k,v) for k,v in self.chart_cache.items() if k[0] in self.quotes);self.refresh()
 def open(self,page):
  if page==self.page:return
  self.dirty=True;self.stack.append(self.page);self.return_page=self.page;self.page=page
  if page=='search':self.cn=self.store.settings['language']=='zh';self.query='';self.hits=[];self.search_status='';self.search_cursor=0;self.candidate_page=0
  if page=='phone':
   try:self.phone.start(self.codes,{c:q.name for c,q in self.quotes.items()});self.phone_status=''
   except OSError:self.page=self.stack.pop() if self.stack else 'list';self.notify('Port 8787 is unavailable')
  if page=='manage':self.manage_cursor=0
  if page=='heatmap':
   self.heat_zoom=0;self.heat_previous=None;self.heat_tilt.reset()
   self.heat_manual_until=0.;self.heat_scan_at=time.monotonic()+.12
  if page=='wifi':self.scan_wifi()
  if page=='cards':
   self.boundary_at=0;self.position=self.target=float(self.selected);self.card_slide=None;self.motion.reset(self.position)
 def back(self):
  self.dirty=True
  if self.page=='phone':self.phone.stop()
  if self.page=='tilt-setup':self.motion.reset(self.position)
  if self.page=='cards':self.page='list';self.stack=[];return
  if self.page=='list':self.open('quit');return
  if self.page=='search' and self.query and not self.hits:self.query='';self.search_status='';return
  self.page=self.stack.pop() if self.stack else 'list'
  if self.page=='chart' and not self.codes:self.page='list'
  if self.page=='heatmap':
   self.heat_previous=None;self.heat_tilt.reset();self.heat_manual_until=0.
   self.heat_scan_at=time.monotonic()+.12
 def step(self,direction):
  if self.page in ('list','cards','chart','heatmap'):
   if not self.codes:return
   old=self.selected;self.selected=(self.selected+direction)%len(self.codes)
   if self.page!='cards' and len(self.codes)>1 and not 0<=old+direction<len(self.codes):self.show_boundary(direction)
   if self.page=='cards':
    self.target+=direction;self.motion.reset(self.target)
    if not self.store.settings['motion']:self.card_slide=(self.position,0.)
  elif self.page=='manage':self.manage_cursor=max(0,min(3,self.manage_cursor+direction))
  elif self.page=='settings':
   count=len(self.setting_rows())
   target=self.menu_cursor+direction
   if not 0<=target<count:self.show_boundary(direction)
   self.menu_cursor=target%count
  elif self.page=='wifi':self.wifi_cursor=max(0,min(max(0,len(self.wifi_aps)-1),self.wifi_cursor+direction))
  elif self.page=='search' and self.hits:self.search_cursor=max(0,min(len(self.hits)-1,self.search_cursor+direction))
 def show_boundary(self,direction):
  self.boundary_at=time.monotonic();self.boundary_direction=direction
 def move_heatmap(self,dx,dy):
  cols,rows=heatmap_shape(len(self.codes))
  if not cols:return
  row,col=divmod(self.selected,cols)
  next_row,next_col=row+dy,col+dx
  if not (0<=next_row<rows and 0<=next_col<cols):return
  index=next_row*cols+next_col
  if index>=len(self.codes):
   if not dy:return
   index=len(self.codes)-1
  if index==self.selected:return
  now=time.monotonic()
  origin=heatmap_viewport(len(self.codes),self.selected,self.heat_zoom)[:2]
  if self.heat_previous is not None:
   progress=min(1.,(now-self.heat_moved_at)/HEATMAP_TRANSITION_SECONDS)
   origin=heatmap_pan(self.heat_origin,origin,progress)
  self.heat_origin=origin
  self.heat_previous,self.selected=self.selected,index
  self.heat_moved_at=now;self.dirty=True
 def center_card(self):
  self.card_slide=None
  self.target=float(math.floor(self.position+.5))
  self.motion.reset(self.target)
 def toggle_tilt(self):
  if not self.tilt_supported:self.notify('IMU unavailable');return
  settings=self.store.settings
  field='heat_motion' if self.page=='heatmap' else 'motion'
  settings[field]=not settings[field];self.save_settings()
  if field=='heat_motion':
   self.heat_tilt.reset();self.heat_manual_until=0.
  elif settings['motion']:self.motion.reset(self.position)
  else:self.center_card()
  self.dirty=True
 def candidates(self):
  if not self.cn or not self.query or self.hits:return []
  q=re.search('[a-zA-Z]+$',self.query)
  if not q:return []
  term=q[0].lower();matches=[]
  for exact in (True,False):
   for key,word in self.words:
    if key.startswith(term) and (key==term)==exact and word not in matches:matches.append(word)
  first=self.candidate_page*3
  return matches[first:first+3]
 def choose_candidate(self,index):
  words=self.candidates()
  if index<len(words):self.query=re.sub('[a-zA-Z]+$',words[index],self.query);self.candidate_page=0
 def search(self):
  self.hits=[];self.search_cursor=0;self.search_status=''
  if not self.query.strip():return
  self.hits=local_search(self.query)
  if self.hits:return
  self.search_ticket=self.query;self.search_status='Searching...'
  if not self.jobs.submit(('search',self.query),search_remote,self.query) and ('search',self.query) not in self.jobs.pending:self.search_status='Busy. ENTER to retry'
 def enter(self):
  if self.page in ('list','cards','heatmap'):self.open('chart') if self.codes else self.open('search')
  elif self.page=='chart':self.toggle_chart_style()
  elif self.page=='settings':self.setting_action()
  elif self.page=='manage':
   target=('search','phone','edit','delete')[self.manage_cursor]
   if target=='delete' and not self.codes:return
   self.open(target)
   if target=='edit':self.query=','.join(self.codes)
  elif self.page=='search':
   if self.hits:
    hit=self.hits[self.search_cursor];code=hit['code']
    if code not in self.codes:
     try:self.replace_watchlist(self.codes+[code]);self.quotes[code].name=hit['name']
     except OSError:self.notify('Storage error');return
    self.selected=self.codes.index(code);self.page='list';self.stack=[]
   else:self.search()
  elif self.page=='delete':
   code=self.current_code()
   try:self.replace_watchlist([c for c in self.codes if c!=code]);self.page='list';self.stack=[]
   except OSError:self.notify('Delete failed')
  elif self.page=='quit':self.running=False
 def toggle_chart_style(self):
  self.store.settings['line']=not self.store.settings['line']
  self.save_settings()
 def duration(self,seconds):
  minutes=seconds>=60
  value=seconds//60 if minutes else seconds
  if self.store.settings['language']=='zh':return f"{value} {'分钟' if minutes else '秒'}"
  return f"{value} {'min' if minutes else 's'}"
 def setting_rows(self):
  s=self.store.settings
  timeout='Always on' if not s['screen_timeout'] else self.duration(s['screen_timeout'])
  return [
   ('Wi-Fi / system network','Open'),
   ('Language / 语言','中文' if s['language']=='zh' else 'English'),
   ('Brightness',str(s['brightness'])+'%' if self.hw.backlight else 'System'),
   ('Screen timeout',timeout),
   ('Idle dim','After 20s' if s['idle_dim'] else 'OFF'),
   ('Power saver','ON' if s['eco'] else 'OFF'),
   ('Refresh interval',self.duration(s['interval'])),
   ('Market colors','Green up' if s['green_up'] else 'Red up'),
   ('Tilt cards','ON' if s['motion'] else 'OFF'),
   ('Local time zone',s['timezone']),
   ('Phone watchlist','Open'),
   ('Keys and help',__version__),
  ]
 def setting_action(self):
  s=self.store.settings
  label=self.setting_rows()[self.menu_cursor][0]
  pages={'Wi-Fi / system network':'wifi','Phone watchlist':'phone','Keys and help':'help'}
  if label in pages:
   self.open(pages[label]);return
  if label=='Language / 语言':s['language']='zh' if s['language']=='en' else 'en'
  if label=='Refresh interval':
   values=[5,10,30,60,300];s['interval']=values[(values.index(s['interval'])+1)%len(values)]
  if label=='Brightness':
   if not self.hw.backlight:self.notify('System backlight is unavailable');return
   s['brightness']=s['brightness']%100+20;self.hw.light(s['brightness'])
  if label=='Screen timeout':s['screen_timeout']=TIMEOUTS[(TIMEOUTS.index(s['screen_timeout'])+1)%len(TIMEOUTS)]
  if label=='Tilt cards':
   if not self.tilt_supported:self.notify('IMU not exposed by this system');return
   if not s.get('motion_calibrated'):
    self.start_tilt_setup();return
   s['motion']=not s['motion']
   if not s['motion'] and 'cards' in self.stack:self.center_card()
   else:self.motion.reset(self.position)
  if label=='Local time zone':
   zones=['Asia/Shanghai','Asia/Hong_Kong','America/New_York','Europe/London','Asia/Tokyo']
   s['timezone']=zones[(zones.index(s['timezone'])+1)%len(zones)] if s['timezone'] in zones else zones[0]
  toggle={'Market colors':'green_up','Power saver':'eco','Idle dim':'idle_dim'}.get(label)
  if toggle:s[toggle]=not s[toggle]
  self.save_settings()
 def handle_key(self,e):
  self.last_activity=time.monotonic()
  if self.sleeping:self.set_sleep(False);return
  key=e.key
  if key==pg.K_F5:self.restart=True;self.running=False;return
  if key==pg.K_ESCAPE:self.back();return
  if key==pg.K_4 and self.page not in ('search','edit','wifi-password','wifi-name'):
   if self.page=='list':self.open('manage')
   else:self.back()
   return
  if self.page=='phone':
   if key==pg.K_b:self.set_sleep(True)
   return
  if self.page=='tilt-setup':
   if key in (pg.K_RETURN,pg.K_6):self.tilt_next()
   return
  if self.page in ('wifi-password','wifi-name'):
   if key in (pg.K_BACKSPACE,pg.K_DELETE):
    if self.page=='wifi-password':self.wifi_password=self.wifi_password[:-1]
    else:self.wifi_ssid=self.wifi_ssid[:-1]
    return
   if key==pg.K_RETURN:
    if self.page=='wifi-name':
     if self.wifi_ssid:self.open('wifi-password')
    else:self.connect_wifi()
   return
  if self.page=='wifi':
   if key in (pg.K_UP,pg.K_f):self.step(-1)
   elif key in (pg.K_DOWN,pg.K_x,pg.K_7):self.step(1)
   elif key==pg.K_5:self.scan_wifi()
   elif key in (pg.K_RETURN,pg.K_6) and self.wifi_aps:
    ap=self.wifi_aps[self.wifi_cursor];self.wifi_ssid=ap.ssid;self.wifi_password='';self.wifi_hidden=False
    if ap.secure:self.open('wifi-password')
    else:self.connect_wifi()
   elif key==pg.K_8:self.wifi_ssid='';self.wifi_password='';self.wifi_hidden=True;self.open('wifi-name')
   return
  if self.page=='wifi-connecting':return
  if self.page=='edit':
   if key in (pg.K_BACKSPACE,pg.K_DELETE):self.query=self.query[:-1];return
   if key==pg.K_RETURN:
    try:self.replace_watchlist(parse_list(self.query));self.page='list'
    except (OSError,ValueError):self.notify('Invalid list or storage error')
   return
  if self.page=='search':
   if key==pg.K_TAB:self.cn=not self.cn;return
   if key in (pg.K_BACKSPACE,pg.K_DELETE):self.query=self.query[:-1];self.hits=[];self.search_status='';self.candidate_page=0;return
   if key==pg.K_RETURN:self.enter();return
   if key in (pg.K_UP,pg.K_DOWN):self.step(-1 if key==pg.K_UP else 1);return
   if key in (pg.K_LEFT,pg.K_RIGHT) and not self.hits:self.candidate_page=max(0,self.candidate_page+(-1 if key==pg.K_LEFT else 1));return
   if self.candidates() and key in (pg.K_1,pg.K_2,pg.K_3):self.choose_candidate(key-pg.K_1);self.ignore_text=True;return
   if key==pg.K_SPACE and self.candidates():self.choose_candidate(0);self.ignore_text=True;return
   return
  if self.page=='list' and key in (pg.K_1,pg.K_2,pg.K_3):
   index=self.selected//3*3+key-pg.K_1
   if index<len(self.codes):self.selected=index;self.enter()
   return
  if self.page=='list' and pg.K_4<=key<=pg.K_8:
   if key==pg.K_5:self.open('heatmap')
   elif key==pg.K_6:self.open('cards')
   elif key==pg.K_7:self.enter()
   else:self.refresh()
   return
  if key==pg.K_RETURN or key==(pg.K_7 if self.page=='cards' else pg.K_6):self.enter();return
  if self.page in ('delete','quit'):return
  if self.page=='heatmap':
   directions={pg.K_UP:(0,-1),pg.K_f:(0,-1),pg.K_DOWN:(0,1),pg.K_x:(0,1),
               pg.K_LEFT:(-1,0),pg.K_z:(-1,0),pg.K_RIGHT:(1,0),pg.K_c:(1,0)}
   if key in directions:
    self.heat_manual_until=time.monotonic()+.18
    self.heat_tilt.stop()
    self.move_heatmap(*directions[key]);return
   if key==pg.K_5:self.heat_zoom=min(len(heatmap_levels(len(self.codes)))-1,self.heat_zoom+1);self.heat_previous=None;self.heat_scan_at=0.;return
   if key==pg.K_7:self.heat_zoom=max(0,self.heat_zoom-1);self.heat_previous=None;self.heat_scan_at=0.;return
  if self.page in ('cards','heatmap') and key==pg.K_8:self.toggle_tilt();return
  if self.page=='chart' and key in (pg.K_5,pg.K_7):
   self.zoom=max(5,min(1500,int(self.zoom*(.7 if key==pg.K_5 else 1.4))));return
  if key in (pg.K_UP,pg.K_LEFT,pg.K_f,pg.K_z):self.step(-1);return
  if key in (pg.K_DOWN,pg.K_RIGHT,pg.K_x,pg.K_c):self.step(1);return
  if key==pg.K_8:
   if self.page=='chart':self.change_period()
   elif self.page=='settings':self.open('help')
   return
  if key==pg.K_TAB:
   if self.page=='chart':self.change_period()
   elif self.page=='settings':self.back()
   else:self.menu_cursor=0;self.open('settings')
   return
  if key==pg.K_b:self.set_sleep(True);return
  if key==pg.K_u and self.page in ('chart','heatmap'):self.refresh();return
  if key==pg.K_r and self.page=='cards':self.start_tilt_setup();return
  if key==pg.K_d and self.page=='chart':self.open('delete');return
  if key==pg.K_SPACE and self.page=='chart':self.toggle_chart_style();return
  if self.page=='chart' and key in (pg.K_EQUALS,pg.K_PLUS,pg.K_MINUS):self.zoom=max(10,min(1500,int(self.zoom*(.7 if key!=pg.K_MINUS else 1.4))));return
  # Native Zero arrows are Fn+F/Z/X/C. Bare Z/X/C also navigate outside input.
  if key in (pg.K_z,pg.K_x,pg.K_c):self.step(-1 if key==pg.K_z else 1)
 def change_period(self):
  self.zoom_by_period[self.period]=self.zoom;self.period=(self.period+1)%5;self.zoom=self.zoom_by_period[self.period]
 def start_tilt_setup(self):
  if not self.tilt_supported:self.notify('IMU not available');return
  self.tilt_step=0;self.tilt_samples=[];self.tilt_buffer.clear();self.open('tilt-setup')
 def tilt_next(self):
  if not self.tilt_buffer:self.notify('Waiting for IMU samples');return
  sample=tuple(sum(v[i] for v in self.tilt_buffer)/len(self.tilt_buffer) for i in range(3))
  if self.tilt_step<3:
   self.tilt_samples.append(sample);self.tilt_step+=1;self.tilt_buffer.clear();return
  try:axis,sign=calibrate_tilt(*self.tilt_samples)
  except ValueError:self.tilt_step=0;self.tilt_samples=[];self.notify('Try again: tilt further each way');return
  self.store.settings.update(motion_axis=axis,motion_sign=sign,motion_calibrated=True,motion=True);self.save_settings();self.motion.configure(axis,sign);self.motion.reset(self.position);self.back();self.notify('Tilt calibrated')
 def scan_wifi(self):
  now=time.monotonic()
  if ('wifi-scan',) in self.jobs.pending or now-self.wifi_scan_at<2:return
  if self.jobs.submit(('wifi-scan',),self.network.scan):self.wifi_scan_at=now;self.wifi_status='Scanning...'
  else:self.wifi_status='Busy. R to retry'
 def connect_wifi(self):
  if any(key[0]=='wifi-connect' for key in self.jobs.pending):return
  if self.jobs.submit(('wifi-connect',self.wifi_ssid),self.network.connect,self.wifi_ssid,self.wifi_password,self.wifi_hidden):self.wifi_status='Connecting...';self.open('wifi-connecting')
  else:self.notify('Busy. Try connecting again')
 def tick_jobs(self):
  now=time.monotonic();updates=self.jobs.poll()
  if updates:self.dirty=True
  for key,value,error in updates:
   kind=key[0]
   if kind=='wifi-scan':
    self.wifi_aps=value or [];self.wifi_cursor=min(self.wifi_cursor,max(0,len(self.wifi_aps)-1));self.wifi_status=error or ('No networks. Press 5 to scan' if not value else '5 scan   8 hidden network')
   elif kind=='wifi-connect':
    self.wifi_status=error or 'Connected'
    if value:
     self.wifi_password='';self.hw.sampled=-99;self.refresh();self.notify('Wi-Fi connected')
     if self.page=='wifi-connecting':self.page='list';self.stack=[]
    elif self.page=='wifi-connecting':
     self.page='wifi-password';
     if self.stack and self.stack[-1]=='wifi-password':self.stack.pop()
     self.notify('Connection failed. ENTER retry')
   elif kind=='quotes':
    for c in key[1]:
     if c not in self.quotes:continue
     old=self.quotes[c]
     if value and c in value:
      new=value[c];new.pre_price=old.pre_price;new.pre_percent=old.pre_percent;new.pre_stamp=old.pre_stamp;new.pre_failed=old.pre_failed;self.quotes[c]=new
     else:old.failed=True;old.error=error or 'Quote unavailable'
   elif kind=='names' and value:
    for c,q in value.items():self.phone.extra_names[c]=q.name
   elif kind=='market' and value:self.feed=value
   elif kind=='pre' and key[1] in self.quotes:
    q=self.quotes[key[1]];q.pre_failed=bool(error)
    if value:q.pre_price,q.pre_percent,q.pre_stamp=value
   elif kind=='chart':
    if value:self.chart_cache[(key[1],key[2])]=(now,value);self.chart_cache.move_to_end((key[1],key[2]));self.chart_errors.pop((key[1],key[2]),None)
    else:
     self.chart_errors[(key[1],key[2])]='Press U to refresh'
     if (key[1],key[2]) in self.chart_cache:self.notify('Chart retry needed; cached view kept')
    while len(self.chart_cache)>6:self.chart_cache.popitem(last=False)
   elif kind=='search' and self.page=='search' and key[1]==self.query:self.hits=value or [];self.search_cursor=0;self.search_status='Search failed. Retry ENTER' if error else '' if value else 'No matches. Edit query'
  while True:
   try:codes,event,result=self.phone.inbox.get_nowait()
   except queue.Empty:break
   try:self.replace_watchlist(codes);self.phone.update(self.codes,{c:q.name for c,q in self.quotes.items()});self.phone_status=f'Saved {len(codes)} stocks';result.update(ok=True,count=len(codes))
   except (OSError,ValueError) as e:result.update(error='Could not save list')
   finally:event.set()
  if self.sleeping:return
  if self.page=='phone':
   if self.phone.activity>self.last_activity:self.last_activity=self.phone.activity
   missing=[c for c in self.codes if c not in ALIAS and not self.quotes[c].name and now-self.quote_attempt.get(c,-999)>60][:3]
   if missing and len(self.jobs.pending)<2:
    for c in missing:self.quote_attempt[c]=now
    self.jobs.submit(('quotes',tuple(missing)),quote_batch,missing)
   requests=[]
   while len(requests)<3:
    try:c=self.phone.name_requests.get_nowait()
    except queue.Empty:break
    if c not in requests and c not in self.phone.extra_names and now-self.quote_attempt.get(c,-999)>60:requests.append(c)
   if requests and len(self.jobs.pending)<3:
    for c in requests:self.quote_attempt[c]=now
    self.jobs.submit(('names',tuple(requests)),quote_batch,requests)
   self.phone.update(self.codes,{c:q.name for c,q in self.quotes.items()})
   return
  if self.page not in ('list','cards','chart','heatmap'):return
  heatmap=self.page=='heatmap'
  if heatmap:
   # Poll completions above every frame, but start new work between moves.
   animating=self.heat_previous is not None and now-self.heat_moved_at<HEATMAP_TRANSITION_SECONDS
   if animating or now<self.heat_scan_at:return
   self.heat_scan_at=now+.15
  interval=self.store.settings['interval'];visible=self.visible_codes();due=[c for c in visible if now-self.quote_attempt.get(c,-999)>(max(interval,60) if self.store.settings['eco'] and self.feed.phase(c) in ('CLOSED','LUNCH') else interval)]
  if heatmap:
   due=[] if any(key[0]=='quotes' for key in self.jobs.pending) else sorted(due,key=lambda code:self.quote_attempt.get(code,-999))[:32]
  if due and len(self.jobs.pending)<3 and self.jobs.submit(('quotes',tuple(due)),quote_batch,due):
   for c in due:self.quote_attempt[c]=now
  if now-self.feed_attempt>120 and len(self.jobs.pending)<3:self.feed_attempt=now;self.jobs.submit(('market',),market_feed)
  if self.page=='chart' and self.codes:
   self.request_chart(self.current_code(),PERIODS[self.period],now,60)
  if not heatmap:
   for code in visible:
    if len(self.jobs.pending)>=3:break
    if now-self.pre_attempt.get(code,-999)>interval and self.feed.phase(code)=='PRE':
     if self.jobs.submit(('pre',code),premarket,self.quotes[code]):self.pre_attempt[code]=now
  # Adjacent quotes load even during movement, without delaying visible requests.
  if self.codes and len(self.jobs.pending)<2 and not self.store.settings['eco']:
   neighbors=[self.codes[(self.selected+d)%len(self.codes)] for d in (-1,1)]
   cold=[c for c in dict.fromkeys(neighbors) if c not in visible and now-self.quote_attempt.get(c,-999)>max(15,interval)]
   if cold:
    for c in cold:self.quote_attempt[c]=now
    self.jobs.submit(('quotes',tuple(cold)),quote_batch,cold)
 def request_chart(self,code,period,now,ttl):
  key=(code,period);cached=self.chart_cache.get(key);forced=key in self.chart_force
  if not forced and cached and now-cached[0]<=ttl:return
  if not forced and now-self.chart_attempt.get(key,-999)<30:return
  if len(self.jobs.pending)>=3:return
  if self.jobs.submit(('chart',code,period),chart,self.quotes[code],period):
   self.chart_attempt[key]=now;self.chart_force.discard(key);self.chart_errors.pop(key,None)
 def render(self):
  self.view.green_up=self.store.settings['green_up']
  self.view.language=self.store.settings['language']
  online,battery=self.hw.status();status={'online':online,'battery':battery,'charging':self.hw.charging,'now':datetime.now(ZoneInfo(self.store.settings['timezone']))}
  if self.sleeping:self.view.surface.fill(BG);return self.view.surface
  if self.page=='list':surface=self.view.listing(self.codes,self.quotes,self.selected,self.feed,**status)
  elif self.page=='cards':surface=self.view.cards(self.codes,self.quotes,self.position,self.feed,tilt=('ON' if self.store.settings['motion'] else 'OFF') if self.tilt_supported else 'N/A',wrap=time.monotonic()-self.boundary_at<.36,**status)
  elif self.page=='heatmap':
   progress=min(1.,(time.monotonic()-self.heat_moved_at)/HEATMAP_TRANSITION_SECONDS)
   surface=self.view.heatmap(self.codes,self.quotes,self.selected,self.heat_zoom,
    previous=self.heat_previous,progress=progress,origin=self.heat_origin if self.heat_previous is not None else None,driving=self.heat_tilt.driving,tilt=('ON' if self.store.settings['heat_motion'] else 'OFF') if self.tilt_supported else 'N/A',**status)
  elif self.page=='chart' and self.codes:
   cached=self.chart_cache.get((self.current_code(),PERIODS[self.period]));surface=self.view.chart(self.quotes[self.current_code()],cached[1] if cached else [],PERIODS[self.period],self.store.settings['line'],self.zoom,self.feed,**status)
   error=self.chart_errors.get((self.current_code(),PERIODS[self.period]))
   if error and not cached:self.view.box((60,95,205,22));self.view.text(error,72,98,12)
  elif self.page=='manage':surface=self.view.menu('STOCK MANAGER',[('Search and add','Open'),('Phone watchlist','Open'),('Edit symbols','Open'),('Remove selected',self.current_code()[2:] or '--')],self.manage_cursor,actions={4:'Back',6:'Open'},**status)
  elif self.page=='edit':surface=self.view.edit(self.query,**status)
  elif self.page=='search':surface=self.view.search(self.query,self.hits,self.search_cursor,self.cn,self.candidates(),self.search_status,**status)
  elif self.page=='settings':surface=self.view.menu('SETTINGS',self.setting_rows(),self.menu_cursor,**status)
  elif self.page=='delete':surface=self.view.confirmation('REMOVE STOCK?',self.quotes[self.current_code()].title,**status)
  elif self.page=='quit':surface=self.view.confirmation('EXIT POCKET MARKET?','Return to launcher',**status)
  elif self.page=='phone':surface=self.view.phone(self.phone.url(),self.phone_status,**status)
  elif self.page=='tilt-setup':surface=self.view.tilt_setup(self.tilt_step,**status)
  elif self.page=='wifi':surface=self.view.wifi(self.wifi_aps,self.wifi_cursor,self.wifi_status,**status)
  elif self.page in ('wifi-password','wifi-name'):surface=self.view.wifi_input(self.wifi_ssid,self.wifi_password,self.page=='wifi-name',notice=self.wifi_status if self.wifi_status.startswith('Connection') else '',**status)
  elif self.page=='wifi-connecting':surface=self.view.wifi_connecting(self.wifi_ssid,**status)
  else:surface=self.view.help(**status)
  if time.monotonic()<self.toast_until:self.view.box((8,121,304,22),border=ACCENT);self.view.text(self.toast,15,125,11,width=286)
  if self.page in ('list','settings','chart') and time.monotonic()-self.boundary_at<.36:
   y=142 if self.boundary_direction>0 else 24
   pg.draw.rect(surface,ACCENT,(5,y,310,3),border_radius=1)
  if self.escape_since is not None:
   elapsed=time.monotonic()-self.escape_since
   if elapsed>=.25:surface=self.view.exit_countdown(elapsed)
  return surface
 def handle_text(self,text):
  if self.ignore_text:self.ignore_text=False;return
  if self.page not in ('search','edit','wifi-password','wifi-name'):return
  if self.sleeping:self.set_sleep(False);return
  self.last_activity=time.monotonic()
  if self.page=='wifi-password':self.wifi_password=(self.wifi_password+text)[:128];return
  if self.page=='wifi-name':self.wifi_ssid=(self.wifi_ssid+text)[:32];return
  self.query=(self.query+text)[:100000 if self.page=='edit' else 96];self.hits=[];self.search_status='';self.candidate_page=0;self.jobs.cancel_scope('search')
 def handle_event(self,e):
  self.dirty=True
  if e.type==pg.QUIT:self.running=False;return
  if e.type==pg.KEYDOWN and e.key==pg.K_ESCAPE:
   if self.sleeping:self.set_sleep(False);return
   if self.escape_since is None:self.escape_since=time.monotonic()
   self.last_activity=time.monotonic()
   return
  if e.type==pg.KEYUP and e.key==pg.K_ESCAPE:
   if self.escape_since is not None:
    elapsed=time.monotonic()-self.escape_since
    self.escape_since=None
    if elapsed>=ESC_EXIT_SECONDS:self.running=False
    elif elapsed<.25:self.back()
   return
  if self.escape_since is not None and e.type in (pg.KEYDOWN,pg.TEXTINPUT):return
  if e.type==pg.KEYUP:
   if e.key==self.card_key:
    if self.page=='cards' and time.monotonic()-self.card_pressed_at>=.35:
     self.center_card()
    self.card_key=None;self.card_velocity=0.
   if e.key in self.command_keys:self.command_keys.discard(e.key);self.ignore_text=False
   return
  if e.type==pg.TEXTINPUT:self.handle_text(e.text);return
  if e.type!=pg.KEYDOWN:return
  text=bool(getattr(e,'unicode',''));editing=self.page in ('search','edit','wifi-password','wifi-name')
  navigation=(pg.K_UP,pg.K_DOWN,pg.K_LEFT,pg.K_RIGHT,pg.K_5,pg.K_7,pg.K_f,pg.K_x,pg.K_z,pg.K_c)
  repeated=bool(getattr(e,'repeat',False))
  if repeated and self.page in ('list','cards') and e.key in (pg.K_5,pg.K_7):return
  card_left=(pg.K_LEFT,pg.K_UP,pg.K_z,pg.K_f,pg.K_COMMA,pg.K_SEMICOLON)
  card_right=(pg.K_RIGHT,pg.K_DOWN,pg.K_x,pg.K_c,pg.K_PERIOD,pg.K_SLASH)
  if self.page=='cards' and not self.sleeping and e.key in card_left+card_right:
   if not repeated and self.card_key!=e.key:
    next_direction=-1 if e.key in card_left else 1
    if (self.target-self.position)*next_direction<-.01:
     base=math.floor(self.position+.5)
     self.target=float(base);self.selected=base%len(self.codes) if self.codes else 0
    self.card_key=e.key;self.card_pressed_at=time.monotonic()
    self.card_direction=-1 if e.key in card_left else 1;self.card_velocity=0.
    self.step(self.card_direction);self.last_activity=self.card_pressed_at
   return
  if repeated and (e.key in self.command_keys or (not editing and e.key not in navigation) or (editing and e.key in (pg.K_TAB,pg.K_RETURN))):
   self.ignore_text=text;return
  old_page=self.page;was_asleep=self.sleeping;self.handle_key(e)
  opened_input=old_page not in ('search','edit','wifi-password','wifi-name') and self.page in ('search','edit','wifi-password','wifi-name')
  if was_asleep or opened_input:self.ignore_text=text
  if text and self.ignore_text:self.command_keys.add(e.key)
  if not editing and e.key not in navigation:self.command_keys.add(e.key)
 def tick_cards(self,now,dt):
  before=self.position
  held=now-self.card_pressed_at
  tilting=self.card_key is None and len(self.codes)>1 and self.store.settings['motion'] and self.tilt_supported
  if self.card_key is not None and held>=.35 and len(self.codes)>1:
   self.card_slide=None
   speed=self.card_direction*(4+4*min(1.,(held-.35)/1.2))
   self.card_velocity+=(speed-self.card_velocity)*(1-math.exp(-dt/.09))
   self.position+=self.card_velocity*dt;self.target=self.position
   self.last_activity=now
  elif self.card_slide is not None:
   start,elapsed=self.card_slide
   elapsed+=dt
   progress=min(1.,elapsed/.30)
   eased=progress*progress*(3-2*progress)
   self.position=start+(self.target-start)*eased
   self.card_slide=(start,elapsed) if progress<1. else None
  else:
   if tilting:
    moved=self.motion.update(self.hw.acceleration(),self.target,dt)
    if abs(moved-self.target)>.001:self.last_activity=now
    self.target=moved
   response=24 if tilting else 13
   self.position+=(1-math.exp(-dt*response))*(self.target-self.position)
   if abs(self.target-self.position)<.003:self.position=self.target
  if self.position!=before:self.dirty=True
  if self.codes:
   old_index=math.floor(before+.5);new_index=math.floor(self.position+.5)
   if len(self.codes)>1 and old_index//len(self.codes)!=new_index//len(self.codes):
    self.show_boundary(1 if new_index>old_index else -1)
   self.selected=new_index%len(self.codes)
 def run(self,frames=0,screenshot=None):
  clock=pg.time.Clock();last=time.monotonic();count=0;drawn_second=None;last_feedback=(False,False)
  try:
   while self.running:
    now=time.monotonic();dt=min(.1,now-last);last=now
    for e in self.display.events():self.handle_event(e)
    if self.escape_since is not None:
     held_for=time.monotonic()-self.escape_since
     if held_for>=ESC_EXIT_SECONDS:self.running=False
     elif held_for>=.25:self.dirty=True
    if not self.running:break
    if self.page=='tilt-setup' and not self.sleeping:
     sample=self.hw.acceleration()
     if sample:self.tilt_buffer.append(sample)
    if self.page!='cards' or self.sleeping:
     self.card_key=None;self.card_velocity=0.
    if self.page=='cards' and not self.sleeping:self.tick_cards(now,dt)
    settings=self.store.settings
    heat_tracking=(self.page=='heatmap' and len(self.codes)>1 and not self.sleeping
                   and self.escape_since is None and self.tilt_supported and settings['heat_motion'])
    if heat_tracking and now>=self.heat_manual_until:
     was_driving=self.heat_tilt.driving
     direction=self.heat_tilt.update(self.hw.acceleration(),dt,self.motion.axis,self.motion.sign)
     if was_driving!=self.heat_tilt.driving:self.dirty=True
     if direction:
      self.move_heatmap(*direction);self.last_activity=now
    heat_animating=self.page=='heatmap' and self.heat_previous is not None
    if heat_animating:
     self.dirty=True
     if now-self.heat_moved_at>=HEATMAP_TRANSITION_SECONDS:self.heat_previous=None
    self.tick_jobs()
    idle=now-self.last_activity
    unattended=self.page in ('list','cards','chart','heatmap')
    timeout=settings['screen_timeout']
    if timeout and self.page not in ('phone','wifi','wifi-password','wifi-name','wifi-connecting','tilt-setup') and not self.sleeping and self.escape_since is None and idle>=timeout:
     self.set_sleep(True)
    if not self.sleeping:
     dim=settings['idle_dim'] and unattended and idle>=20
     if dim!=self.dimmed:
      self.hw.light(min(5,settings['brightness']) if dim else settings['brightness'])
      self.dimmed=dim
    feedback=(now<self.toast_until,now-self.boundary_at<.36)
    if feedback!=last_feedback:self.dirty=True;last_feedback=feedback
    second=int(time.time())
    if not self.sleeping and second!=drawn_second:self.dirty=True
    if self.dirty:
     surface=self.render();self.display.present(surface);self.dirty=False;drawn_second=second
    count+=1
    if frames and count>=frames:break
    tracking=self.escape_since is not None or heat_tracking or heat_animating or self.page=='tilt-setup' or (self.page=='cards' and (
     self.card_key is not None or self.card_slide is not None or abs(self.target-self.position)>.001 or
     (self.tilt_supported and self.store.settings['motion'])))
    clock.tick(10 if self.sleeping else 30 if tracking else 15)
   if screenshot:pg.image.save(self.view.surface,screenshot)
  finally:self.phone.stop();self.jobs.close();self.hw.restore();self.display.close();pg.quit()

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--version',action='version',version=__version__);parser.add_argument('--scale',type=int,default=1);parser.add_argument('--frames',type=int,default=0);parser.add_argument('--screenshot');parser.add_argument('--headless',action='store_true');parser.add_argument('--backend',choices=['auto','fb','sdl'],default='auto');parser.add_argument('--config');parser.add_argument('--page',choices=['list','cards','search','settings','help'],default=None);args=parser.parse_args()
 if args.headless:os.environ['SDL_VIDEODRIVER']='dummy'
 app=App(args.config,args.scale,args.headless,args.backend)
 if args.page:app.page=args.page
 signal.signal(signal.SIGTERM,lambda *_:setattr(app,'running',False))
 app.run(args.frames,args.screenshot)
 if app.restart:os.execv(sys.executable,[sys.executable,'-m','pocket_market.app']+sys.argv[1:])
if __name__=='__main__':main()
