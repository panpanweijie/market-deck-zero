import os,tempfile,unittest
os.environ['SDL_VIDEODRIVER']='dummy'
from unittest.mock import patch
from pocket_market.app import App,pg
class FakeJobs:
 def __init__(self):self.pending={};self.launched=[];self.results=[]
 def submit(self,*a):self.launched.append(a);return True
 def poll(self):results=self.results;self.results=[];return results
 def cancel_scope(self,kind):pass
 def cancel(self):pass
 def close(self):pass
class AppTest(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.patch=patch('pocket_market.app.Jobs',FakeJobs);self.patch.start();self.app=App(self.tmp.name+'/config.json',headless=True)
 def tearDown(self):self.app.phone.stop();self.app.display.close();pg.quit();self.patch.stop();self.tmp.cleanup()
 def key(self,k):self.app.handle_key(pg.event.Event(pg.KEYDOWN,{'key':k}))
 def test_legacy_power_saver_does_not_enable_idle_dim(self):
  from pocket_market.storage import safe_settings
  settings=safe_settings({'eco':True})
  self.assertTrue(settings['eco'])
  self.assertFalse(settings['idle_dim'])
  self.assertEqual(settings['language'],'en')
 def test_language_switch_is_saved_and_used_by_view(self):
  from pocket_market.storage import Store
  a=self.app
  self.key(pg.K_TAB);a.step(1);self.key(pg.K_RETURN)
  a.render()
  self.assertEqual(a.view.tr('SETTINGS'),'设置')
  self.assertEqual(Store(a.store.path).settings['language'],'zh')
  self.key(pg.K_RETURN)
  a.render()
  self.assertEqual(a.view.tr('SETTINGS'),'SETTINGS')
 def test_search_defaults_to_interface_language_and_tab_can_override(self):
  a=self.app
  for language in ('en','zh'):
   a.store.settings['language']=language
   self.key(pg.K_4);self.key(pg.K_6)
   self.assertEqual(a.cn,language=='zh')
   self.key(pg.K_TAB)
   self.assertEqual(a.cn,language=='en')
   self.key(pg.K_ESCAPE);self.key(pg.K_ESCAPE)
 def test_heatmap_arrows_zoom_and_details(self):
  from pocket_market.layout import heatmap_shape,heatmap_viewport
  a=self.app
  a.replace_watchlist(['usTEST'+chr(65+i) for i in range(15)])
  self.key(pg.K_5)
  self.assertEqual(a.page,'heatmap')
  self.assertEqual(len(a.visible_codes()),15)
  cols,rows=heatmap_shape(15)
  self.key(pg.K_RIGHT);self.key(pg.K_DOWN)
  self.assertEqual(a.selected,cols+1)
  self.key(pg.K_5)
  self.assertEqual(a.heat_zoom,1)
  self.assertLess(heatmap_viewport(15,a.selected,1)[2],cols)
  self.key(pg.K_7)
  self.assertEqual(a.heat_zoom,0)
  self.assertEqual(a.selected,cols+1)
  self.key(pg.K_6);self.assertEqual(a.page,'chart')
  self.key(pg.K_ESCAPE);self.assertEqual(a.page,'heatmap')
 def test_heatmap_skips_premarket_jobs_at_all_zoom_levels(self):
  a=self.app
  codes=['usTEST'+chr(65+i) for i in range(20)]
  a.replace_watchlist(codes)
  a.open('heatmap')
  with patch.object(a.feed,'phase',return_value='PRE'):
   for zoom in (0,5):
    a.heat_zoom=zoom
    with patch('pocket_market.app.time.monotonic',return_value=a.heat_scan_at):
     a.tick_jobs()
   self.assertFalse(any(job[0][0]=='pre' for job in a.jobs.launched))
   a.open('cards')
   a.tick_jobs()
   self.assertIn(('pre',codes[0]),[job[0] for job in a.jobs.launched])

 def test_heatmap_defers_new_jobs_at_entry_and_during_pan_but_polls_results(self):
  from pocket_market.domain import Quote
  a=self.app
  code=a.codes[0]
  with patch('pocket_market.app.time.monotonic',return_value=1000):
   a.open('heatmap')
   a.tick_jobs()
   self.assertEqual(a.jobs.launched,[])
  with patch('pocket_market.app.time.monotonic',return_value=1000.13):
   a.move_heatmap(1,0)
   a.jobs.results=[(('quotes',(code,)),{code:Quote(code,price=12.5)},None)]
   a.tick_jobs()
   self.assertEqual(a.quotes[code].price,12.5)
   self.assertEqual(a.jobs.launched,[])
  with patch('pocket_market.app.time.monotonic',return_value=1000.40):
   a.tick_jobs()
  self.assertTrue(any(job[0][0]=='quotes' for job in a.jobs.launched))

 def test_heatmap_pan_resumes_from_its_visible_position(self):
  from pocket_market.layout import HEATMAP_TRANSITION_SECONDS,heatmap_levels
  a=self.app
  a.replace_watchlist(['usTEST'+chr(65+i) for i in range(15)])
  a.open('heatmap');a.heat_zoom=len(heatmap_levels(len(a.codes)))-1
  with patch('pocket_market.app.time.monotonic',return_value=10):
   a.move_heatmap(1,0)
  with patch('pocket_market.app.time.monotonic',return_value=10+HEATMAP_TRANSITION_SECONDS/2):
   a.move_heatmap(1,0)
  self.assertEqual(a.selected,2)
  self.assertAlmostEqual(a.heat_origin[0],.5)
  self.assertEqual(a.heat_origin[1],0)

 def test_heatmap_focus_quote_stays_in_header_during_zoom(self):
  from pocket_market.domain import Quote
  a=self.app
  a.replace_watchlist(['usTEST'+chr(65+i) for i in range(26)])
  code=a.codes[7];a.quotes[code]=Quote(code,price=12.34,percent=4.56)
  def focus_header(zoom,progress):
   surface=a.view.heatmap(a.codes,a.quotes,7,zoom,previous=6,progress=progress)
   return pg.image.tobytes(surface.subsurface((237,25,75,15)),'RGB')
  header=focus_header(0,1.)
  self.assertEqual(header,focus_header(2,0.))
  self.assertEqual(header,focus_header(2,1.))
  a.quotes[code].percent=2.34
  self.assertNotEqual(header,focus_header(2,1.))

 def test_disabling_tilt_mid_slide_centers_the_visible_card(self):
  a=self.app;a.open('cards');a.tilt_supported=True
  for position,nearest in [(1.35,1),(1.65,2),(-.65,-1)]:
   with self.subTest(position=position):
    a.store.settings['motion']=True
    a.position=position;a.target=position+.15
    self.key(pg.K_8)
    self.assertFalse(a.store.settings['motion'])
    self.assertEqual(a.position,position)
    self.assertEqual(a.target,nearest)
    now=a.last_activity
    for frame in range(18):a.tick_cards(now+(frame+1)/30,1/30)
    self.assertEqual(a.position,nearest)
    self.assertEqual(a.current_code(),a.codes[nearest%len(a.codes)])

 def test_cards_show_intermediate_frames_after_a_keyboard_step(self):
  a=self.app;a.open('cards')
  a.handle_event(pg.event.Event(pg.KEYDOWN,{'key':pg.K_RIGHT}))
  a.handle_event(pg.event.Event(pg.KEYUP,{'key':pg.K_RIGHT}))
  now=a.last_activity
  for frame in range(3):
   a.tick_cards(now+(frame+1)/30,1/30)
   self.assertGreater(a.position,0)
   self.assertLess(a.position,1)
  for frame in range(3,18):a.tick_cards(now+(frame+1)/30,1/30)
  self.assertEqual(a.position,1)

 def test_quick_keyboard_reverse_restarts_from_the_displayed_position(self):
  a=self.app;a.open('cards')
  def tap(button):
   a.handle_event(pg.event.Event(pg.KEYDOWN,{'key':button}))
   a.handle_event(pg.event.Event(pg.KEYUP,{'key':button}))
  tap(pg.K_RIGHT)
  now=a.last_activity
  a.tick_cards(now+.075,.075)
  a.tick_cards(now+.15,.075)
  self.assertAlmostEqual(a.position,.5)
  position=a.position
  tap(pg.K_LEFT)
  self.assertEqual(a.position,position)
  self.assertEqual(a.target,0)
  a.tick_cards(now+.20,.05)
  self.assertLess(a.position,position)
  for frame in range(1,10):a.tick_cards(now+.20+frame/30,1/30)
  self.assertEqual(a.position,0)

 def test_motion_key_is_shared_but_settings_are_independent(self):
  a=self.app;a.tilt_supported=True
  self.key(pg.K_6);self.key(pg.K_8)
  self.assertTrue(a.store.settings['motion'])
  self.assertFalse(a.store.settings['heat_motion'])
  self.key(pg.K_6);self.assertEqual(a.page,'cards')
  self.key(pg.K_7);self.assertEqual(a.page,'chart')
  self.key(pg.K_ESCAPE);self.key(pg.K_4);self.key(pg.K_5);self.key(pg.K_8)
  self.assertEqual(a.page,'heatmap')
  self.assertTrue(a.store.settings['heat_motion'])
  self.key(pg.K_8)
  self.assertFalse(a.store.settings['heat_motion'])
  self.assertTrue(a.store.settings['motion'])
 def test_settings_wraps_both_directions(self):
  a=self.app
  self.key(pg.K_TAB)
  self.key(pg.K_UP)
  self.assertEqual(a.menu_cursor,len(a.setting_rows())-1)
  self.assertGreater(a.boundary_at,0)
  self.key(pg.K_DOWN)
  self.assertEqual(a.menu_cursor,0)
 def test_shortcuts_and_return(self):
  a=self.app;self.key(pg.K_6);self.assertEqual(a.page,'cards');self.key(pg.K_RETURN);self.assertEqual(a.page,'chart');self.key(pg.K_ESCAPE);self.assertEqual(a.page,'cards');self.key(pg.K_ESCAPE);self.assertEqual(a.page,'list')
 def test_wrap_and_delete_confirm(self):
  a=self.app;a.step(-1);self.assertEqual(a.selected,len(a.codes)-1);old=a.current_code();a.open('chart');self.key(pg.K_d);self.assertIn(old,a.codes);self.key(pg.K_ESCAPE);self.assertIn(old,a.codes);self.assertEqual(a.page,'chart');a.page='chart';self.key(pg.K_d);self.key(pg.K_RETURN);self.assertNotIn(old,a.codes)
 def test_search_keys_are_text(self):
  a=self.app;a.open('search');self.key(pg.K_b);self.key(pg.K_w);self.assertFalse(a.sleeping);self.assertEqual(a.page,'search');a.query='kekokele';self.key(pg.K_RETURN);self.assertEqual(a.hits[0]['code'],'usKO');self.key(pg.K_RETURN);self.assertIn('usKO',a.codes)
 def test_continuous_card_fetch(self):
  a=self.app;a.open('cards');a.target=4.7;a.position=2.4;a.tick_jobs();self.assertTrue(any(job[0][0]=='quotes' for job in a.jobs.launched))
 def test_sleep_blocks_network_and_wake(self):
  a=self.app;a.set_sleep(True);a.tick_jobs();self.assertFalse(a.jobs.launched);self.key(pg.K_u);self.assertFalse(a.sleeping);a.tick_jobs();self.assertTrue(a.jobs.launched)
 def test_empty_watchlist(self):
  a=self.app;a.replace_watchlist([]);a.render();self.key(pg.K_RETURN);self.assertEqual(a.page,'search')
 def test_search_render_all_states(self):
  a=self.app;a.open('search');a.render();a.query='ee';a.render();a.query='tengxun';a.render();a.search();a.render();self.assertEqual(a.view.surface.get_size(),(320,170))
 def test_wifi_scan_join_retry_and_password_retention(self):
  from pocket_market.network import AccessPoint
  a=self.app;a.open('wifi');a.jobs.results=[(('wifi-scan',),[AccessPoint('Home',90,True,False)],None)];a.tick_jobs();self.key(pg.K_RETURN);self.assertEqual(a.page,'wifi-password');a.wifi_password='not-a-real-password';self.key(pg.K_RETURN);self.assertEqual(a.page,'wifi-connecting');a.jobs.results=[(('wifi-connect','Home'),None,'Connection failed')];a.tick_jobs();self.assertEqual(a.page,'wifi-password');self.assertEqual(a.wifi_password,'not-a-real-password');self.key(pg.K_RETURN);a.jobs.results=[(('wifi-connect','Home'),True,None)];a.tick_jobs();self.assertEqual(a.page,'list');self.assertEqual(a.wifi_password,'')
 def test_guided_tilt_calibration(self):
  a=self.app;a.tilt_supported=True;a.open('cards');self.key(pg.K_8);self.assertTrue(a.store.settings['motion']);self.key(pg.K_r);self.assertEqual(a.page,'tilt-setup')
  for sample in [(0,0,9.8),(-3,0,8),(3,0,8),(0,0,9.8)]:a.tilt_buffer.append(sample);self.key(pg.K_RETURN)
  self.assertEqual(a.page,'cards');self.assertTrue(a.store.settings['motion_calibrated']);self.assertTrue(a.store.settings['motion']);self.assertEqual(a.motion.axis,0)
 def test_wifi_cursor_clamps_and_back(self):
  from pocket_market.network import AccessPoint
  a=self.app;a.open('settings');a.menu_cursor=0;self.key(pg.K_RETURN);self.assertEqual(a.page,'wifi');a.wifi_aps=[AccessPoint('Home',90,True,False)];a.step(20);self.assertEqual(a.wifi_cursor,0);self.key(pg.K_ESCAPE);self.assertEqual(a.page,'settings')
 def test_period_switch_preserves_zoom_and_five_day_default(self):
  a=self.app;a.open('chart');self.assertEqual(a.zoom,1500);a.zoom=150;self.key(pg.K_TAB);self.assertEqual(a.period,1);self.assertEqual(a.zoom,60)
  for _ in range(4):self.key(pg.K_TAB)
  self.assertEqual(a.period,0);self.assertEqual(a.zoom,150)
 def test_initial_network_guide_respects_upgrade(self):
  a=self.app;a.headless=False
  with patch('pocket_market.app.sys.platform','linux'),patch.object(a.network,'available',return_value=True),patch.object(a.hw,'status',return_value=(False,None)):
   a.guide_first_network();self.assertEqual(a.page,'wifi');a.page='list';a.store.save();a.guide_first_network();self.assertEqual(a.page,'list')
if __name__=='__main__':unittest.main()
