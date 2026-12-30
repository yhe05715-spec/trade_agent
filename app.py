"""A-share research simulator. Python 3.10+, standard library."""
import csv, io, json, math, re, urllib.request
from datetime import date, datetime, timezone, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs
from html import escape

from market import snapshot, indicators
from strategies import rules
from engine import run
from harness import experiment

def table(rows):
    return '<table>'+''.join('<tr>'+''.join('<td>'+escape(str(c))+'</td>' for c in r)+'</tr>' for r in rows)+'</table>'
def report(code,money,end,rows,flat,source="local"):
    record=experiment(code,money,end,rows,flat,source)
    start=date.fromisoformat(record['start'])
    data=indicators(rows,flat)
    b=data[-1]
    result=record['full']
    info=f"{code} · {money:,.0f} 元 · {next(x['t'] for x in data if x['t']>=start)} 至 {b['t']} · 平盘权重 {flat} · VR {b['vr']:.2f}　K {b['k']:.2f}　D {b['d']:.2f}　J {b['j']:.2f}"
    html='<h2>'+info+'</h2>'+table([['策略','期末权益','收益','最大回撤','闭合笔数','胜率','余股','待执行']]+[r[0] for r in result])
    html+=f"<p>{escape(source)} · 实验 {record['id']} · 已保存到 runs/</p>"
    html+="<h2>时间切分验证 · 最后一年重置本金</h2>"
    html+=table([['策略','前两年收益','前两年回撤','前两年闭合','最后一年收益','最后一年回撤','最后一年闭合']]+record['split'])
    html+="<p>"+record['decision']+"</p><p>规则已参考过历史图表，时间切分仅作诊断。门槛为研究假设，不构成买卖建议。</p>"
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
        self.wfile.write((page.replace('TODAY',str((datetime.now(timezone(timedelta(hours=8)))-timedelta(hours=15)).date()))+body).encode())
    def do_GET(self): self.send('')
    def do_POST(self):
        try:
            q=parse_qs(self.rfile.read(min(1024,int(self.headers['Content-Length']))).decode())
            code=q['code'][0]; amount=float(q['money'][0]);end=date.fromisoformat(q['end'][0]);flat=float(q['flat'][0])
            if not re.fullmatch('[036][0-9]{5}',code) or not 0<amount<=1e10 or flat not in (0,.5): raise ValueError('请输入沪深股票代码和有效本金')
            source,rows=snapshot(code,end)
            self.send(report(code,amount,end,rows,flat,source))
        except Exception as e: self.send('无法回测，请检查输入或行情服务。'+escape(str(e)))
if __name__=='__main__':
    print('http://127.0.0.1:8765',flush=True)
    HTTPServer(('127.0.0.1',8765),Handler).serve_forever()
