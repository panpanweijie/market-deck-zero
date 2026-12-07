"""Portable stock identity, quote and market rules, based on the ADV v5.28 baseline."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import json, math, re, time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
ALIASES=json.loads((ROOT/'assets/stock_aliases.json').read_text(encoding='utf-8'))
ALIAS={a['code']:a for a in ALIASES}
DEFAULTS=['sh000001','hk00700','usAAPL','usNVDA','usIBIT','sz159934']
PERIODS=['5D','D','W','M','Y']

def canonical(token:str, market='us')->str:
    t=token.strip()
    suffix=re.fullmatch(r'(.+)\.(US|HK|SH|SS|SZ)',t,re.I)
    if suffix:return canonical({'US':'us','HK':'hk','SH':'sh','SS':'sh','SZ':'sz'}[suffix[2].upper()]+suffix[1])
    m=re.match(r'^(us|hk|sh|sz)(.+)$',t)
    prefix,body=(m[1],m[2]) if m else (market,t)
    if prefix=='cn':prefix='sh' if body[:1] in '569' else 'sz'
    if prefix=='hk':
        if not re.fullmatch(r'\d{1,5}',body):raise ValueError('Invalid HK code')
        return prefix+body.zfill(5)
    if prefix in ('sh','sz'):
        if not re.fullmatch(r'\d{6}',body):raise ValueError('Invalid A-share code')
        return prefix+body
    body=body.upper()
    body=re.sub(r'(\.(AM|OQ|N|O|PS|PK))+$','',body)
    if not re.fullmatch(r'[A-Z0-9^][A-Z0-9.^-]*',body):raise ValueError('Invalid US ticker')
    return 'us'+body

def parse_list(value:str,market='us')->list[str]:
    return list(dict.fromkeys(canonical(t,market) for t in re.split(r'[\s,，;；]+',value) if t))

def local_search(query:str):
    q=query.casefold().strip()
    if not q:return []
    hits=[a for a in ALIASES if any(q in a[k].casefold() for k in ('code','name','pinyin','initials','aliases'))]
    return sorted(hits,key=lambda a: (q not in (a['code'][2:].casefold(),a['name'].casefold(),a['pinyin']),len(a['name'])))

@dataclass
class Quote:
    code:str
    name:str=''
    price:float|None=None
    change:float=0
    percent:float=0
    stamp:str=''
    route:str=''
    english:str=''
    fetched:float=0
    failed:bool=False
    error:str=''
    pre_price:float|None=None
    pre_percent:float|None=None
    pre_stamp:float=0
    pre_failed:bool=False
    @property
    def title(self):return self.code[2:] if self.code.startswith('us') else (ALIAS.get(self.code,{}).get('name') or self.name or self.code[2:])
    @property
    def subtitle(self):return (self.english or self.name or ALIAS.get(self.code,{}).get('name','')) if self.code.startswith('us') else self.code[2:]

def decode_quotes(payload:str,codes:list[str]):
    result={}
    for code in codes:
        route='r_'+code if code.startswith('hk') else code
        m=re.search(r'v_'+re.escape(route)+r'="([^"]*)"',payload)
        if not m:continue
        f=m[1].split('~')
        if len(f)<33:continue
        actual=f[2]
        if code.startswith('us') and actual!=code[2:]:actual=actual.rsplit('.',1)[0]
        if actual!=code[2:]:continue
        try:
            p,ch,pc=map(float,(f[3],f[31],f[32]))
            if p<=0 or not all(map(math.isfinite,(p,ch,pc))):continue
        except ValueError:continue
        result[code]=Quote(code,f[1],p,ch,pc,f[30],f[2],f[46] if len(f)>46 else '',time.time())
    return result

def market_zone(code):return ZoneInfo('America/New_York' if code.startswith('us') else 'Asia/Shanghai')

def scheduled_phase(code,now=None):
    d=datetime.fromtimestamp(time.time() if now is None else now,market_zone(code));m=d.hour*60+d.minute
    if d.weekday()>4:return 'CLOSED'
    if code.startswith('us'):return 'CLOSED' if m<240 or m>=1200 else 'PRE' if m<570 else 'OPEN' if m<960 else 'CLOSED'
    if code.startswith('hk'):return 'CLOSED' if m<540 or m>=970 else 'AUCTION' if m<570 or m>=960 else 'LUNCH' if 720<=m<780 else 'OPEN'
    return 'CLOSED' if m<555 or m>=900 else 'AUCTION' if m<565 or m>=897 else 'LUNCH' if 690<=m<780 else 'CLOSED' if m<570 else 'OPEN'

@dataclass
class MarketFeed:
    stamp:float=0
    signals:dict|None=None
    @classmethod
    def decode(cls,line):
        parts=line.split('|');stamp=datetime.strptime(parts[0],'%Y-%m-%d %H:%M:%S').replace(tzinfo=ZoneInfo('Asia/Shanghai')).timestamp()
        signals={}
        for part in parts[1:]:
            fields=part.split('_',2)
            if len(fields)==3 and fields[1] in ('open','close'):signals[fields[0]]=(fields[1]=='open',fields[2])
        return cls(stamp,signals)
    def phase(self,code,now=None):
        now=time.time() if now is None else now;scheduled=scheduled_phase(code,now)
        # Off-session quotes remain the regular close. Never substitute night/post prices.
        if scheduled=='CLOSED':return 'CLOSED'
        if not -120<=now-self.stamp<=600:return scheduled
        key='US' if code.startswith('us') else 'HK' if code.startswith('hk') else code[:2].upper()
        if code.startswith(('sh688','sh689')) and 'KCB' in (self.signals or {}):key='KCB'
        if code.startswith(('sz300','sz301')) and 'CYB' in (self.signals or {}):key='CYB'
        opened,reason=(self.signals or {}).get(key,(False,''))
        if '休市' in reason or '收盘' in reason:return 'CLOSED'
        if '午' in reason:return 'LUNCH'
        if '竞价' in reason:return 'AUCTION'
        if code.startswith('us') and scheduled=='PRE':return 'PRE'
        return scheduled if not opened else 'OPEN'

def quote_time(q: Quote):
    digits = re.sub(r'\D', '', q.stamp)
    if len(digits) != 14:
        return None
    try:
        return datetime.strptime(digits, '%Y%m%d%H%M%S').replace(tzinfo=market_zone(q.code))
    except ValueError:
        return None


def quote_status(q: Quote, phase: str, now=None):
    if q.failed:
        return 'error'
    if q.price is None or phase not in ('OPEN', 'AUCTION', 'PRE'):
        return None
    if phase == 'PRE':
        return 'late' if q.pre_failed else None
    stamp = quote_time(q)
    now = time.time() if now is None else now
    if stamp is None or not -600 <= now - stamp.timestamp() <= 300:
        return 'late'
    return None


def quote_anomaly(q: Quote, phase: str, now=None):
    return q.price is None or quote_status(q, phase, now) is not None
