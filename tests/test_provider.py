import json,unittest
from pathlib import Path
from unittest.mock import patch
from datetime import datetime
from pocket_market.domain import Quote,market_zone
from pocket_market.provider import premarket,ProviderError,valid_bar,annual,Jobs
class ProviderTest(unittest.TestCase):
 def test_premarket_explicit_session(self):
  doc=json.loads((Path(__file__).parent/'fixtures/tencent-pre.json').read_text());now=datetime(2026,10,19,7,18,tzinfo=market_zone('usBMNR')).timestamp()
  with patch('pocket_market.provider.json_fetch',return_value=doc):
   q=Quote('usBMNR',route='BMNR');p,pct,stamp=premarket(q,now);self.assertEqual(p,21.9);self.assertEqual(pct,1.11)
   doc['data']['usBMNR']['pandata']['tag']='after'
   with self.assertRaises(ProviderError):premarket(q,now)
 def test_no_night_fallback(self):
  q=Quote('usBMNR');now=datetime(2026,10,19,21,tzinfo=market_zone(q.code)).timestamp()
  with patch('pocket_market.provider.json_fetch') as fetch:self.assertIsNone(premarket(q,now));fetch.assert_not_called()
 def test_invalid_bars_and_annual(self):
  self.assertIsNone(valid_bar('2026-01-01',10,9,8,9));a=valid_bar('2026-01-01',10,13,9,12);b=valid_bar('2026-02-01',12,15,11,14);out=annual([a,b]);self.assertEqual(len(out),1);self.assertEqual(out[0]['open'],10);self.assertEqual(out[0]['close'],14)
 def test_stale_jobs_rejected(self):
  import threading,time
  j=Jobs();gate=threading.Event();j.submit(('old',),lambda:(gate.wait(1),123)[1]);j.cancel();gate.set()
  for _ in range(50):
   result=j.poll()
   if not j.pending:break
   time.sleep(.01)
  self.assertFalse(result);j.close()
if __name__=='__main__':unittest.main()
