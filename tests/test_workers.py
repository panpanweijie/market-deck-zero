import threading,time,subprocess,sys,unittest
from pathlib import Path
from pocket_market.provider import Jobs
class WorkerTest(unittest.TestCase):
 def wait_for(self,jobs,kind,timeout=1):
  start=time.monotonic();results=[]
  while time.monotonic()-start<timeout:
   results+=jobs.poll()
   if any(k[0]==kind for k,_,_ in results):return results
   time.sleep(.005)
  self.fail(f'{kind} did not complete')
 def test_slow_chart_does_not_block_quotes(self):
  j=Jobs();gate=threading.Event();started=threading.Event()
  def slow():started.set();gate.wait(2);return 'chart'
  try:
   self.assertTrue(j.submit(('chart','A','D'),slow));self.assertTrue(started.wait(1));self.assertFalse(j.submit(('chart','B','D'),lambda:None))
   self.assertTrue(j.submit(('quotes',('A',)),lambda:'price'));results=self.wait_for(j,'quotes');self.assertEqual(results[0][1],'price');self.assertFalse(gate.is_set())
  finally:gate.set();j.close()
 def test_latest_search_replaces_queued_search(self):
  j=Jobs();gate=threading.Event();started=threading.Event()
  def slow():started.set();gate.wait(2);return 'old'
  try:
   j.submit(('search','A'),slow);self.assertTrue(started.wait(1));j.submit(('search','B'),lambda:'B');j.submit(('search','C'),lambda:'C');gate.set();results=self.wait_for(j,'search');self.assertEqual([(k[1],value) for k,value,e in results],[('C','C')])
  finally:gate.set();j.close()
 def test_application_exit_does_not_wait_for_network(self):
  root=Path(__file__).resolve().parents[1]
  code="from pocket_market.provider import Jobs; import time; j=Jobs(); j.submit(('chart','A','D'),lambda:time.sleep(15)); time.sleep(.05); j.close(); print('closed')"
  r=subprocess.run([sys.executable,'-c',code],cwd=root,capture_output=True,text=True,timeout=2);self.assertEqual(r.returncode,0);self.assertIn('closed',r.stdout)
 def test_closed_jobs_reject_new_work(self):
  j=Jobs();j.close();self.assertFalse(j.submit(('quotes',()),lambda:1))
 def test_search_storm_keeps_only_latest_without_queue_exhaustion(self):
  j=Jobs();gate=threading.Event();started=threading.Event()
  def slow():started.set();gate.wait(2);return 'old'
  try:
   j.submit(('search','old'),slow);self.assertTrue(started.wait(1))
   for i in range(100):self.assertTrue(j.submit(('search',str(i)),lambda n=i:n))
   self.assertLessEqual(len(j.pools['interactive'].tasks),1);gate.set();results=self.wait_for(j,'search');self.assertEqual(results[0][0],('search','99'));self.assertEqual(results[0][1],99)
  finally:gate.set();j.close()
if __name__=='__main__':unittest.main()
