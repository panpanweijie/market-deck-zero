#!/usr/bin/env python3
"""Read-only Zero compatibility probe. No credentials, config writes or register writes."""
import importlib.util,json,os,platform,struct,sys,shutil,subprocess
from pathlib import Path

def read(p):
 try:return Path(p).read_text(encoding='utf-8').strip()
 except (OSError,UnicodeError):return None

def probe():
 result={'architecture':platform.machine(),'kernel':platform.release(),'python':platform.python_version(),'uid':os.getuid(),'groups':os.getgroups(),'session':{k:os.environ.get(k) for k in ('DISPLAY','WAYLAND_DISPLAY','XDG_RUNTIME_DIR')},'modules':{m:bool(importlib.util.find_spec(m)) for m in ('pygame','evdev','qrcode')},'nmcli':shutil.which('nmcli'),'framebuffers':[],'keyboards':[],'backlights':[],'power_supplies':[],'iio':[]}
 for path in sorted(Path('/dev').glob('fb[0-9]*')):
  entry={'path':str(path),'readable':os.access(path,os.R_OK),'writable':os.access(path,os.W_OK)}
  try:
   import fcntl
   with path.open('rb',buffering=0) as f:
    var=bytearray(160);fix=bytearray(80);fcntl.ioctl(f.fileno(),0x4600,var);fcntl.ioctl(f.fileno(),0x4602,fix)
    vals=struct.unpack_from('8I',var);entry.update(width=vals[0],height=vals[1],bits_per_pixel=vals[6],stride=struct.unpack_from('I',fix,48)[0])
  except OSError as e:entry['error']=str(e)
  result['framebuffers'].append(entry)
 for path in sorted(Path('/sys/class/input').glob('event*')):
  device=Path('/dev/input')/path.name;result['keyboards'].append({'device':str(device),'name':read(path/'device/name'),'readable':os.access(device,os.R_OK)})
 for path in Path('/sys/class/backlight').glob('*'):
  result['backlights'].append({'path':str(path),'brightness':read(path/'brightness'),'maximum':read(path/'max_brightness'),'writable':os.access(path/'brightness',os.W_OK)})
 for path in Path('/sys/class/power_supply').glob('*'):
  result['power_supplies'].append({'path':str(path),**{k:read(path/k) for k in ('type','present','capacity','status')}})
 for path in Path('/sys/bus/iio/devices').glob('iio:device*'):
  result['iio'].append({'path':str(path),'name':read(path/'name'),**{k:read(path/k) for k in ('in_accel_scale','in_accel_x_raw','in_accel_y_raw','in_accel_z_raw','in_accel_mount_matrix')}})
 if shutil.which('dpkg-query'):
  r=subprocess.run(['dpkg-query','-W','-f=${Package} ${Version}\n','python3-pygame','python3-evdev','python3-qrcode','network-manager','fonts-noto-cjk'],text=True,capture_output=True,timeout=10);result['packages']=r.stdout.strip().splitlines()
 return result
if __name__=='__main__':print(json.dumps(probe(),ensure_ascii=False,indent=2))
