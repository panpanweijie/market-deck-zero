import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from pocket_market.storage import Store,safe_settings,DEFAULT_SETTINGS
class StorageTest(unittest.TestCase):
 def test_invalid_settings_are_sanitized(self):
  bad={'interval':0,'brightness':999,'screen_timeout':-1,'motion':'false','timezone':'not/a/zone','motion_axis':55,'motion_sign':0};self.assertEqual(safe_settings(bad),DEFAULT_SETTINGS)
 def test_legacy_chart_styles_merge_into_the_shared_preference(self):
  self.assertFalse(safe_settings({'line':False,'line_5d':True})['line'])
  self.assertTrue(safe_settings({'line_5d':True})['line'])
 def test_upgrade_keeps_empty_list_and_preferences(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)/'c.json';p.write_text(json.dumps({'watchlist':[],'settings':{'brightness':40,'interval':30,'timezone':'America/New_York'}}));s=Store(p);self.assertEqual(s.codes,[]);self.assertEqual(s.settings['brightness'],40);self.assertEqual(s.settings['interval'],30)
 def test_failed_atomic_replace_leaves_original(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)/'c.json';s=Store(p);s.replace(['usAAPL']);before=p.read_bytes()
   with patch('pocket_market.storage.os.replace',side_effect=OSError('full')):
    with self.assertRaises(OSError):s.replace(['usTSLA'])
   self.assertEqual(s.codes,['usAAPL']);self.assertEqual(p.read_bytes(),before)
 def test_corrupt_original_is_not_automatically_overwritten(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)/'c.json';p.write_text('broken');s=Store(p);self.assertTrue(s.error);self.assertEqual(p.read_text(),'broken')
if __name__=='__main__':unittest.main()
