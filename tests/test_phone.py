import unittest,tempfile,threading,json
from urllib.request import urlopen,Request
from urllib.error import HTTPError
from urllib.parse import urlencode
from pocket_market.phone import PhoneManager
class PhoneTest(unittest.TestCase):
 def test_read_save_and_reject_old_credentials(self):
  p=PhoneManager();p.start(['usBRK.B'],{'usBRK.B':'伯克希尔'});url='http://127.0.0.1:8787/api/watchlist'
  try:
   data=json.load(urlopen(url));self.assertEqual(data['symbols'],'usBRK.B');old=data['csrf'];self.assertTrue(data['device'])
   req=Request(url,urlencode({'csrf':'wrong','symbols':'usAAPL'}).encode())
   with self.assertRaises(HTTPError) as e:urlopen(req)
   self.assertEqual(e.exception.code,403)
   def commit():
    codes,event,result=p.inbox.get(timeout=2);self.assertEqual(codes,['hk00700','usBRK.B']);result.update(ok=True,count=2);event.set()
   t=threading.Thread(target=commit);t.start();saved=json.load(urlopen(Request(url,urlencode({'csrf':old,'symbols':'hk700,usBRK.B.N'}).encode())));t.join();self.assertEqual(saved['count'],2)
   p.stop();p.start([],{});self.assertNotEqual(p.token,old)
  finally:p.stop()
if __name__=='__main__':unittest.main()
