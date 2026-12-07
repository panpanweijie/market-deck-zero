import os,tempfile,unittest,struct,types
os.environ['SDL_VIDEODRIVER']='dummy'
from unittest.mock import patch
from pathlib import Path
from pocket_market.display import Display,pg
class DisplayTest(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.d=Display(headless=True,backend='sdl')
 def tearDown(self):self.d.close();pg.quit();self.tmp.cleanup()
 def fb(self,w,h,bpp=16,stride=None):
  stride=stride or w*bpp//8;size=stride*h;p=Path(self.tmp.name)/'fb';p.write_bytes(bytes(size))
  def ioctl(fd,op,buf):
   if op==0x4600:
    struct.pack_into('8I',buf,0,w,h,w,h,0,0,bpp,0)
    for pos,offset,bits in ((32,11 if bpp==16 else 16,5 if bpp==16 else 8),(44,5 if bpp==16 else 8,6 if bpp==16 else 8),(56,0,5 if bpp==16 else 8)):struct.pack_into('3I',buf,pos,offset,bits,0)
   else:struct.pack_into('I',buf,24,size);struct.pack_into('I',buf,48,stride)
  with patch('fcntl.ioctl',ioctl):self.d.open_fb(str(p))
  return p
 def test_rgb565_stride(self):
  p=self.fb(320,170,stride=648);s=pg.Surface((320,170));s.fill('#FF0000');self.d.present(s);data=p.read_bytes();self.assertEqual(data[:2],b'\x00\xf8');self.assertEqual(data[640:648],b'\0'*8);self.assertEqual(data[648:650],b'\x00\xf8')
 def test_portrait_rotation(self):
  p=self.fb(170,320);s=pg.Surface((320,170));s.fill('#0000FF');self.d.present(s);self.assertEqual(p.read_bytes()[:2],b'\x1f\x00')
 def test_32bit_display(self):
  p=self.fb(320,170,32);s=pg.Surface((320,170));s.fill('#00FF00');self.d.present(s);self.assertEqual(p.read_bytes()[:4],b'\x00\xff\x00\x00')
 def test_function_key_and_unicode_events(self):
  e=types.SimpleNamespace(type=1,code=63,value=1)
  class Dev:
   def read(self):return [e]
   def close(self):pass
  dev=Dev();self.d.framebuffer=True;self.d.inputs=[dev]
  fake=types.SimpleNamespace(ecodes=types.SimpleNamespace(EV_KEY=1,KEY={63:'KEY_F5'}))
  with patch.dict('sys.modules',{'evdev':fake}),patch('select.select',return_value=([dev],[],[])):
   events=self.d.events()
  self.assertTrue(any(event.type==pg.KEYDOWN and event.key==pg.K_F5 for event in events))
 def test_display_leaves_escape_hold_to_app(self):
  self.d.framebuffer=True;self.d.inputs=[];self.d.held={'KEY_ESC':[10.,10.35]}
  fake=types.SimpleNamespace(ecodes=types.SimpleNamespace(EV_KEY=1,KEY={}))
  with patch.dict('sys.modules',{'evdev':fake}),patch('select.select',return_value=([],[],[])),patch('pocket_market.display.time.monotonic',return_value=12.):
   events=self.d.events()
  self.assertFalse(any(event.type in (pg.KEYDOWN,pg.KEYUP,pg.USEREVENT) for event in events))
if __name__=='__main__':unittest.main()
