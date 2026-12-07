import unittest
from pocket_market.layout import chart_ticks, heatmap_levels, heatmap_shape, heatmap_viewport, readable_candles


class LayoutTest(unittest.TestCase):
    def test_five_day_axis_uses_real_trading_days(self):
        days = ['2026-12-01','2026-12-02','2026-12-03','2026-12-04','2026-12-07']
        bars = [{'date': d+' '+time} for d in days for time in ('09:30','11:00','16:00')]
        self.assertEqual(chart_ticks(bars,'5D'), [(i*3,d[5:]) for i,d in enumerate(days)])
        self.assertEqual([label for _,label in chart_ticks(bars[-6:],'5D')], ['12-04','12-07'])

    def test_annual_axis_keeps_all_nine_visible_years(self):
        bars=[{'date': f'{year}-01-01'} for year in range(2018,2027)]
        self.assertEqual(chart_ticks(bars,'Y'),[(i,str(18+i)) for i in range(9)])

    def test_intraday_candle_aggregation_preserves_ohlc(self):
        bars=[{'open':i,'low':i-2,'high':i+4,'close':i+1} for i in range(20)]
        packed=readable_candles(bars,5)
        self.assertEqual(len(packed),5)
        self.assertEqual(packed[0],{'open':0,'low':-2,'high':7,'close':4})
        self.assertEqual(packed[-1]['close'],20)

    def test_overview_to_single_stock_has_distinct_levels(self):
        levels=heatmap_levels(17)
        self.assertGreaterEqual(len(levels),5)
        self.assertEqual(levels[0],heatmap_shape(17))
        self.assertEqual(levels[-1],(1,1))
        self.assertEqual(len(levels),len(set(levels)))

    def test_zoom_window_contains_selection(self):
        for n in range(1, 80):
            cols, rows = heatmap_shape(n)
            self.assertEqual(heatmap_viewport(n,0,0), (0,0,cols,rows))
            for selected in (0,n//2,n-1):
                row,col=divmod(selected,cols)
                for zoom in (1,2):
                    x,y,w,h=heatmap_viewport(n,selected,zoom)
                    self.assertTrue(x<=col<x+w and y<=row<y+h)
