import unittest,math
from pocket_market.hardware import HeatmapTilt,Motion
class MotionTest(unittest.TestCase):
 def test_flat_freezes_selection(self):
  m=Motion();p=3.1
  for _ in range(90):p=m.update((.01,.03,9.8),p,1/30)
  self.assertEqual(p,3);self.assertTrue(m.locked)
 def test_reverse_changes_direction(self):
  m=Motion();p=5.;m.update((0,3,8),p,.03)
  p1=m.update((3,3,8),p,.03)
  for _ in range(20):p1=m.update((3,3,8),p1,.03)
  p2=m.update((-3,3,8),p1,.03)
  self.assertLess(p2,p1)
 def test_vertical_does_not_drift(self):
  m=Motion();p=2.8
  for _ in range(100):p=m.update((.02,9.8,.1),p,.03)
  self.assertEqual(p,3)
 def test_handheld_jitter_stays_centered(self):
  m=Motion();m.update((0,3,9),2.4,.03)
  p=2.4
  for x in (.8,-.8)*30:p=m.update((x,3,9),p,.03)
  self.assertEqual(p,2)
 def test_tilt_speed_is_capped_and_neutral_snaps(self):
  m=Motion();p=m.update((0,3,9),2,.03)
  for _ in range(30):p=m.update((7,3,6),p,1/30)
  self.assertGreater(p,3)
  self.assertLessEqual(p,4.6)
  self.assertEqual(m.update((0,3,9),p,.03),math.floor(p+.5))
 def test_shallow_tilt_is_slower_than_steep_tilt(self):
  def travel(angle):
   m=Motion()
   position=m.update((0,2,9.6),0,.03)
   angle=math.radians(angle)
   for _ in range(30):
    position=m.update((9.8*math.sin(angle),2,9.6*math.cos(angle)),position,1/30)
   return position
  self.assertGreater(travel(11),0)
  self.assertGreater(travel(30),3*travel(11))

class HeatmapTiltTest(unittest.TestCase):
 dt=1/30

 def gravity(self,roll=0,pitch=0,grip=55):
  roll=math.radians(roll)
  pitch=math.radians(grip+pitch)
  return (math.sin(roll),math.cos(roll)*math.sin(pitch),math.cos(roll)*math.cos(pitch))

 def moves(self,motion,sample,frames):
  return [move for _ in range(frames) if (move:=motion.update(sample,self.dt)) is not None]

 def test_light_motion_continues_in_four_directions_from_natural_grip(self):
  for roll,pitch,direction in [(5,0,(1,0)),(-5,0,(-1,0)),(0,-6,(0,1)),(0,6,(0,-1))]:
   with self.subTest(direction=direction):
    motion=HeatmapTilt()
    self.assertIsNone(motion.update(self.gravity(),self.dt))
    moves=self.moves(motion,self.gravity(roll,pitch),65)
    self.assertGreaterEqual(len(moves),2)
    self.assertTrue(all(move==direction for move in moves))

 def test_steeper_tilt_moves_faster_and_returning_to_grip_stops(self):
  def travel(angle):
   motion=HeatmapTilt()
   self.assertIsNone(motion.update(self.gravity(),self.dt))
   moves=self.moves(motion,self.gravity(angle),90)
   self.assertEqual(self.moves(motion,self.gravity(1,-1),30),[])
   return len(moves)
  self.assertGreater(travel(16),travel(5)*2)

 def test_direction_changes_without_rearming(self):
  motion=HeatmapTilt()
  motion.update(self.gravity(),self.dt)
  self.assertEqual(self.moves(motion,self.gravity(13),6),[(1,0)])
  self.assertEqual(self.moves(motion,self.gravity(-13),6),[(-1,0)])
  self.assertEqual(self.moves(motion,self.gravity(pitch=-14),6),[(0,1)])

 def test_small_pitch_crosses_upright_without_reversing(self):
  motion=HeatmapTilt()
  self.assertIsNone(motion.update(self.gravity(grip=87),self.dt))
  moves=self.moves(motion,self.gravity(grip=93),18)
  self.assertTrue(moves)
  self.assertTrue(all(move==(0,-1) for move in moves))

if __name__=='__main__':unittest.main()
