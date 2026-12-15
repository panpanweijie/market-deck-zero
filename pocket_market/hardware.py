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
  boost=max(0.,(amount-.55)/.45)
  speed=math.copysign(2.6*amount**1.55+.8*boost**2,offset)
  self.filtered=smooth_tilt_velocity(self.filtered,speed,amount,dt,starting)
  return position+self.filtered*dt
 def reset(self,position=0):
  self.center=0;self.ready=False;self.filtered=0;self.locked=True


class HeatmapTilt:
 """Four-way grid navigation relative to the user's resting grip."""
 def __init__(self):
  self.reset()
 def reset(self):
  self.axes=None
  self.flat_grip=False
  self.level_time=0.
  self.stop()
 def stop(self):
  self.direction=None
  self.candidate=None
  self.pending=0.
  self.peak=0.
  self.last_forward=0.
  self.repeat_in=0.
  self.withdrawing=False
  self.returning=False
  self.neutral_time=0.
  self.rest_candidate=None
  self.leveling=False
 @property
 def driving(self):
  return self.direction is not None and not self.withdrawing and self.last_forward>=1.05
 def calibrate(self,gravity):
  x,y,z=gravity
  self.flat_grip=abs(z)>=.94
  yz=math.hypot(y,z)
  if yz<1e-6:
   self.axes=((0.,0.,-math.copysign(1.,x)),(0.,-1.,0.))
  else:
   # Both screen directions lie on the plane perpendicular to resting
   # gravity. This keeps a slightly tilted grip from mixing the two axes.
   y_sign=-1 if self.flat_grip and z<0 else 1
   self.axes=((yz,-x*y/yz,-x*z/yz),(0.,-y_sign*z/yz,y_sign*y/yz))
 def update(self,accel,dt,axis=0,sign=1):
  norm=math.hypot(*accel) if accel is not None else 0.
  if not math.isfinite(norm) or norm<1e-6:
   self.reset();return None
  x=accel[axis]*sign/norm
  y=accel[1-axis]*sign*(1 if axis==0 else -1)/norm
  z=accel[2]/norm
  gravity=(x,y,z)
  sample_time=min(dt,.04)
  if self.axes is not None and not self.flat_grip and math.hypot(x,y)<.034:
   self.level_time+=sample_time
   if self.level_time<.12:
    if not self.returning:
     self.stop()
     self.returning=True
    self.leveling=True
    return None
   self.stop()
   self.axes=None
  else:self.level_time=0.
  if self.axes is None:
   self.calibrate(gravity)
   return None
  thresholds=(2.,1.7) if self.flat_grip else (3.,3.)
  channels=[]
  for direction,threshold in zip(self.axes,thresholds):
   projection=math.fsum(a*b for a,b in zip(gravity,direction))
   angle=math.degrees(math.asin(max(-1.,min(1.,projection))))
   channels.append(angle/threshold)
  roll,pitch=channels
  strength=max(abs(roll),abs(pitch))
  direction=(1 if roll>0 else -1,0) if abs(roll)>=abs(pitch) else (0,1 if pitch>0 else -1)
  if self.returning:
   # Wait for a resting grip or a clearly held new tilt. A moderate
   # rebound must not start navigation in another direction.
   if strength<=1.18:
    if self.rest_candidate is None or math.dist((roll,pitch),self.rest_candidate)>.20:
     self.rest_candidate=(roll,pitch)
     self.neutral_time=0.
    self.neutral_time+=sample_time
    if strength<=.90 and self.neutral_time>=.12:
     self.stop()
    elif self.neutral_time>=.24:
     self.calibrate(gravity)
     self.stop()
   else:
    self.rest_candidate=None
    self.neutral_time=0.
   # A device settling onto a surface can still be far from its old grip.
   if self.leveling and math.hypot(x,y)>.10:self.leveling=False
   if strength>=2.25 and not self.leveling:
    return self.confirm_direction(direction,strength,sample_time,.22)
   self.candidate=None
   self.pending=0.
   return None

  if self.direction:
   dx,dy=self.direction
   forward=roll*dx+pitch*dy
   self.withdrawing=forward<self.last_forward-.14
   self.last_forward=forward
   self.peak=max(self.peak,forward)
   if forward<=.82 or (forward<=1.20 and self.peak-forward>=.45):
    self.stop()
    self.returning=True
    return None
   if forward<1.05 or self.withdrawing:
    self.repeat_in=max(self.repeat_in,.28)
    return None
   self.repeat_in-=dt
   if self.repeat_in>0:return None
   # Emit a single step and start a fresh interval. A slow frame cannot
   # accumulate a backlog of moves.
   amount=min(1.,max(0.,(forward-1.)/4))
   self.repeat_in=.62-.34*amount
   return self.direction

  if strength<1.:
   self.candidate=None;self.pending=0.
   return None
  return self.confirm_direction(direction,strength,sample_time,.045)

 def confirm_direction(self,direction,strength,sample_time,delay):
  if direction!=self.candidate:
   self.candidate=direction;self.pending=0.
  self.pending+=sample_time
  if self.pending<delay:return None
  self.stop()
  self.direction=direction
  self.peak=self.last_forward=strength
  self.repeat_in=.42
  return self.direction


def calibrate_tilt(neutral,left,right):
 """Infer horizontal sensor axis/sign from intentional opposite tilts."""
 if not all(len(v)==3 and all(map(math.isfinite,v)) for v in (neutral,left,right)):raise ValueError('Invalid samples')
 magnitude=math.sqrt(sum(v*v for v in neutral))
 if magnitude<1e-6:raise ValueError('No gravity sample')
 axis=max((0,1),key=lambda a:abs(right[a]-left[a]))
 l=left[axis]-neutral[axis];r=right[axis]-neutral[axis]
 if l*r>=0 or min(abs(l),abs(r))<magnitude*.04:raise ValueError('Tilt more clearly left and right')
 return axis,1 if r>0 else -1
