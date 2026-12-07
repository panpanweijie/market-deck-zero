"""Bounded public quote sources; all calls are used from workers, never rendering."""
import concurrent.futures,json,math,re,time,ssl,os
from urllib.request import Request,urlopen
from urllib.parse import quote,urlencode
from datetime import datetime
from .domain import *
class ProviderError(Exception):pass

def fetch(url,cap=600_000,gbk=False):
    req=Request(url,headers={'User-Agent':'Mozilla/5.0 PocketMarketZero/0.1','Referer':'https://gu.qq.com/'})
    context=ssl.create_default_context()
    if context.cert_store_stats().get('x509_ca',0)==0 and os.path.exists('/etc/ssl/cert.pem'):context.load_verify_locations('/etc/ssl/cert.pem')
    with urlopen(req,timeout=6,context=context) as response:
        raw=response.read(cap+1)
        if len(raw)>cap:raise ProviderError('Response too large')
    return raw.decode('gbk' if gbk else 'utf-8',errors='replace')

def json_fetch(url):return json.loads(fetch(url))

def search_remote(query):
    raw=fetch('https://smartbox.gtimg.cn/s3/?'+urlencode({'q':query,'t':'all'}),gbk=True)
    m=re.search(r'="(.*)"',raw,re.S)
    if not m:return []
    try:text=json.loads('"'+m[1]+'"')
    except ValueError:text=m[1]
    result=[];seen=set()
    for item in text.split('^'):
        fields=item.split('~')
        if len(fields)<4 or fields[-1]=='QZ' or fields[0] not in ('us','hk','sh','sz'):continue
        try:code=canonical(fields[0]+fields[1])
        except ValueError:continue
        if code not in seen:result.append({'code':code,'name':fields[2]});seen.add(code)
    return result[:30]

def quote_batch(codes):
    routes=['r_'+c if c.startswith('hk') else c for c in codes]
    return decode_quotes(fetch('https://qt.gtimg.cn/q='+','.join(routes),gbk=True),codes)

def market_feed():
    d=json_fetch('https://web.ifzq.gtimg.cn/appstock/app/minute/query?code=sh000001')
    return MarketFeed.decode(d['data']['sh000001']['qt']['market'][0])

def premarket(q,now=None):
    now=time.time() if now is None else now
    if not q.code.startswith('us') or scheduled_phase(q.code,now)!='PRE':return None
    route=q.code if not q.route else 'us'+q.route
    d=json_fetch('https://web.ifzq.gtimg.cn/appstock/app/usMinute/query?code='+quote(route))
    p=d.get('data',{}).get(route,{}).get('pandata',{})
    if p.get('tag')!='before':raise ProviderError('No pre-market trades')
    stamp=datetime.strptime(p['time'],'%Y-%m-%d %H:%M:%S').replace(tzinfo=market_zone(q.code))
    local=datetime.fromtimestamp(now,market_zone(q.code))
    if stamp.date()!=local.date() or not 240<=stamp.hour*60+stamp.minute<570:raise ProviderError('Stale pre-market trade')
    price=float(p['last']);percent=float(p['pct']) if p.get('pct') is not None else None
    if price<=0 or not math.isfinite(price) or (percent is not None and not math.isfinite(percent)) or stamp.timestamp()>now+120:raise ProviderError('Invalid pre-market trade')
    return price,percent,stamp.timestamp()

def valid_bar(date,o,h,l,c):
    try:
        o,h,l,c=map(float,(o,h,l,c))
        if min(o,h,l,c)<=0 or not all(map(math.isfinite,(o,h,l,c))) or l>min(o,c) or h<max(o,c) or h<l:return None
        return {'date':date,'open':o,'high':h,'low':l,'close':c}
    except (ValueError,TypeError):return None

def annual(bars):
    years={}
    for b in bars:
        y=b['date'][:4]
        if y not in years:years[y]=dict(b)
        else:years[y].update(high=max(years[y]['high'],b['high']),low=min(years[y]['low'],b['low']),close=b['close'])
    return list(years.values())

