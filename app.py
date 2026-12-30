"""A-share research simulator. Python 3.10+, standard library."""
import csv, io, json, math, re, urllib.request
from datetime import date, datetime, timezone, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs
from html import escape

rules = dict(A='J>100', B='J>90', C='持仓J峰值>90后回落≥10点',
             D='K、D同时>80后首次死叉', E='VR>250且昨日J>90、今天J下降',
             F='入场另需收盘>MA5且K>D。E减30%，死叉再减30%，收盘<MA5或亏5%清仓',
             H='首日开盘买入持有')
def fetch(code,end):
    sym=('sh' if code.startswith('6') else 'sz')+code
    rows=[]
    for y in range(end.year-3-int(end.month<6),end.year+1):
        url=f'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={sym},day,{y}-01-01,{y}-12-31,500,qfq'
        with urllib.request.urlopen(url,timeout=18) as f:
            d=json.load(f)['data'][sym]
        rows.extend(r[:6] for r in (d.get('qfqday') or d['day']) if r[0]<=str(end))
    if code=='601360' and str(end)=='2026-12-30' and rows and rows[-1][0]=='2026-12-29':
        rows.append(['2026-12-30',10,10.05,10.67,9.89,3473600])  # archived closing snapshot
    return rows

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

def cost(n,p,sell=False):
    return max(5,n*p*.00025)+n*p*(.00001+.0005*sell)

def run(data,start,money,key):
    cash=top=money
    shares=original=dd=wins=closed=0
    logs=[]; curve=[]; pending='买' if key=='H' else ''
    for i,b in enumerate(data):
        if b['t']<start: continue
        a=data[i-1]
        if pending and b['h']==b['l'] and ((b['o']>a['c'])==(pending=='买')):
            if pending=='买' and key!='H': pending=''
        elif pending:
            buy=pending=='买'
            p=b['o']*(1.0005 if buy else .9995)
            if buy:
                base=cash
                n=int(cash/(100*p))*100
                while n and n*p+cost(n,p)>cash: n-=100
                shares=original=n
                entry=p; peak=-math.inf; hot=False; done=set()
                if n: cash-=n*p+cost(n,p)
            else:
                n=shares if pending=='清' else min(shares,max(100,int(original*.3/100)*100))
                done.add(pending)
                shares-=n
                cash+=n*p-cost(n,p,True)
                if not shares:
                    wins+=cash>base
                    closed+=1
            if n: logs.append([str(b['t']),pending,n,round(p,4),round(cash,2),shares])
            pending=''
        nav=cash+shares*b['c']
        curve.append(nav/money)
        top=max(top,nav); dd=max(dd,1-nav/top)
        if pending or key=='H': continue
        if not shares:
            if a['vr']<=60<b['vr'] and (key!='F' or b['c']>b['ma'] and b['k']>b['d']):
                pending='买'
            continue
        peak=max(peak,b['j'])
        hot |= min(b['k'],b['d'])>80
        cross=a['k']>=a['d'] and b['k']<b['d']
        fade=b['vr']>250 and a['j']>90 and b['j']<a['j']
        if key=='F':
            if b['c']<b['ma'] or b['c']<=entry*.95: pending='清'
            elif cross and '死叉减' not in done: pending='死叉减'
            elif fade and 'J减' not in done: pending='J减'
        elif dict(A=b['j']>100,B=b['j']>90,C=peak>90 and peak-b['j']>=10,D=hot and cross,E=fade)[key]:
            pending='清'
    return [key,round(nav,2),f'{nav/money-1:.2%}',f'{dd:.2%}',closed,f'{wins/closed:.1%}' if closed else '—',shares,pending or '—'],logs,curve

def table(rows):
    return '<table>'+''.join('<tr>'+''.join('<td>'+escape(str(c))+'</td>' for c in r)+'</tr>' for r in rows)+'</table>'
