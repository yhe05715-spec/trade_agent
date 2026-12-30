import math
from strategies import enter, exit_signal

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
            if enter(key,a,b): pending='买'
            continue
        peak,hot,pending=exit_signal(key,a,b,peak,hot,entry,done)
    return [key,round(nav,2),f'{nav/money-1:.2%}',f'{dd:.2%}',closed,f'{wins/closed:.1%}' if closed else '—',shares,pending or '—'],logs,curve

