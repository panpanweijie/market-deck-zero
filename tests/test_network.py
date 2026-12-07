import subprocess,unittest
from unittest.mock import patch
from pocket_market.network import NetworkManager,NetworkError,parse_scan,split_escaped
class NetworkTest(unittest.TestCase):
 def test_parse_deduplicate_and_escaped_ssid(self):
  rows=parse_scan('Home:42:WPA2:\nHome:78:WPA2:*\nCafe\\:Blue:71:--:\n\\\\name:50:WPA2:\n:45:WPA2:\nBroken:no:WPA2:')
  self.assertEqual([a.ssid for a in rows],['Home','Cafe:Blue','\\name']);self.assertTrue(rows[0].active);self.assertEqual(rows[0].signal,78);self.assertFalse(rows[1].secure)
 def test_scan_reads_cache_even_if_rescan_busy(self):
  calls=[]
  def run(args,**kwargs):
   calls.append(args);return subprocess.CompletedProcess(args,1 if len(calls)==1 else 0,stdout='Home:80:WPA2:*',stderr='')
  n=NetworkManager(run)
  with patch.object(n,'available',return_value=True):self.assertEqual(n.scan()[0].ssid,'Home')
  self.assertEqual(len(calls),2)
 def test_password_not_in_argv(self):
  calls=[]
  def run(args,**kwargs):calls.append((args,kwargs));return subprocess.CompletedProcess(args,0,stdout='Connected',stderr='')
  n=NetworkManager(run)
  with patch.object(n,'available',return_value=True):self.assertTrue(n.connect('Cafe:网络','private-secret',True))
  self.assertNotIn('private-secret',' '.join(calls[0][0]));self.assertEqual(calls[0][1]['input'],'private-secret\n');self.assertEqual(calls[0][0][-2:],['hidden','yes'])
 def test_failure_redacts_secret(self):
  n=NetworkManager(lambda a,**kw:subprocess.CompletedProcess(a,1,stdout=kw['input'],stderr=kw['input']))
  with patch.object(n,'available',return_value=True):
   with self.assertRaises(NetworkError) as e:n.connect('Home','secret')
  self.assertNotIn('secret',str(e.exception))
 def test_invalid_input_never_runs(self):
  n=NetworkManager(lambda *a,**kw:self.fail('should not run'))
  with patch.object(n,'available',return_value=True):
   for ssid,pw in [('a\nb','x'),('Home','x\ny'),('a'*33,'x')]:
    with self.assertRaises(NetworkError):n.connect(ssid,pw)
 def test_unavailable_manager(self):
  with patch('pocket_market.network.shutil.which',return_value=None):
   with self.assertRaises(NetworkError):NetworkManager().scan()
if __name__=='__main__':unittest.main()
