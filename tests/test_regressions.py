import os,tempfile,unittest,time
os.environ['SDL_VIDEODRIVER']='dummy'
from unittest.mock import patch
from pocket_market.app import App,pg
from test_app import FakeJobs
class RegressionTest(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.mock=patch('pocket_market.app.Jobs',FakeJobs);self.mock.start();self.app=App(self.tmp.name+'/config.json',headless=True)
 def tearDown(self):self.app.phone.stop();self.app.display.close();pg.quit();self.mock.stop();self.tmp.cleanup()
 def down(self,key,text='',repeat=False):
  self.app.handle_event(pg.event.Event(pg.KEYDOWN,{'key':key,'unicode':text,'repeat':repeat}))
  if text:self.app.handle_event(pg.event.Event(pg.TEXTINPUT,{'text':text}))
 def up(self,key):self.app.handle_event(pg.event.Event(pg.KEYUP,{'key':key}))
 def press(self,key,text=''):self.down(key,text);self.up(key)
 def test_search_shortcut_is_not_typed(self):
  self.press(pg.K_4,'4');self.press(pg.K_6,'6');self.assertEqual(self.app.page,'search');self.assertEqual(self.app.query,'');self.press(pg.K_e,'e');self.assertEqual(self.app.query,'e')
 def test_editor_shortcut_is_not_typed(self):
  expected=','.join(self.app.codes);self.press(pg.K_4,'4');self.app.manage_cursor=2;self.press(pg.K_6,'6');self.assertEqual(self.app.query,expected)
 def test_wifi_select_and_hidden_shortcuts_not_typed(self):
  from pocket_market.network import AccessPoint
  a=self.app;a.open('wifi');a.wifi_aps=[AccessPoint('Home',90,True,False)];self.press(pg.K_6,'6');self.assertEqual(a.page,'wifi-password');self.assertEqual(a.wifi_password,'');self.press(pg.K_p,'p');self.assertEqual(a.wifi_password,'p');self.press(pg.K_ESCAPE);self.press(pg.K_8,'8');self.assertEqual(a.page,'wifi-name');self.assertEqual(a.wifi_ssid,'')
 def test_wake_key_does_not_edit_search(self):
  a=self.app;a.open('search');a.query='A';a.set_sleep(True);self.press(pg.K_f,'f');self.assertFalse(a.sleeping);self.assertEqual(a.query,'A');self.press(pg.K_n,'n');self.assertEqual(a.query,'An')
 def test_function_keys_do_not_repeat(self):
  self.down(pg.K_6,'6');self.assertEqual(self.app.page,'cards');self.down(pg.K_6,'6',True);self.assertEqual(self.app.page,'cards');self.up(pg.K_6);self.press(pg.K_4,'4');self.assertEqual(self.app.page,'list')
 def test_back_key_recovers_home_action_after_return(self):
  self.press(pg.K_6,'6')
  self.press(pg.K_4,'4')
  self.assertEqual(self.app.page,'list')
  self.press(pg.K_4,'4')
  self.assertEqual(self.app.page,'manage')
 def test_escape_short_back_long_cancel_and_exit(self):
  a=self.app
  a.open('cards');self.press(pg.K_ESCAPE);self.assertEqual(a.page,'list')
  a.open('cards');self.down(pg.K_ESCAPE)
  a.escape_since-=1.15
  self.up(pg.K_ESCAPE)
  self.assertTrue(a.running);self.assertEqual(a.page,'cards')
  self.down(pg.K_ESCAPE);a.escape_since-=1.25;self.up(pg.K_ESCAPE)
  self.assertFalse(a.running)
 def test_held_enter_does_not_toggle_chart_style(self):
  self.down(pg.K_RETURN);self.assertEqual(self.app.page,'chart')
  self.down(pg.K_RETURN,repeat=True);self.assertFalse(self.app.store.settings['line'])
  self.up(pg.K_RETURN);self.press(pg.K_RETURN);self.assertTrue(self.app.store.settings['line'])
  self.press(pg.K_8)
  self.assertEqual(self.app.period,1);self.assertTrue(self.app.store.settings['line'])
  self.press(pg.K_6);self.assertFalse(self.app.store.settings['line'])
  for _ in range(4):self.press(pg.K_8)
  self.assertEqual(self.app.period,0);self.assertFalse(self.app.store.settings['line'])
 def test_candidate_selection_does_not_repeat_into_query(self):
  a=self.app;a.store.settings['language']='zh';a.open('search');a.query='tengxun';self.down(pg.K_1,'1');word=a.query;self.assertIn('腾讯',word);self.down(pg.K_1,'1',True);self.assertEqual(a.query,word);self.up(pg.K_1)
 def test_phone_session_ignores_unrelated_navigation(self):
  a=self.app;a.page='phone';a.stack=['list'];self.press(pg.K_g,'g');self.press(pg.K_f,'f');self.assertEqual(a.page,'phone');self.assertEqual(a.stack,['list'])
 def test_chart_error_is_scoped_to_security(self):
  a=self.app;a.open('chart');a.tick_jobs();old=a.current_code();a.jobs.results=[(('chart',old,'5D'),None,'fail')];a.tick_jobs();self.assertIn((old,'5D'),a.chart_errors);a.step(1);new=a.current_code();a.jobs.launched.clear();a.tick_jobs();self.assertTrue(any(job[0]==('chart',new,'5D') for job in a.jobs.launched));self.assertNotIn((new,'5D'),a.chart_errors)
 def test_manual_refresh_keeps_good_chart(self):
  a=self.app;a.open('chart');key=(a.current_code(),'5D');bars=[{'date':'2026-11-20','open':10,'high':12,'low':9,'close':11}];a.chart_cache[key]=(time.monotonic(),bars);a.refresh();self.assertEqual(a.chart_cache[key][1],bars);a.tick_jobs();self.assertTrue(any(j[0]==('chart',*key) for j in a.jobs.launched));self.assertEqual(a.chart_cache[key][1],bars)
 def test_resort_preserves_current_stock(self):
  a=self.app;a.selected=2;code=a.current_code();a.replace_watchlist(list(reversed(a.codes)));self.assertEqual(a.current_code(),code)
 def test_phone_name_cache_not_overwritten_by_empty_quote(self):
  p=self.app.phone;p.extra_names['usZZTEST']='测试名称';p.update(['usZZTEST'],{'usZZTEST':''});self.assertEqual(p.names['usZZTEST'],'测试名称')
 def test_connection_completion_does_not_interrupt_other_page(self):
  a=self.app;a.open('search');a.query='tesla';a.jobs.results=[(('wifi-connect','Home'),True,None)];a.tick_jobs();self.assertEqual(a.page,'search');self.assertEqual(a.query,'tesla')
 def test_unavailable_phone_port_does_not_leave_stack_entry(self):
  a=self.app
  with patch.object(a.phone,'start',side_effect=OSError('busy')):a.open('phone')
  self.assertEqual(a.page,'list');self.assertEqual(a.stack,[])
 def test_static_page_does_not_redraw_every_loop(self):
  a=self.app;a.page='help'
  with patch.object(a.display,'present') as present:a.run(frames=5)
  self.assertLess(present.call_count,5)
if __name__=='__main__':unittest.main()