def chart_tencent(q,period):
    route=('us'+q.route) if q.code.startswith('us') and q.route else q.code
    kind={'5D':'day','D':'day','W':'week','M':'month','Y':'month'}[period]
    suffix='?'+urlencode({'param':f'{route},{kind},,,{5 if period=="5D" else 300}'})
    last=None
    for base in ['https://web.ifzq.gtimg.cn/appstock/app/kline/kline','https://proxy.finance.qq.com/ifzqgtimg/appstock/app/kline/kline']:
        try:
            data=json_fetch(base+suffix)['data'][route];rows=data.get(kind) or data.get('qfq'+kind) or []
            bars=[b for r in rows if len(r)>=5 and (b:=valid_bar(r[0],r[1],r[3],r[4],r[2]))]
            if bars:
                if period=='5D':
                    for b in bars:b['resolution']='daily'
                return annual(bars) if period=='Y' else bars
        except Exception as e:last=e
    raise ProviderError('Chart unavailable') from last

def chart_yahoo(q,period):
    code=q.code;symbol=code[2:]
    if code.startswith('hk'):symbol=str(int(symbol)).zfill(4)+'.HK'
    elif code.startswith('sh'):symbol+='.SS'
    elif code.startswith('sz'):symbol+='.SZ'
    else:symbol=symbol.replace('.','-')
    interval,span={'5D':('5m','5d'),'D':('1d','1y'),'W':('1wk','5y'),'M':('1mo','10y'),'Y':('3mo','max')}[period]
    d=json_fetch('https://query1.finance.yahoo.com/v8/finance/chart/'+quote(symbol)+'?'+urlencode({'interval':interval,'range':span,'includePrePost':'false'}))
    data=d['chart']['result'][0];values=data['indicators']['quote'][0];bars=[]
    for i,t in enumerate(data.get('timestamp',[])):
        b=valid_bar(datetime.fromtimestamp(t,market_zone(code)).strftime('%Y-%m-%d %H:%M'),*[values[k][i] for k in ('open','high','low','close')])
        if b:bars.append(b)
    if not bars:raise ProviderError('Chart empty')
    return annual(bars) if period=='Y' else bars

def chart(q,period):
    sources=(chart_yahoo,chart_tencent) if period=='5D' else (chart_tencent,chart_yahoo)
    for source in sources:
        try:return source(q,period)
        except Exception:pass
    raise ProviderError('Chart unavailable')

class Jobs:
    """Separate pricing, chart and interactive lanes; coalesce stale searches."""
    def __init__(self):
        from .workers import WorkerPool
        self.pools={'quotes':WorkerPool(2,'quotes'),'chart':WorkerPool(1,'chart'),'interactive':WorkerPool(1,'interactive')}
        self.pending={};self.epoch=0;self.closed=False
    def submit(self,key,fn,*args):
        if self.closed or key in self.pending:return False
        kind=key[0]
        if kind=='search':self.cancel_scope('search')
        if kind=='chart' and any(k[0]=='chart' and not f.done() for k,(_,f) in self.pending.items()):return False
        lane='chart' if kind=='chart' else 'interactive' if kind in ('search','wifi-scan','wifi-connect') else 'quotes'
        future=self.pools[lane].submit(fn,*args)
        if future is None:return False
        self.pending[key]=(self.epoch,future);return True
    def poll(self):
        ready=[]
        for key,(epoch,future) in list(self.pending.items()):
            if not future.done():continue
            del self.pending[key]
            if epoch!=self.epoch:continue
            try:ready.append((key,future.result(),None))
            except Exception as e:ready.append((key,None,str(e)))
        return ready
    def cancel_scope(self,kind):
        for key,(_,future) in list(self.pending.items()):
            if key[0]==kind:future.cancel();del self.pending[key]
    def cancel(self):self.epoch+=1;[f.cancel() for _,f in self.pending.values()]
    def close(self):
        self.closed=True;self.cancel()
        for pool in self.pools.values():pool.close()
