import unittest
from datetime import datetime
from unittest.mock import patch

from pocket_market.domain import MarketFeed, Quote, market_zone
from pocket_market.view import INK, MUTED, View, pg


class RecordingSurface(pg.Surface):
    def __init__(self, size):
        super().__init__(size)
        self.drawn = []

    def blit(self, source, dest, *args, **kwargs):
        result = super().blit(source, dest, *args, **kwargs)
        rect = source.get_bounding_rect().move(dest[0], dest[1])
        self.drawn.append((source, rect))
        return result


class PremarketViewTest(unittest.TestCase):
    def setUp(self):
        self.view = View()
        self.view.surface = RecordingSurface((320, 170))
        self.quote = Quote('usSPY', 'SPDR S&P 500 ETF Trust', 721.140,
                           percent=-.95, pre_price=723.300, pre_percent=.30)
        self.zone = market_zone(self.quote.code)
        self.quote.pre_stamp = datetime.now(self.zone).timestamp()

    def find_ink(self, text, size, color, bold=False):
        glyph = self.view.glyph(text, size, color, bold)
        bounds = glyph.get_bounding_rect()
        cropped = glyph.subsurface(bounds)
        expected = pg.image.tobytes(cropped, 'RGBA')
        return [
            rect for image, rect in self.view.surface.drawn
            if pg.image.tobytes(image.subsurface(image.get_bounding_rect()), 'RGBA') == expected
            and rect.size == bounds.size
        ]

    def test_premarket_list_quotes_have_separate_columns_inside_row(self):
        for language in ('en', 'zh'):
            with self.subTest(language=language):
                self.view.language = language
                self.view.surface.drawn.clear()
                with patch.object(MarketFeed, 'phase', return_value='PRE'):
                    self.view.listing([self.quote.code], {self.quote.code: self.quote}, 0)
                color = self.view.market_color(self.quote.pre_percent)
                regular, = self.find_ink('721.140', 18, MUTED)
                label, = self.find_ink(self.view.tr('PRE'), 10, MUTED)
                price, = self.find_ink('723.300', 11, color)
                percent, = self.find_ink('+0.30%', 11, color)
                self.assertGreaterEqual(price.left, label.right + 5)
                self.assertGreaterEqual(percent.left, price.right + 7)
                self.assertEqual(regular.right, price.right)
                self.assertEqual(price.centery, percent.centery)
                self.assertLessEqual(regular.bottom, price.top)
                for item in (label, price, percent):
                    self.assertTrue(pg.Rect(8, 29, 304, 33).contains(item))

    def test_heatmap_uses_regular_quotes_even_with_premarket_data(self):
        codes = [self.quote.code] + [f'usTEST{chr(65+i)}' for i in range(19)]
        quotes = {code: Quote(code, price=42, percent=-.5) for code in codes}
        quotes[self.quote.code] = self.quote
        clock = datetime(2026, 12, 8, 18, 30)
        for zoom in (0, 5):
            with self.subTest(zoom=zoom):
                self.view.surface.drawn.clear()
                shown = pg.image.tobytes(self.view.heatmap(codes, quotes, 0, zoom, now=clock), 'RGB')
                self.view.surface.drawn.clear()
                quotes[self.quote.code] = Quote(self.quote.code, price=721.140, percent=-.95)
                self.assertEqual(shown, pg.image.tobytes(self.view.heatmap(codes, quotes, 0, zoom, now=clock), 'RGB'))
                quotes[self.quote.code] = self.quote
        regular, = self.find_ink('721.140', 10, INK)
        percent = self.find_ink('-0.95%', 10, INK, True)[-1]
        self.assertLess(regular.right, percent.left)

    def test_previous_days_premarket_values_are_not_shown(self):
        self.quote.pre_stamp = datetime(2020, 1, 2, 7, tzinfo=self.zone).timestamp()
        with patch.object(MarketFeed, 'phase', return_value='PRE'):
            self.view.listing([self.quote.code], {self.quote.code: self.quote}, 0)
        self.assertEqual(len(self.find_ink('--', 11, MUTED)), 2)
        self.assertFalse(self.find_ink('723.300', 11, self.view.market_color(.30)))
        self.assertFalse(self.find_ink('+0.30%', 11, self.view.market_color(.30)))
