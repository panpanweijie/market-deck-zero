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
  self.assertGreater(p,5)
  self.assertLessEqual(p,5.4)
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

 def test_flat_light_tilt_moves_within_two_samples_and_stops_at_level(self):
  directions=[(2.6,0,(1,0)),(-2.6,0,(-1,0)),(0,1.9,(0,-1)),(0,-1.9,(0,1))]
  for roll,pitch,direction in directions:
   with self.subTest(direction=direction):
    motion=HeatmapTilt()
    self.assertEqual(self.moves(motion,self.gravity(grip=0),1),[])
    self.assertEqual(self.moves(motion,self.gravity(roll,pitch,grip=0),2),[direction])
    self.assertEqual(self.moves(motion,self.gravity(roll,pitch,grip=0),12),[])
    self.assertEqual(self.moves(motion,self.gravity(grip=0),8),[])

 def test_boosted_pitch_does_not_lower_the_horizontal_threshold(self):
  motion=HeatmapTilt()
  self.assertEqual(self.moves(motion,self.gravity(grip=0),1),[])
  self.assertEqual(self.moves(motion,self.gravity(roll=1.9,grip=0),8),[])
  self.assertEqual(self.moves(motion,self.gravity(pitch=1.9,grip=0),2),[(0,-1)])

 def test_handheld_pitch_responds_at_a_smaller_angle(self):
  motion=HeatmapTilt()
  self.assertEqual(self.moves(motion,self.gravity(),1),[])
  self.assertEqual(self.moves(motion,self.gravity(pitch=3.25),2),[(0,-1)])

 def test_flat_mode_ignores_single_sample_and_references_the_resting_surface(self):
  motion=HeatmapTilt()
  rest=self.gravity(.8,-.7,grip=0)
  self.assertEqual(self.moves(motion,rest,1),[])
  self.assertEqual(self.moves(motion,self.gravity(6,0,grip=0),1),[])
  self.assertEqual(self.moves(motion,rest,6),[])
  self.assertEqual(self.moves(motion,self.gravity(3.4,-.7,grip=0),2),[(1,0)])

 def test_placing_a_handheld_device_flat_rebases_the_controls(self):
  motion=HeatmapTilt()
  self.assertEqual(self.moves(motion,self.gravity(grip=55),1),[])
  self.assertEqual(self.moves(motion,self.gravity(grip=0),1),[])
  self.assertEqual(self.moves(motion,self.gravity(grip=4),8),[])
  self.assertEqual(self.moves(motion,self.gravity(grip=0),6),[])
  self.assertEqual(self.moves(motion,self.gravity(pitch=-2.8,grip=0),2),[(0,1)])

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
  self.assertGreaterEqual(travel(16),travel(5)+3)

 def test_brief_return_swing_does_not_reverse_a_downward_move(self):
  motion=HeatmapTilt()
  def pose(roll,pitch):return self.gravity(roll+2,pitch,grip=8)
  self.assertEqual(self.moves(motion,pose(0,0),1),[])
  self.assertEqual(self.moves(motion,pose(0,-3.8),5),[(0,1)])
  self.assertEqual(self.moves(motion,pose(0,-1.3),1),[])
  self.assertEqual(self.moves(motion,pose(0,2.35),4),[])
  self.assertEqual(self.moves(motion,pose(.4,.5),7),[])
  self.assertEqual(self.moves(motion,pose(0,2.4),2),[(0,-1)])

 def test_left_return_with_downward_component_keeps_selection(self):
  motion=HeatmapTilt()
  def pose(roll,pitch):return self.gravity(roll+2.5,pitch,grip=13)
  self.assertEqual(self.moves(motion,pose(0,0),1),[])
  self.assertEqual(self.moves(motion,pose(-4,0),5),[(-1,0)])
  self.assertEqual(self.moves(motion,pose(-2.5,-3),2),[])
  self.assertEqual(self.moves(motion,pose(-.5,-3),4),[])
  self.assertEqual(self.moves(motion,pose(.3,-.6),7),[])
  self.assertEqual(self.moves(motion,pose(2.6,0),2),[(1,0)])

 def test_slow_rebound_cannot_rearm_without_a_steady_neutral_pose(self):
  motion=HeatmapTilt()
  def pose(pitch):return self.gravity(2,pitch,grip=9)
  self.assertEqual(self.moves(motion,pose(0),1),[])
  self.assertEqual(self.moves(motion,pose(-4.5),7),[(0,1)])
  self.assertTrue(motion.driving)
  self.assertEqual(self.moves(motion,pose(-1.1),2),[])
  self.assertFalse(motion.driving)
  self.assertEqual(self.moves(motion,pose(.2),2),[])
  self.assertEqual(self.moves(motion,pose(3.1),16),[])
  self.assertEqual(self.moves(motion,pose(.4),5),[])
  self.assertEqual(self.moves(motion,pose(2.7),2),[(0,-1)])

 def test_moderate_left_swing_uses_a_near_level_pose_to_rearm(self):
  motion=HeatmapTilt()
  motion.update(self.gravity(),self.dt)
  self.assertEqual(self.moves(motion,self.gravity(12),5),[(1,0)])
  self.assertEqual(self.moves(motion,self.gravity(-4.2),9),[])
  self.assertEqual(self.moves(motion,self.gravity(-.8,.9),5),[])
  self.assertEqual(self.moves(motion,self.gravity(-5),2),[(-1,0)])

 def test_relaxing_a_held_tilt_keeps_moving_in_all_four_directions(self):
  for roll,pitch,direction in [(12,0,(1,0)),(-12,0,(-1,0)),(0,-10,(0,1)),(0,10,(0,-1))]:
   with self.subTest(direction=direction):
    motion=HeatmapTilt()
    motion.update(self.gravity(),self.dt)
    self.assertEqual(self.moves(motion,self.gravity(roll,pitch),5),[direction])
    moves=self.moves(motion,self.gravity(roll*.43,pitch*.43),36)
    self.assertGreaterEqual(len(moves),2)
    self.assertTrue(all(move==direction for move in moves))

 def test_clear_held_turn_recovers_without_exact_neutral(self):
  for roll,pitch,direction in [(-8,0,(-1,0)),(0,8,(0,-1))]:
   with self.subTest(direction=direction):
    motion=HeatmapTilt()
    motion.update(self.gravity(grip=0),self.dt)
    self.assertEqual(self.moves(motion,self.gravity(8,grip=0),5),[(1,0)])
    self.assertEqual(self.moves(motion,self.gravity(roll,pitch,grip=0),6),[])
    self.assertEqual(self.moves(motion,self.gravity(roll,pitch,grip=0),3),[direction])

 def test_steady_near_neutral_grip_can_shift_without_moving(self):
  motion=HeatmapTilt()
  motion.update(self.gravity(grip=9),self.dt)
  self.assertEqual(self.moves(motion,self.gravity(pitch=-5,grip=9),5),[(0,1)])
  self.assertEqual(self.moves(motion,self.gravity(pitch=-1.89,grip=9),14),[])
  self.assertEqual(self.moves(motion,self.gravity(pitch=.25,grip=9),2),[(0,-1)])

 def test_first_repeat_waits_and_a_slow_frame_never_queues_moves(self):
  motion=HeatmapTilt()
  motion.update(self.gravity(),self.dt)
  pose=self.gravity(16)
  self.assertIsNone(motion.update(pose,.3))
  self.assertEqual(motion.update(pose,self.dt),(1,0))
  self.assertEqual(self.moves(motion,pose,11),[])
  self.assertEqual(motion.update(pose,.9),(1,0))
  self.assertEqual(self.moves(motion,pose,6),[])

 def test_small_pitch_crosses_upright_without_reversing(self):
  motion=HeatmapTilt()
  self.assertIsNone(motion.update(self.gravity(grip=87),self.dt))
  moves=self.moves(motion,self.gravity(grip=93),18)
  self.assertTrue(moves)
  self.assertTrue(all(move==(0,-1) for move in moves))

if __name__=='__main__':unittest.main()
