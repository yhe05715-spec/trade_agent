import json, math, urllib.request
from datetime import date

def fetch(code,end):
    sym=('sh' if code.startswith('6') else 'sz')+code
    rows=[]
    for y in range(end.year-3-int(end.month<6),end.year+1):
        url=f'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={sym},day,{y}-01-01,{y}-12-31,500,qfq'
        with urllib.request.urlopen(url,timeout=18) as f:
            d=json.load(f)['data'][sym]
        rows.extend(r[:6] for r in (d.get('qfqday') or d['day']) if r[0]<=str(end))
    return rows

def snapshot(code,end):
    rows=fetch(code,end)
    source="腾讯前复权"
    return source, rows

def indicators(rows,flat=.5):
    out=[]
    k=d=50
    for r in rows:
        t=date.fromisoformat(r[0])
        o,c,h,l,v=map(float,r[1:])
        if not (0<l<=min(o,c)<=max(o,c)<=h<math.inf and 0<v<math.inf):
            raise ValueError(f'{t} 行情异常')
        if out and t<=out[-1]['t']: raise ValueError('日期重复或未升序')
        prev=out[-1]['c'] if out else c
        a=out[-8:]
        low=min([l]+[b['l'] for b in a])
        high=max([h]+[b['h'] for b in a])
        k=(2*k+(100*(c-low)/(high-low) if high>low else 50))/3
        d=(2*d+k)/3
        up=v*(1 if c>prev else flat if c==prev else 0)
        dn=v*(1 if c<prev else flat if c==prev else 0)
        w=out[-25:]
        vr=100*(up+sum(b['up'] for b in w))/(dn+sum(b['dn'] for b in w) or 1e-12)
        ma=(c+sum(b['c'] for b in out[-4:]))/5
        out.append(dict(t=t,o=o,c=c,h=h,l=l,k=k,d=d,j=3*k-2*d,vr=vr,ma=ma,up=up,dn=dn))
    return out

