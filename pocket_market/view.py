"""320x170 SDL view. Render cache avoids repeated FreeType work while cards move."""
import os,math
from datetime import datetime
from functools import lru_cache
from pathlib import Path
os.environ['PYGAME_HIDE_SUPPORT_PROMPT']='1'
import pygame as pg
from .locale import translate
from .layout import ESC_EXIT_SECONDS,HEATMAP_CLIP,chart_ticks,heatmap_pan,heatmap_tiles,heatmap_viewport,readable_candles,sessions
from .domain import MarketFeed,quote_status,quote_time,market_zone
BG='#0A1018';PANEL='#152330';EDGE='#293D4C';INK='#EBF3F8';MUTED='#8199AA';ACCENT='#74DDC4';UP='#FF7159';DOWN='#35D5B0';WARN='#FFB36A';FOOTER_INK='#A9BAC8';PREMARKET_PANEL='#35414A'
class View:
 def __init__(self):
  pg.font.init();self.surface=pg.Surface((320,170));self.fonts={};self.green_up=False;self.language='en'
  candidates=[os.environ.get('POCKET_MARKET_FONT',''),'/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf','/System/Library/Fonts/STHeiti Light.ttc','/System/Library/Fonts/Supplemental/Arial Unicode.ttf']
  self.fontpath=next((p for p in candidates if p and Path(p).exists()),None)
 def font(self,size,bold=False):
  key=size,bold
  if key not in self.fonts:
   f=pg.font.Font(self.fontpath,size);f.set_bold(bold);self.fonts[key]=f
  return self.fonts[key]
 @lru_cache(maxsize=1200)
 def glyph(self,text,size,color,bold=False):return self.font(size,bold).render(str(text),True,color)
 def text(self,text,x,y,size=12,color=INK,bold=False,right=False,width=None,localize=True):
  text=self.tr(str(text)) if localize else str(text)
  if width:
   while text and self.font(size,bold).size(text)[0]>width:text=text[:-2]+'…' if len(text)>1 else ''
  image=self.glyph(text,size,color,bold);self.surface.blit(image,(round(x-image.get_width() if right else x),round(y)))
 def tr(self,text):return translate(text,self.language)
 def box(self,rect,color=PANEL,r=7,border=None):
  pg.draw.rect(self.surface,color,pg.Rect(rect),border_radius=r)
  if border:pg.draw.rect(self.surface,border,pg.Rect(rect),width=1,border_radius=r)
 def pill(self,value,x,y,width=66,height=22):
  color=self.market_color(value);self.box((x,y,width,height),color,5)
  g=self.glyph(f'{value:+.2f}%',12,BG,True);self.surface.blit(g,(x+(width-g.get_width())/2,y+(height-g.get_height())/2))
 def header(self,title,count='',online=True,battery=None,now=None,charging=False):
  self.surface.fill(BG);self.text(title,8,4,12,ACCENT,True,width=111)
  clock=self.glyph((now or datetime.now()).strftime('%H:%M:%S'),12,INK,True)
  title_right=8+min(111,self.font(12,True).size(self.tr(title))[0])
  count_left=239-min(45,self.font(10).size(self.tr(count))[0])
  clock_x=(title_right+count_left)//2 if count else 157
  self.surface.blit(clock,clock.get_rect(midtop=(clock_x,4)))
  if count:self.text(count,239,5,10,MUTED,right=True,width=45)
  pg.draw.circle(self.surface,ACCENT if online else UP,(251 if charging else 263,11),3)
  self.battery_indicator(battery,charging)
  pg.draw.line(self.surface,EDGE,(8,23),(312,23))
 def battery_indicator(self,battery,charging):
  level=None if battery is None else max(0,min(100,battery))
  accent=ACCENT if charging else UP if level is not None and level<=15 else INK
  self.box((270,5,37,14),PANEL,3,accent)
  self.box((307,9,3,6),accent,1)
  if level:
   pg.draw.line(self.surface,accent,(273,16),(273+round(30*level/100),16),1)
  label=self.glyph('--' if level is None else f'{level}%',9,INK,True)
  self.surface.blit(label,label.get_rect(center=(288,10)))
  if charging:
   pg.draw.lines(self.surface,ACCENT,False,[(264,6),(260,11),(264,11),(261,16)],1)
 def footer(self,actions):
  pg.draw.line(self.surface,EDGE,(8,146),(312,146))
  for key,label in actions.items():
   x=50+(key-4)*55
   glyph=self.glyph(self.tr(label),10,FOOTER_INK,True)
   self.surface.blit(glyph,glyph.get_rect(midtop=(x,149)))
   pg.draw.line(self.surface,ACCENT,(x-10,165),(x+10,165),2)
 def market_color(self,value):
  return UP if (value>=0) != self.green_up else DOWN
 def premarket_numbers(self,q):
  zone=market_zone(q.code)
  if q.pre_price is None or not q.pre_stamp or datetime.fromtimestamp(q.pre_stamp,zone).date()!=datetime.now(zone).date():
   return None,None
  return q.pre_price,q.pre_percent

 def card_premarket(self,q,x,y,width):
  price,percent=self.premarket_numbers(q)
  band=pg.Rect(x+10,y+76,width-20,21)
  price_text='--' if price is None else f'{price:.3f}'
  percent_text='--' if percent is None else f'{percent:+.2f}%'
  price_glyph=self.glyph(price_text,12,INK if price is not None else MUTED)
  percent_glyph=self.glyph(percent_text,12,MUTED if percent is None else self.market_color(percent),True)
  if price_glyph.get_width()+percent_glyph.get_width()+19>band.w:return 0
  tag=self.glyph(self.tr('PRE'),10,INK)
  tag_box=pg.Rect(0,y+7,tag.get_width()+12,16)
  tag_box.right=band.right
  if tag_box.left<=x+22:return 0
  self.box(band,PREMARKET_PANEL,4)
  self.box(tag_box,PREMARKET_PANEL,3)
  self.surface.blit(tag,tag.get_rect(center=tag_box.center))
  self.surface.blit(price_glyph,price_glyph.get_rect(midleft=(band.x+6,band.centery)))
  self.surface.blit(percent_glyph,percent_glyph.get_rect(midright=(band.right-6,band.centery)))
  return tag_box.left

 def pre(self,q,x,center_y,price_right,percent_right):
  label=self.glyph(self.tr('PRE'),10,MUTED)
  label_box=label.get_bounding_rect()
  self.surface.blit(label,(x-label_box.left,center_y-label_box.centery))
  price,percent=self.premarket_numbers(q)
  price='--' if price is None else f'{price:.3f}'
  color=MUTED if percent is None else self.market_color(percent)
  # Anchor each number to its own column so its sign and decimals stay visible.
  for value,left,right in ((price,x+label_box.width+5,price_right),
                           ('--' if percent is None else f'{percent:+.2f}%',price_right+7,percent_right)):
   glyph=self.glyph(value,11,color)
   glyph=glyph.subsurface(glyph.get_bounding_rect())
   if glyph.get_width()>right-left:
    glyph=pg.transform.scale(glyph,(right-left,glyph.get_height()))
   self.surface.blit(glyph,glyph.get_rect(midright=(right,center_y)))
 def listing(self,codes,quotes,selected,feed=None,**status):
  feed=feed or MarketFeed();self.header('WATCHLIST',f'{selected+1 if codes else 0}/{len(codes)}',**status)
  first=selected//3*3
  for row,code in enumerate(codes[first:first+3]):
   q=quotes[code];phase=feed.phase(code);y=28+row*38;active=first+row==selected
   self.box((7,y,306,35),PANEL,6,ACCENT if active else None)
   self.quote_title(q,phase,15,y+2,14,112)
   price='--' if q.price is None else f'{q.price:.3f}'
   color=INK if phase in ('OPEN','AUCTION') else MUTED
   if phase=='PRE':
    self.text(q.subtitle,15,y+20,10,MUTED,width=114,localize=False)
    regular=self.glyph(price,18,color)
    ink=regular.get_bounding_rect()
    self.surface.blit(regular,(234-ink.right,y+11-ink.centery))
    if q.price is not None:self.pill(q.percent,241,y+2,65,17)
    self.pre(q,137,y+26,234,303)
   else:
    self.text(q.subtitle,15,y+19,10,MUTED,width=118,localize=False)
    self.text(price,234,y+3,18,color,right=True)
    if q.price is not None:self.pill(q.percent,241,y+5,65,24)
  self.footer({4:'Manage',5:'Heatmap',6:'Cards',7:'Details',8:'Refresh'});return self.surface
 def quote_title(self,q,phase,x,y,size,width):
  title=q.title
  while title and self.font(size).size(title)[0]>width:
   title=title[:-2]+'…' if len(title)>1 else ''
  glyph=self.glyph(title,size,INK)
  self.surface.blit(glyph,(x,y))
  state=quote_status(q,phase)
  if state:
   pg.draw.circle(self.surface,'#FF5363' if state=='error' else '#FFC55C',
                  (x+glyph.get_width()+7,y+glyph.get_height()//2),2)

 def cards(self,codes,quotes,position,feed=None,**status):
  feed=feed or MarketFeed()
  tilt=status.pop('tilt','OFF')
  wrap=status.pop('wrap',False)
  n=len(codes);center=math.floor(position+.5)
  selected=center%n if n else 0
  self.header('FOCUS',f'{selected+1 if n else 0}/{n}',**status)
  if n:
   spacing=216
   edge,accent=pg.Color(EDGE),pg.Color(ACCENT)
   for i in (range(center-1,center+2) if n>1 else [center]):
    q=quotes[codes[i%n]]
    phase=feed.phase(q.code)
    distance=abs(i-position)
    lift=max(0.,1-distance)
    lift=lift*lift*(3-2*lift)
    width,height=176+round(48*lift),89+round(19*lift)
    y=round(85-height/2-4*lift)
    x=round(160+(i-position)*spacing)-width//2
    visible=pg.Rect(x,y,width,height).clip(pg.Rect(0,y,320,height))
    if visible.width<=2:continue
    self.box((x+6,y+4,width,height),'#090E17',8)
    self.box((x,y,width,height),PANEL,8,edge.lerp(accent,lift))
    old_clip=self.surface.get_clip()
    self.surface.set_clip(visible.inflate(-4,-4))
    if visible.width>=112:
     pre_left=0
     if phase=='PRE' and height>=99:
      pre_left=self.card_premarket(q,x,y,width)
     title_width=pre_left-x-23 if pre_left else width-30
     self.quote_title(q,phase,x+10,y+6,16,title_width)
     self.text(q.subtitle,x+10,y+27,10,MUTED,width=width-20,localize=False)
     price=self.glyph('--' if q.price is None else f'{q.price:.3f}',23,INK if phase in ('OPEN','AUCTION') else MUTED)
     if price.get_width()>width-81:
      price=self.glyph('--' if q.price is None else f'{q.price:.3f}',16,INK)
     self.surface.blit(price,price.get_rect(midleft=(x+(16 if pre_left else 10),y+56)))
     if q.price is not None:self.pill(q.percent,x+width-69,y+45,60,22)
     if phase!='PRE':
      market=self.tr(q.code[:2].upper())
      state=self.tr({'OPEN':'Trading','CLOSED':'Closed','LUNCH':'Lunch','AUCTION':'Auction'}.get(phase,phase))
      self.text(f'{market} · {state}',x+10,y+79,10,MUTED)
      stamp=quote_time(q)
      if stamp:self.text(stamp.strftime('%m-%d %H:%M'),x+width-10,y+79,10,MUTED,right=True)
    else:
     name=self.glyph(q.code[2:],10,INK)
     self.surface.blit(name,name.get_rect(midtop=(visible.centerx,y+27)))
     change=self.glyph('--' if q.price is None else f'{q.percent:+.1f}%',9,MUTED if q.price is None else self.market_color(q.percent),True)
     self.surface.blit(change,change.get_rect(midtop=(visible.centerx,y+48)))
    self.surface.set_clip(old_clip)
   rail_y=141
   thickness=3 if wrap else 1
   pg.draw.rect(self.surface,ACCENT if wrap else EDGE,(24,rail_y-thickness//2,273,thickness),border_radius=1)
   dot_x=24+round(selected*272/max(1,n-1))
   pg.draw.ellipse(self.surface,WARN if wrap else ACCENT,(dot_x-2,rail_y-2,5,5))
  self.footer({4:'Back',7:'Details',8:'Tilt off' if tilt=='ON' else 'Tilt on'})
  return self.surface

 def heatmap(self,codes,quotes,selected,zoom=0,*,previous=None,progress=1.,origin=None,tilt='OFF',driving=False,**status):
  n=len(codes)
  self.header('WATCHLIST MAP',f'{selected+1}/{n}' if n else '',**status)
  left,top,wide,high=heatmap_viewport(n,selected,zoom)
  if not n:self.text('Add stocks to see your heatmap',12,70,13,MUTED)
  else:
   changes=[quotes[code].percent for code in codes if quotes[code].price is not None and not quotes[code].failed]
   rising=sum(v>0 for v in changes)
   falling=sum(v<0 for v in changes)
   legend=[('Rising',rising,self.market_color(1)),('Falling',falling,self.market_color(-1)),
           ('Flat',len(changes)-rising-falling,MUTED),('No quote',n-len(changes),MUTED)]
   x=8
   for label,number,color in legend:
    glyph=self.glyph(f'{self.tr(label).strip()} {number}',9,color,True)
    self.surface.blit(glyph,(x,26));x+=glyph.get_width()+6
   blend=progress*progress*(3-2*progress)
   if origin is None and previous is not None and previous<n:
    origin=heatmap_viewport(n,previous,zoom)[:2]
   if origin is not None:left,top=heatmap_pan(origin,(left,top),progress)
   legend_right=x
   focus=quotes[codes[selected]]
   valid_quote=focus.price is not None and not focus.failed
   focus_change=f'{focus.percent:+.2f}%' if valid_quote else '--'
   clip=pg.Rect(HEATMAP_CLIP)
   old_clip=self.surface.get_clip()
   self.surface.set_clip(clip)
   tiles=heatmap_tiles(n,(left,top,wide,high))
   focus_outline=ACCENT if tilt=='ON' and driving else INK
   # Draw the focused tile last so its edges can extend over its neighbors.
   for i,tile in sorted(tiles,key=lambda tile:tile[0]==selected):
    rect=pg.Rect(tile)
    q=quotes[codes[i]]
    if q.price is None or q.failed or q.percent==0:fill=PANEL
    else:
     tone=pg.Color(self.market_color(q.percent))
     fill=pg.Color('#222B30').lerp(tone,.26+.52*min(abs(q.percent)/5,1))
    w,h=rect.size
    wide_quote=zoom>0 and w>=92 and h>=47 and clip.contains(rect)
    emphasis=blend if i==selected else 1-blend if i==previous else 0.
    if emphasis:
     rect=rect.inflate(round(min(w*.22,4 if wide_quote else 19)*emphasis),round(min(h*.31,4 if wide_quote else 10)*emphasis))
     if i==selected:rect.clamp_ip(clip)
    self.box(rect,fill,2,focus_outline if i==selected else None)
    valid_tile=q.price is not None and not q.failed
    tile_change=f'{q.percent:+.2f}%' if valid_tile else '--'
    price=f'{q.price:.3f}' if valid_tile else '--'
    if wide_quote:
     title_left=rect.x+9
     self.text(q.title,title_left,rect.y+2,10,INK,width=rect.w-18,localize=False)
     pair_width=self.font(10).size(price)[0]+self.font(10,True).size(tile_change)[0]+7
     if pair_width<=rect.w-18:
      self.text(price,title_left,rect.y+16,10,INK)
     self.text(tile_change,rect.right-9,rect.y+16,10,INK,True,right=True,width=rect.w-18)
     continue
    if i!=selected and (i!=previous or not emphasis):
     if h>=16 and w>=24:
      self.text(q.title,rect.x+4,rect.y+2,10,INK,width=w-8,localize=False)
     if h>=28 and w>=40:
      self.text(tile_change,rect.x+4,rect.y+14,10,INK,True,width=w-8)
     continue
    text_width=rect.w-8
    if rect.h>=14 and text_width>=16:
     self.text(q.title,rect.x+4,rect.y+2,10,INK,width=text_width,localize=False)
    change_width=self.font(10,True).size(tile_change)[0]
    if rect.h>=27 and text_width>=change_width:
     self.text(tile_change,rect.right-4,rect.y+14,10,INK,True,right=True)
     if valid_tile:
      price_width=self.font(10).size(price)[0]
      if text_width>=change_width+price_width+8:
       self.text(price,rect.x+4,rect.y+14,10,INK)
      elif rect.h>=40 and text_width>=price_width:
       self.text(price,rect.x+4,rect.y+26,10,INK)
   self.surface.set_clip(old_clip)
   color=self.market_color(focus.percent) if valid_quote else MUTED
   label=self.glyph(focus_change,10,color,True)
   self.surface.blit(label,label.get_rect(topright=(311,26)))
   name_right=306-label.get_width()
   self.text(focus.title,name_right,26,10,INK,right=True,width=max(12,name_right-legend_right),localize=False)
  self.footer({4:'Back',5:'Zoom +',6:'Details',7:'Zoom -',8:'Tilt off' if tilt=='ON' else 'Tilt on'})
  return self.surface

 @lru_cache(maxsize=120)
 def axis_label(self,label):
  if not hasattr(self,'axis_font'):
   choices=('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf','/System/Library/Fonts/Menlo.ttc')
   path=next((p for p in choices if Path(p).is_file()),None)
   self.axis_font=pg.font.Font(path,11)
  return self.axis_font.render(label,True,INK)

 def exit_countdown(self,elapsed):
  self.surface.fill(BG)
  self.box((27,30,266,111),PANEL,10,EDGE)
  title=self.glyph(self.tr('Return to launcher'),19,INK,True)
  hint=self.glyph(self.tr('Release Esc to cancel'),11,MUTED)
  remaining=max(0,math.ceil((ESC_EXIT_SECONDS-elapsed)*10))/10
  number=self.glyph(f'{remaining:.1f}s',19,ACCENT,True)
  self.surface.blit(title,title.get_rect(midtop=(160,46)))
  self.surface.blit(number,number.get_rect(midtop=(160,72)))
  self.box((56,101,208,7),EDGE,3)
  progress=min(208,round(208*elapsed/ESC_EXIT_SECONDS))
  if progress:self.box((56,101,progress,7),ACCENT,3)
  self.surface.blit(hint,hint.get_rect(midtop=(160,115)))
  return self.surface

 def chart(self,q,bars,period='D',line=False,zoom=60,feed=None,**status):
  feed=feed or MarketFeed();phase=feed.phase(q.code);self.header(self.tr(q.code[:2].upper())+'  '+self.tr({'OPEN':'Trading','CLOSED':'Closed','PRE':'Pre-market','LUNCH':'Lunch','AUCTION':'Auction'}.get(phase,phase)),'',**status)
  price_text='--' if q.price is None else f'{q.price:.3f}'
  price=self.glyph(price_text,21,INK if phase=='OPEN' else MUTED)
  if price.get_width()>99:price=self.glyph(price_text,18,INK if phase=='OPEN' else MUTED)
  price_rect=price.get_rect(midright=(230,38))
  self.surface.blit(price,price_rect)
  name=q.title
  name_width=price_rect.left-17
  while name and self.font(20).size(name)[0]>name_width:
   name=name[:-2]+'…' if len(name)>1 else ''
  title=self.glyph(name,20,INK)
  self.surface.blit(title,title.get_rect(midleft=(8,38)))
  if q.price is not None:self.pill(q.percent,239,27,72,22)
  for i,p in enumerate(['5D','D','W','M','Y']):
   self.box((8+i*38,54,34,17),ACCENT if p==period else PANEL,4);self.text(p,17+i*38,55,10,BG if p==period else MUTED,True)
  daily_fallback=period=='5D' and bars and bars[0].get('resolution')=='daily'
  style=self.tr('Line' if line else 'Candles')
  if daily_fallback:style=self.tr('5 daily bars')+' · '+style
  self.text(style,310,57,10,MUTED,right=True,width=108)
  if phase=='PRE':self.pre(q,9,79,105,159)
  top=87 if phase=='PRE' else 75
  bottom,left,right=125,42,309
  data=bars[-zoom:]
  footer={4:'Back',5:'Zoom +',6:'Style',7:'Zoom -',8:'Period'}
  if not data:
   loading=self.glyph(self.tr('Loading...   U retry'),12,MUTED)
   self.surface.blit(loading,loading.get_rect(center=(160,100)))
   self.footer(footer);return self.surface

  points=[];ticks=[];guides=[]
  plot_width=right-left
  if period=='5D':
   groups=sessions(data)[-5:]
   slot=plot_width/len(groups)
   for i,(date,group) in enumerate(groups):
    start=left+i*slot
    ticks.append((start+slot/2,date[5:10]))
    if i:guides.append(start)
    displayed=group if line else readable_candles(group)
    points.extend((start+(j+.5)*slot/len(displayed),bar) for j,bar in enumerate(displayed))
  else:
   step=plot_width/len(data)
   points=[(left+(i+.5)*step,bar) for i,bar in enumerate(data)]
   ticks=[(points[index][0],label) for index,label in chart_ticks(data,period)]
   guides=[x for x,_ in ticks]

  lo=min(b['low'] for _,b in points)
  hi=max(b['high'] for _,b in points)
  span=max(hi-lo,abs(hi)*.0001,1e-6)
  yy=lambda price:round(bottom-2-(price-lo)/span*(bottom-top-4))
  for value in [lo,(lo+hi)/2,hi]:
   y=yy(value)
   pg.draw.line(self.surface,EDGE,(left,y),(right,y))
   self.text(f'{value:.2f}',39,y-5,9,MUTED,right=True)
  for x in guides:
   pg.draw.line(self.surface,EDGE,(round(x),top),(round(x),bottom))
  if line:
   line_points=[(round(x),yy(b['close'])) for x,b in points]
   if len(line_points)>1:pg.draw.lines(self.surface,ACCENT,False,line_points,2)
   else:pg.draw.circle(self.surface,ACCENT,line_points[0],2)
  else:
   width=max(1,min(9,int(plot_width/len(points)*.62)))
   for x,b in points:
    x=round(x);c=self.market_color(b['close']-b['open'])
    pg.draw.line(self.surface,c,(x,yy(b['low'])),(x,yy(b['high'])))
    body_top,body_bottom=sorted((yy(b['open']),yy(b['close'])))
    pg.draw.rect(self.surface,c,(x-width//2,body_top,width,max(1,body_bottom-body_top)))

  for x,label in ticks:
   glyph=self.axis_label(label)
   xpos=max(left-glyph.get_width()//2,min(314-glyph.get_width(),round(x)-glyph.get_width()//2))
   self.surface.blit(glyph,(xpos,130))
  self.footer(footer)
  return self.surface

 def search(self,query,hits,cursor,cn,candidates,status='',**device):
  self.header('FIND STOCK','',**device);pg.draw.rect(self.surface,BG,(145,0,175,23))
  self.text('TAB',215,5,9,MUTED);self.box((243 if cn else 278,3,30,17),ACCENT,4)
  self.text('CN',248,4,11,BG if cn else MUTED,True);self.text('EN',283,4,11,MUTED if cn else BG,True)
  self.box((7,28,306,26),PANEL,5,EDGE);self.text('> _' if not query else '> '+query+'_',14,31,14,INK,width=286)
  if not query:self.text('Code / name / pinyin',49,33,12,MUTED)
  if hits:
   first=cursor//2*2
   for row,hit in enumerate(hits[first:first+2]):
    y=59+row*33;active=first+row==cursor;self.box((8,y,304,31),PANEL,5,ACCENT if active else None)
    self.text(hit['name'],14,y+1,14,INK,True,width=289);self.text(hit['code'],14,y+18,10,ACCENT if active else MUTED)
   self.text('ENTER add selected stock',12,129,10,MUTED)
  else:
   if candidates:
    for i,word in enumerate(candidates[:3]):
     x=8+i*103;self.box((x,67,98,31),PANEL,5);self.text(str(i+1),x+5,75,10,ACCENT);self.text(word,x+18,72,14,INK,width=77)
   elif status:self.text(status,12,72,12,MUTED,width=295)
   if query and not candidates and status!='Searching...':
    self.box((8,124,150,17),ACCENT,4);self.text('Press ENTER to search',13,125,11,BG)
   else:self.text('Press ENTER to search',12,128,11,MUTED)
  pg.draw.line(self.surface,EDGE,(8,146),(312,146));self.text('ESC back  TAB mode  DEL edit',8,152,10,MUTED);return self.surface
 def menu(self,title,rows,cursor,actions=None,**device):
  self.header(title,'',**device);first=cursor//4*4
  for i,(label,value) in enumerate(rows[first:first+4]):
   y=27+i*26;self.box((8,y,304,24),PANEL,5,ACCENT if first+i==cursor else None)
   self.text(label,14,y+4,12,INK,width=192)
   if label=='Market colors':
    first_word='Red up' if value=='Red up' else 'Green up'
    second_word='Green down' if value=='Red up' else 'Red down'
    chunks=[(self.tr(first_word),UP if value=='Red up' else DOWN),
            (' / ',MUTED),(self.tr(second_word),DOWN if value=='Red up' else UP)]
    images=[self.glyph(text,10,color,True) for text,color in chunks]
    x=303-sum(image.get_width() for image in images)
    for image in images:
     self.surface.blit(image,(x,y+5));x+=image.get_width()
   else:self.text(value,303,y+5,11,ACCENT,right=True,width=99)
  hints={
   'Brightness':'Brightness while active',
   'Screen timeout':'Turn off the screen after being idle',
   'Idle dim':'Dim after 20s idle; activity restores brightness',
   'Power saver':'Fewer updates when markets are closed',
  }
  if rows and (hint:=hints.get(rows[cursor][0])):
   self.text(hint,10,132,9,MUTED,width=300)
  self.footer(actions or {4:'Back',6:'Set',8:'Help'});return self.surface
 def confirmation(self,title,body,**device):
  self.header(title,'',**device);self.box((10,42,300,83),PANEL,9,EDGE)
  self.text(body,20,52,15,INK,True,width=280);self.text('ENTER confirm   ESC cancel',20,93,12,WARN)
  self.footer({4:'Back',6:'OK'});return self.surface
 @lru_cache(maxsize=4)
 def qr(self,url):
  import qrcode
  qr=qrcode.QRCode(border=4,box_size=2);qr.add_data(url);qr.make(fit=True);matrix=qr.get_matrix();size=len(matrix);pixels=pg.Surface((size,size));pixels.fill('#FFFFFF')
  for y,row in enumerate(matrix):
   for x,on in enumerate(row):
    if on:pixels.set_at((x,y),'#08131C')
  unit=max(1,116//size);scaled=pg.transform.scale(pixels,(size*unit,size*unit));canvas=pg.Surface((116,116));canvas.fill('#FFFFFF');canvas.blit(scaled,((116-scaled.get_width())//2,(116-scaled.get_height())//2));return canvas
 def phone(self,url,saved='',**device):
  self.header('PHONE WATCHLIST','',**device)
  if url:
   try:self.surface.blit(self.qr(url),(7,27))
   except ImportError:self.text('QR unavailable',10,72,10,WARN)
  else:self.text('Connect Wi-Fi first',10,72,12,WARN)
  self.text('Scan on phone',128,33,15,INK,True);self.text('Same Wi-Fi required',128,58,11,MUTED)
  self.text(url.replace('http://','').strip('/'),128,80,11,ACCENT,width=185)
  self.text(saved or 'Edit, reorder, then save',128,104,10,MUTED,width=183)
  self.footer({4:'Back'});return self.surface
 def help(self,**device):
  self.header('KEYS / HELP','',**device)
  for i,text in enumerate(['TAB Settings · B Screen','F/X up/down · Z/C left/right · Hold: fast','Home: 1–3 open visible stock','Cards: R calibrate tilt','Chart: U refresh · D delete','Search: TAB CN/EN · 1–3 candidates','Heatmap: U refresh']):self.text(text,9,29+i*16,11,INK if i%2==0 else MUTED)
  self.footer({4:'Back'});return self.surface

 def edit(self,query,**device):
  self.header('EDIT WATCHLIST','',**device);self.box((7,29,306,105),PANEL,7,EDGE)
  tail=query[-135:]
  for i in range(5):self.text(tail[i*27:(i+1)*27],14,35+i*18,11,INK)
  pg.draw.line(self.surface,EDGE,(8,146),(312,146));self.text('ENTER save  DEL edit  ESC cancel',8,152,10,MUTED);return self.surface

 def wifi(self,aps,cursor,status,**device):
  self.header('WI-FI NETWORKS',str(len(aps))+' found',**device)
  first=cursor//4*4
  for row,ap in enumerate(aps[first:first+4]):
   y=28+row*25;self.box((8,y,304,23),PANEL,4,ACCENT if first+row==cursor else None)
   self.text(ap.ssid,14,y+3,12,INK,width=221,localize=False);self.text(('* ' if ap.active else '')+str(ap.signal)+'%',304,y+4,10,ACCENT if ap.active else MUTED,right=True)
  self.text(status,10,131,10,MUTED,width=300)
  self.footer({4:'Back',5:'Scan',6:'Join',8:'Hidden'});return self.surface
 def wifi_input(self,ssid,password,name=False,notice='',**device):
  self.header('HIDDEN WI-FI NAME' if name else 'WI-FI PASSWORD','',**device)
  self.text('Enter network name' if name else ssid,10,31,13,INK,width=300)
  self.box((8,59,304,38),PANEL,6,ACCENT);self.text((ssid if name else '*'*len(password))[-33:]+'_',14,68,13,INK,width=289)
  self.text(notice or 'Blank password: use saved profile',10,111,11,WARN if notice else MUTED,width=300)
  pg.draw.line(self.surface,EDGE,(8,146),(312,146));self.text('ENTER connect   DEL edit   ESC back',8,152,10,MUTED);return self.surface
 def wifi_connecting(self,ssid,**device):
  self.header('CONNECTING WI-FI','',**device);self.text(ssid,10,47,15,INK,True,width=300)
  self.text('Connecting...',10,81,14,MUTED);self.text('ESC back (attempt continues)',10,127,10,MUTED);return self.surface

 def tilt_setup(self,step,**device):
  self.header('CALIBRATE TILT',str(step+1)+'/4',**device)
  instructions=['Hold at a natural angle','Tilt LEFT, then press ENTER','Tilt RIGHT, then press ENTER','Return to center, ENTER to save']
  self.text(instructions[step],12,45,14,INK,True,width=295)
  self.text('Keep each pose still briefly',12,78,12,MUTED)
  self.text('Maps the IMU to card left / right',12,105,11,MUTED)
  self.footer({4:'Back',6:'Next'});return self.surface
