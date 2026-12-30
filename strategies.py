rules = dict(A='J>100', B='J>90', C='持仓J峰值>90后回落≥10点',
             D='K、D同时>80后首次死叉', E='VR>250且昨日J>90、今天J下降',
             F='入场另需收盘>MA5且K>D。E减30%，死叉再减30%，收盘<MA5或亏5%清仓',
             H='首日开盘买入持有')

def enter(key,a,b):
    return a['vr']<=60<b['vr'] and (key!='F' or b['c']>b['ma'] and b['k']>b['d'])

def exit_signal(key,a,b,peak,hot,entry,done):
    pending=''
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
    return peak,hot,pending
