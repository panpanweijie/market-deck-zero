"""Native framebuffer+evdev for launcher sessions; SDL window for desktop/Wayland."""
from pathlib import Path
import os,struct,mmap,select,time
from .view import pg
class Display:
 def __init__(self,scale=1,headless=False,backend='auto'):
  self.fb=None;self.memory=None;self.inputs=[];self.shift=set();self.held={};self.framebuffer=False
  fbpath=os.environ.get('APPLAUNCH_LINUX_FBDEV_DEVICE','/dev/fb0')
  # Zero's built-in LCD belongs to fbdev even when a Wayland socket exists
  # for an external display. Prefer the verified LCD instead of opening elsewhere.
  virtual=Path('/sys/class/graphics')/Path(fbpath).name/'virtual_size'
  try:size=virtual.read_text().strip().replace(' ','')
  except OSError:size=''
  known_lcd=Path('/proc/cardputerzero_hw_id').exists() or size in ('320,170','170,320') or bool(os.environ.get('APPLAUNCH_LINUX_FBDEV_DEVICE'))
  native=backend=='fb' or (backend=='auto' and not headless and Path(fbpath).exists() and (known_lcd or (not os.environ.get('WAYLAND_DISPLAY') and not os.environ.get('DISPLAY'))))
  if native:
   os.environ['SDL_VIDEODRIVER']='dummy';self.open_fb(fbpath);self.open_inputs()
  elif headless:os.environ['SDL_VIDEODRIVER']='dummy'
  pg.display.init();pg.font.init();self.window=pg.display.set_mode((320*scale,170*scale),pg.RESIZABLE if scale>1 else 0)
  pg.display.set_caption('Pocket Market Zero');pg.key.set_repeat(350,90);pg.key.start_text_input()
 def open_fb(self,path):
  import fcntl
  self.fb=open(path,'r+b',buffering=0);var=bytearray(160);fix=bytearray(80);fcntl.ioctl(self.fb,0x4600,var);fcntl.ioctl(self.fb,0x4602,fix)
  self.w,self.h,_,_,self.xoff,self.yoff,self.bpp=struct.unpack_from('7I',var)
  self.stride=struct.unpack_from('I',fix,48)[0];length=struct.unpack_from('I',fix,24)[0]
  if (self.w,self.h) not in ((320,170),(170,320)) or self.bpp not in (16,32):raise RuntimeError(f'Unsupported framebuffer {self.w}x{self.h}/{self.bpp}; no system changes made')
  self.masks=[]
  for offset in (32,44,56):
   bit,count,_=struct.unpack_from('3I',var,offset);self.masks.append(((1<<count)-1)<<bit)
  self.masks.append(0)
  required=(self.h+self.yoff-1)*self.stride+(self.xoff+self.w)*(self.bpp//8)
  if length<required:raise RuntimeError('Framebuffer memory is smaller than its visible geometry')
  self.memory=mmap.mmap(self.fb.fileno(),length,access=mmap.ACCESS_WRITE);self.framebuffer=True
 def open_inputs(self):
  from evdev import InputDevice,list_devices,ecodes
  for p in list_devices():
   try:
    dev=InputDevice(p)
    if ecodes.KEY_ENTER in dev.capabilities().get(ecodes.EV_KEY,[]):self.inputs.append(dev)
    else:dev.close()
   except PermissionError:continue
  if not self.inputs:raise RuntimeError('Keyboard is inaccessible. Check video/input group permissions; do not run the app as root.')
 def events(self):
  events=list(pg.event.get())
  if not self.framebuffer:return events
  from evdev import ecodes
  ready,_,_=select.select(self.inputs,[],[],0)
  special={'KEY_ESC':pg.K_ESCAPE,'KEY_ENTER':pg.K_RETURN,'KEY_BACKSPACE':pg.K_BACKSPACE,'KEY_DELETE':pg.K_DELETE,'KEY_TAB':pg.K_TAB,'KEY_SPACE':pg.K_SPACE,'KEY_UP':pg.K_UP,'KEY_DOWN':pg.K_DOWN,'KEY_LEFT':pg.K_LEFT,'KEY_RIGHT':pg.K_RIGHT}
  special.update({f'KEY_F{i}':getattr(pg,f'K_F{i}') for i in range(1,13)})
  punctuation={'KEY_MINUS':('-','_'),'KEY_EQUAL':('=','+'),'KEY_COMMA':(',','<'),'KEY_DOT':('.','>'),'KEY_SLASH':('/','?'),'KEY_SEMICOLON':(';',':'),'KEY_APOSTROPHE':("'",'"'),'KEY_LEFTBRACE':('[','{'),'KEY_RIGHTBRACE':(']','}'),'KEY_BACKSLASH':('\\','|'),'KEY_GRAVE':('`','~')}
  def emit(name,repeated=False,release=False):
   if name in special:key=special[name];text=' ' if name=='KEY_SPACE' else ''
   elif name in punctuation:text=punctuation[name][bool(self.shift)];key=ord(punctuation[name][0])
   elif name.startswith('KEY_') and len(name)==5:
    ch=name[-1];key=ord(ch.lower());text=ch.upper() if self.shift else ch.lower()
    if ch.isdigit() and self.shift:text=')!@#$%^&*('[int(ch)]
   else:return
   events.append(pg.event.Event(pg.KEYUP if release else pg.KEYDOWN,{'key':key,'unicode':text,'repeat':repeated,'mod':pg.KMOD_SHIFT if self.shift else 0}))
   if text and not release:events.append(pg.event.Event(pg.TEXTINPUT,{'text':text}))
  now=time.monotonic()
  for dev in ready:
   for e in dev.read():
    if e.type!=ecodes.EV_KEY:continue
    name=ecodes.KEY.get(e.code,'');name=name[0] if isinstance(name,list) else name
    if name in ('KEY_LEFTSHIFT','KEY_RIGHTSHIFT'):
     self.shift.add(name) if e.value else self.shift.discard(name);continue
    if e.value==0:self.held.pop(name,None);emit(name,release=True)
    elif e.value==1:self.held[name]=[now,now+.35];emit(name)
    # Ignore driver repeats; app repeat ramp is consistent on every OS.
  for name,state in self.held.items():
   if name=='KEY_ESC':continue
   if now>=state[1]:emit(name,repeated=True);state[1]=now+(.045 if now-state[0]>1.5 else .09)
  return events
 def present(self,surface):
  if not self.framebuffer:self.window.blit(pg.transform.scale(surface,self.window.get_size()),(0,0));pg.display.flip();return
  native=pg.transform.rotate(surface,-90) if self.w==170 else surface
  packed=pg.Surface((self.w,self.h),depth=self.bpp,masks=tuple(self.masks));packed.blit(native,(0,0));raw=packed.get_buffer().raw;pitch=packed.get_pitch();width=self.w*self.bpp//8
  for y in range(self.h):
   pos=(y+self.yoff)*self.stride+self.xoff*self.bpp//8;self.memory[pos:pos+width]=raw[y*pitch:y*pitch+width]
 def close(self):
  for dev in self.inputs:dev.close()
  if self.memory:self.memory.close()
  if self.fb:self.fb.close()
