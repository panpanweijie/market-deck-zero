import tempfile,unittest
from pathlib import Path
from pocket_market.hardware import Hardware,calibrate_tilt,Motion
class HardwareTest(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
 def tearDown(self):self.tmp.cleanup()
 def put(self,path,text):p=self.root/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(str(text));return p
 def test_zero_backlight_restores_original(self):
  p=self.put('class/backlight/backlight/brightness',190);self.put('class/backlight/backlight/max_brightness',255)
  h=Hardware(self.root);self.assertTrue(h.light(20));self.assertEqual(p.read_text(),'51');h.light(0);self.assertEqual(p.read_text(),'0');h.restore();self.assertEqual(p.read_text(),'190')
 def test_prefers_bq_battery_and_charging(self):
  self.put('class/power_supply/other/type','Battery');self.put('class/power_supply/other/capacity',99)
  self.put('class/power_supply/bq27220/type','Battery');self.put('class/power_supply/bq27220/capacity',67);self.put('class/power_supply/bq27220/present',1);self.put('class/power_supply/bq27220/status','Charging')
  self.put('class/net/wlan0/operstate','up');h=Hardware(self.root);self.assertEqual(h.status(),(True,67));self.assertTrue(h.charging)
 def test_absent_battery_is_unknown(self):
  self.put('class/power_supply/usb/type','USB');self.put('class/power_supply/usb/capacity',100);h=Hardware(self.root);self.assertEqual(h.status(),(False,None))
 def test_iio_scale_offset_and_mount(self):
  base='bus/iio/devices/iio:device0/'
  for a,n in zip('xyz',[1,2,3]):self.put(base+'in_accel_'+a+'_raw',n)
  self.put(base+'in_accel_scale',2);self.put(base+'in_accel_offset',1);self.put(base+'in_accel_mount_matrix','0,1,0; -1,0,0; 0,0,1')
  h=Hardware(self.root);self.assertEqual(h.acceleration(),(6.,-4.,8.))
 def test_official_bmi270_screen_mapping(self):
  base='bus/iio/devices/iio:device0/'
  for a,n in zip('xyz',[1,2,3]):self.put(base+'in_accel_'+a+'_raw',n)
  self.put(base+'name','bmi270');h=Hardware(self.root);self.assertEqual(h.acceleration(),(2.,-1.,3.))
 def test_axis_and_direction_calibration(self):
  self.assertEqual(calibrate_tilt((0,0,9.8),(0,3,8),(0,-3,8)),(1,-1));self.assertEqual(calibrate_tilt((0,0,9.8),(-3,0,8),(3,0,8)),(0,1))
  with self.assertRaises(ValueError):calibrate_tilt((0,0,9.8),(0,0,9.8),(0,0,9.8))
 def test_axis_mapping_reverses(self):
  m=Motion();m.configure(1,-1);m.update((3,0,8),4,.03);self.assertGreater(m.update((3,-3,8),4,.03),4)
if __name__=='__main__':unittest.main()
