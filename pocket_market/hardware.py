"""Zero's documented sysfs backlight/BQ battery interfaces; optional standard IIO IMU.
No guessed register writes, no root escalation, no battery calibration commands.
"""
from pathlib import Path
import math,os,time
class Hardware:
 def __init__(self,sysroot='/sys'):
  self.sysroot=Path(sysroot);self.backlight=None;self.original=None;self.imu=None
  choices=sorted((self.sysroot/'class/backlight').glob('*/brightness'),key=lambda p:p.parent.name!='backlight')
  for p in choices:
   if not os.access(p,os.W_OK):continue
   try:self.original=p.read_text(encoding='utf-8');int(self.original);self.backlight=p;break
   except (OSError,ValueError):continue
  for p in sorted((self.sysroot/'bus/iio/devices').glob('iio:device*'),key=lambda p:('bmi270' not in (p/'name').read_text(encoding='utf-8').lower()) if (p/'name').exists() and os.access(p/'name',os.R_OK) else True):
   if all(os.access(p/f'in_accel_{axis}_raw',os.R_OK) for axis in 'xyz'):self.imu=p;break
  self.network=False;self.sampled=-99;self.battery=None;self.charging=False
 def status(self):
  now=time.monotonic()
  if now-self.sampled>=5:
   self.sampled=now;self.network=False;self.battery=None;self.charging=False
   for p in (self.sysroot/'class/net').glob('*'):
    if p.name=='lo':continue
    try:
     if (p/'operstate').read_text(encoding='utf-8').strip()=='up':self.network=True
    except OSError:continue
   supplies=sorted((self.sysroot/'class/power_supply').glob('*'),key=lambda p:not p.name.startswith(('bq27','bq27220')))
   for p in supplies:
    try:
     if (p/'type').read_text(encoding='utf-8').strip().lower()!='battery':continue
     if (p/'present').exists() and (p/'present').read_text(encoding='utf-8').strip()=='0':continue
     level=int((p/'capacity').read_text(encoding='utf-8'))
     if not 0<=level<=100:continue
     self.battery=level;state=(p/'status').read_text(encoding='utf-8').strip() if (p/'status').exists() else ''
     self.charging=state=='Charging';break
    except (ValueError,OSError):continue
  return bool(self.network),self.battery
 def light(self,percent):
  if not self.backlight:return False
  try:
   maximum=int((self.backlight.parent/'max_brightness').read_text(encoding='utf-8'))
   if maximum<1:return False
   self.backlight.write_text(str(round(maximum*max(0,min(100,percent))/100)));return True
  except (OSError,ValueError):return False
 def restore(self):
  if self.backlight and self.original is not None:
   try:self.backlight.write_text(self.original)
   except OSError:pass
 def acceleration(self):
  if not self.imu:return None
  try:
   global_scale=self.imu/'in_accel_scale';global_offset=self.imu/'in_accel_offset'
   base=float(global_scale.read_text(encoding='utf-8')) if global_scale.exists() else 1
   offset=float(global_offset.read_text(encoding='utf-8')) if global_offset.exists() else 0
   values=[]
   for axis in 'xyz':
    scale_file=self.imu/f'in_accel_{axis}_scale';offset_file=self.imu/f'in_accel_{axis}_offset'
    scale=float(scale_file.read_text(encoding='utf-8')) if scale_file.exists() else base
    adjust=float(offset_file.read_text(encoding='utf-8')) if offset_file.exists() else offset
    values.append((float((self.imu/f'in_accel_{axis}_raw').read_text(encoding='utf-8'))+adjust)*scale)
   mount=self.imu/'in_accel_mount_matrix'
   if mount.exists():
    numbers=[float(x.strip()) for x in mount.read_text(encoding='utf-8').replace(';',',').split(',') if x.strip()]
    if len(numbers)==9:values=[sum(numbers[row*3+c]*values[c] for c in range(3)) for row in range(3)]
   # Official Compass maps BMI270 sensor coordinates to the Zero screen: y, -x, z.
   if (self.imu/'name').exists() and 'bmi270' in (self.imu/'name').read_text(encoding='utf-8').lower():values=[values[1],-values[0],values[2]]
   return tuple(values) if all(map(math.isfinite,values)) else None
  except (OSError,ValueError):return None

def smooth_tilt_velocity(velocity,target,amount,dt,starting):
 if target*velocity<0:velocity=0.
 if starting and amount>=.45:velocity=target*.32
 response=.043 if amount>=.45 else .08
 return velocity+(target-velocity)*(1-math.exp(-dt/response))


