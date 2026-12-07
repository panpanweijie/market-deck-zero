import os,sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]));os.environ.setdefault('SDL_VIDEODRIVER','dummy')
from pocket_market.view import View,pg
from pocket_market.domain import Quote,decode_quotes,MarketFeed
root=Path(__file__).resolve().parents[1];out=root/'assets/previews';out.mkdir(exist_ok=True)
payload=(root/'tests/fixtures/quote-summary-20261020.gbk').read_bytes().decode('gbk')
quotes=decode_quotes(payload,['hk00700','hk09988','usTSLA','usSPY','sh000001','sz159934'])
if not quotes:raise RuntimeError('No real fixture quotes')
codes=list(quotes);view=View()
for mode in ('list','cards'):
 surface=view.cards(codes,quotes,0.15,online=False) if mode=='cards' else view.listing(codes,quotes,0,online=False)
 view.text('LAYOUT PREVIEW · historical fixture',9,137,8,'#FFB36A')
 pg.image.save(surface,str(out/(mode+'-320x170.png')))
 pg.image.save(pg.transform.scale(surface,(1280,680)),str(out/(mode+'-4x.png')))
print('Saved list/card UI previews from historical quote fixtures:',codes)
