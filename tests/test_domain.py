import unittest,tempfile,json
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from pocket_market.domain import *
from pocket_market.storage import Store
FIX=Path(__file__).parent/'fixtures'
class DomainTest(unittest.TestCase):
 def test_identity(self):
  for a,b in [('usBMNU.AM','usBMNU'),('usBRK.B','usBRK.B'),('usBRK.B.N','usBRK.B'),('700.HK','hk00700'),('600519.SH','sh600519')]:self.assertEqual(canonical(a),b)
 def test_alias(self):self.assertEqual(local_search('kekokele')[0]['code'],'usKO');self.assertEqual(local_search('tx')[0]['code'],'hk00700')
 def test_quotes(self):
  payload=(FIX/'quote-summary-20261020.gbk').read_bytes().decode('gbk');codes=['hk00700','usBMNR','sh601318'];q=decode_quotes(payload,codes);self.assertTrue(q);self.assertTrue(all(x.price>0 for x in q.values()))
 def test_us_dst(self):
  for date in ['2026-07-20T09:30:00','2026-12-21T09:30:00']:
   t=datetime.fromisoformat(date).replace(tzinfo=ZoneInfo('America/New_York')).timestamp();self.assertEqual(scheduled_phase('usAAPL',t),'OPEN');self.assertEqual(scheduled_phase('usAAPL',t-60),'PRE')
 def test_lunch(self):
  t=datetime(2026,11,23,12,30,tzinfo=ZoneInfo('Asia/Shanghai')).timestamp()
  self.assertEqual(scheduled_phase('hk00700',t),'LUNCH');self.assertEqual(scheduled_phase('sh600519',t),'LUNCH')
 def test_online_holiday(self):
  d=json.loads((FIX/'market-status-20261019.json').read_text());feed=MarketFeed.decode(d['data']['sh000001']['qt']['market'][0]);self.assertEqual(feed.phase('hk00700',feed.stamp),'CLOSED')
 def test_atomic_persistence(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)/'config.json';a=Store(p);self.assertEqual(a.settings['interval'],5);a.replace(['usBRK.B.N','hk700']);self.assertEqual(Store(p).codes,['usBRK.B','hk00700']);self.assertEqual(p.stat().st_mode&0o777,0o600)
 def test_closed_not_delayed(self):self.assertFalse(quote_anomaly(Quote('usCOKE',price=10,stamp='20260101090000'),'CLOSED'))
if __name__=='__main__':unittest.main()