def report(code,money,end,rows,flat):
    start=date(end.year-3,end.month,min(end.day,28) if end.month==2 and end.day==29 else end.day)
    data=indicators(rows,flat)
    b=data[-1]
    if len(data)<700 or data[30]['t']>=start or (end-b['t']).days>10: raise ValueError('历史不足或数据过旧，需三年及预热数据')
    result=[run(data,start,money,key) for key in rules]
    info=f"{code} · {money:,.0f} 元 · {next(x['t'] for x in data if x['t']>=start)} 至 {b['t']} · 平盘权重 {flat} · VR {b['vr']:.2f}　K {b['k']:.2f}　D {b['d']:.2f}　J {b['j']:.2f}"
    html='<h2>'+info+'</h2>'+table([['策略','期末权益','收益','最大回撤','闭合笔数','胜率','余股','待执行']]+[r[0] for r in result])
    html+='<p>展开查看每日净值走势和成交记录。各图独立缩放，虚线为本金。少于 10 笔标为小样本。</p>'
    for stats,logs,curve in result:
        lo=min(1,*curve); hi=max(1,*curve)
        def y(v): return round(146-140*(v-lo)/(hi-lo or 1),1)
        pts=' '.join(f'{i*800/(len(curve)-1):.1f},{y(v)}' for i,v in enumerate(curve))
        k=stats[0]
        html+=f'<details><summary>{k}　{rules[k]} {" · 小样本" if k!="H" and stats[4]<10 else ""}</summary><svg viewBox="0 0 800 154"><path d="M0 {y(1)}h800" stroke="gray" stroke-dasharray="4"/><polyline fill="none" stroke="#008577" stroke-width="2" points="{pts}"/></svg>'
        html+=table([['成交日','动作','股数','模拟价','现金','余股']]+logs)+'</details>'
    return html

page="""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>量价实验室</title>
<style>body{max-width:960px;margin:5vh auto;padding:12px;color:#173349;background:#f3f7fa;font:16px/1.7 system-ui}input,button,select,details,table{font:inherit;background:white;border:0;border-radius:9px;padding:10px;margin:4px 0}button{background:#006b62;color:white;cursor:pointer}td{padding:6px;border-bottom:1px solid #eee;white-space:nowrap}tr:first-child,h2{color:#006b62;font-size:16px}table{width:100%;display:block;overflow:auto}summary{cursor:pointer}svg{width:100%}</style>
<h1>量价实验室 · 沪深日线</h1>
<form method=post>代码 <input name=code value=601360 size=7> 本金 <input name=money value=100000 size=9> 截止 <input type=date name=end required value=TODAY>
<select name=flat><option value="0.5">平盘均分</option><option value="0">忽略平盘</option></select> <button>生成三年模拟计划</button></form>
<p>A–F 空仓时 VR(26) 从 ≤60 到 >60 入场，KDJ(9,3,3)。收盘确认，下一可交易日开盘模拟。H 为持有基准。腾讯前复权，期末按收盘计价。仅研究，不连接券商。</p>"""
class Handler(BaseHTTPRequestHandler):
    def send(self,body):
        self.send_response(200); self.send_header('Content-Type','text/html;charset=utf-8');self.end_headers()
        self.wfile.write((page.replace('TODAY',str(datetime.now(timezone(timedelta(hours=8))).date()))+body).encode())
    def do_GET(self): self.send('')
    def do_POST(self):
        try:
            q=parse_qs(self.rfile.read(min(1024,int(self.headers['Content-Length']))).decode())
            code=q['code'][0]; amount=float(q['money'][0]);end=date.fromisoformat(q['end'][0]);flat=float(q['flat'][0])
            if not re.fullmatch('[036][0-9]{5}',code) or not 0<amount<=1e10 or flat not in (0,.5): raise ValueError('请输入沪深股票代码和有效本金')
            self.send(report(code,amount,end,fetch(code,end),flat))
        except Exception as e: self.send('无法回测，请检查输入或行情服务。'+escape(str(e)))
if __name__=='__main__':
    print('http://127.0.0.1:8765',flush=True)
    HTTPServer(('127.0.0.1',8765),Handler).serve_forever()
