import os,sys,json,time
from pathlib import Path
os.environ['SDL_VIDEODRIVER']='dummy'
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pocket_market.view import View,pg
from pocket_market.domain import decode_quotes,MarketFeed
from pocket_market.network import AccessPoint
root=Path(__file__).resolve().parents[1];out=root/'assets/previews';out.mkdir(exist_ok=True)
payload=(root/'tests/fixtures/quote-summary-20261020.gbk').read_bytes().decode('gbk')
quotes=decode_quotes(payload,['hk00700','hk09988','usTSLA','usSPY','sh000001','sz159934']);codes=list(quotes);view=View();shots=[]
raw=json.loads((root/'tests/fixtures/tencent-hk-120-live.json').read_text());rows=raw['data'].get('hk00700',{})
from pocket_market.provider import valid_bar
bars=[b for r in (rows.get('day') or rows.get('qfqday') or []) if (b:=valid_bar(r[0],r[1],r[3],r[4],r[2]))]
for name,fn in [('list',lambda:view.listing(codes,quotes,0,online=False)),('cards',lambda:view.cards(codes,quotes,0,online=False)),('chart',lambda:view.chart(quotes[codes[0]],bars,online=False)),('search',lambda:view.search('腾讯',[{'code':'hk00700','name':'腾讯控股'},{'code':'hk80700','name':'腾讯控股-R'}],0,True,[],online=False)),('phone',lambda:view.phone('http://192.0.2.1:8787/',online=False)),('wifi',lambda:view.wifi([AccessPoint('Home Wi-Fi',90,True,True),AccessPoint('Cafe:Wi-Fi',65,True,False)],0,'R rescan   H hidden network',online=False)),('tilt',lambda:view.tilt_setup(1,online=False)),('wifi-password',lambda:view.wifi_input('Home Wi-Fi','example',online=False)),('settings',lambda:view.menu('SETTINGS',[('Wi-Fi / system network','Open'),('Refresh interval','5s'),('Brightness','20%'),('Screen timeout','Always on')],0,online=False))]:
 fn();pg.image.save(view.surface,str(out/(name+'-320x170.png')));shots.append((name,view.surface.copy()))
sheet=pg.Surface((960,582));sheet.fill('#0A1018')
for i,(name,s) in enumerate(shots):
 x=(i%3)*320;y=(i//3)*194;sheet.blit(s,(x,y+20));sheet.blit(view.glyph(name.upper()+' · FIXTURE PREVIEW',10,'#FFB36A'),(x+8,y+5))
pg.image.save(sheet,str(out/'contact-sheet.png'));print(out/'contact-sheet.png')