class Motion:
 """Gravity-relative roll, immediate reverse, no flat/vertical resting drift."""
 def __init__(self):
  self.axis=0;self.sign=1;self.reset()
 def configure(self,axis=0,sign=1):
  self.axis=axis if axis in (0,1) else 0;self.sign=-1 if sign<0 else 1;self.reset()
 def update(self,accel,position,dt):
  if accel is None:
   self.reset(position)
   return math.floor(position+.5)
  x=accel[self.axis]*self.sign;y=accel[1-self.axis];z=accel[2]
  norm=math.sqrt(x*x+y*y+z*z)
  if not math.isfinite(norm) or norm<1e-6:return position
  # Lateral angle remains well-behaved even when the screen is nearly upright.
  roll=math.atan2(x,math.hypot(y,z))
  if not self.ready:
   self.center=roll;self.ready=True
  offset=roll-self.center
  flat=abs(z)/norm>.94 and abs(x)/norm<.09
  upright=abs(y)/norm>.96 and abs(x)/norm<.08
  if flat or upright:
   self.center=roll;offset=0
  # Hysteresis keeps small handheld tilts from breaking the center lock.
  threshold=math.radians(9 if self.locked else 5)
  if abs(offset)<=threshold:
   self.locked=True;self.filtered=0
   return math.floor(position+.5)
  starting=self.locked
  self.locked=False
  amount=max(0.,min(1.,(math.degrees(abs(offset))-5)/31))
  speed=math.copysign(2.6*amount**1.55,offset)
  self.filtered=smooth_tilt_velocity(self.filtered,speed,amount,dt,starting)
  return position+self.filtered*dt
 def reset(self,position=0):
  self.center=0;self.ready=False;self.filtered=0;self.locked=True


class HeatmapTilt:
 """Use continuous tilt speed to cross one grid cell at a time."""
 def __init__(self):
  self.reset()
 def reset(self):
  self.center=None
  self.stop()
 def stop(self):
  self.direction=None
  self.velocity=0.
  self.travel=0.
 def update(self,accel,dt,axis=0,sign=1):
  if accel is None or math.hypot(*accel)<1e-6:
   self.reset();return None
  x=accel[axis]*sign
  y=accel[1-axis]*sign*(1 if axis==0 else -1)
  z=accel[2]
  angles=(math.atan2(x,math.hypot(y,z)),-math.atan2(y,z))
  if self.center is None:self.center=angles;return None
  roll,pitch=(math.degrees(math.remainder(angle-center,math.tau))/threshold
              for angle,center,threshold in zip(angles,self.center,(3.,3.5)))
  if max(abs(roll),abs(pitch))<(.60 if self.direction else 1.):
   self.stop()
   return None
  direction=(1 if roll>0 else -1,0) if abs(roll)>=abs(pitch) else (0,1 if pitch>0 else -1)
  if self.direction and direction!=self.direction:
   dx,dy=self.direction
   if roll*dx+pitch*dy>0 and abs(abs(roll)-abs(pitch))<.25:
    direction=self.direction
  starting=direction!=self.direction
  if starting:
   self.direction=direction
   self.velocity=0.
   # The first step is nearer, as when a card begins moving from the center.
   self.travel=.70
  dx,dy=direction
  strength=roll*dx+pitch*dy
  amount=min(1.,max(0.,(strength-.60)/4))
  speed=.80+2.9*amount**1.55
  self.velocity=smooth_tilt_velocity(self.velocity,speed,amount,dt,starting)
  self.travel+=self.velocity*dt
  if self.travel<1:return None
  self.travel-=1
  return direction



def calibrate_tilt(neutral,left,right):
 """Infer horizontal sensor axis/sign from intentional opposite tilts."""
 if not all(len(v)==3 and all(map(math.isfinite,v)) for v in (neutral,left,right)):raise ValueError('Invalid samples')
 magnitude=math.sqrt(sum(v*v for v in neutral))
 if magnitude<1e-6:raise ValueError('No gravity sample')
 axis=max((0,1),key=lambda a:abs(right[a]-left[a]))
 l=left[axis]-neutral[axis];r=right[axis]-neutral[axis]
 if l*r>=0 or min(abs(l),abs(r))<magnitude*.04:raise ValueError('Tilt more clearly left and right')
 return axis,1 if r>0 else -1
