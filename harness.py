"""Bounded research runner. No broker or generated-code execution."""
import json
import math
import re
import sys
from datetime import date, datetime, timezone, timedelta
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

from engine import run
from market import indicators
from strategies import rules

ROOT = Path(__file__).resolve().parent
POLICY = {'min_train': 5, 'min_check': 3, 'max_drawdown': .20}


def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, allow_nan=False).encode()).hexdigest()


def years_back(day, n):
    try:
        return day.replace(year=day.year-n)
    except ValueError:
        return day.replace(year=day.year-n, day=28)


def select(train):
    eligible = [s for s in train if s[0] != 'H' and s[4] >= POLICY['min_train']
                and float(s[3][:-1])/100 <= POLICY['max_drawdown']
                and s[1] > train[-1][1]]
    return max(eligible, key=lambda s:s[1])[0] if eligible else None


def experiment(code, money, end, rows, flat=.5, source='local', directory=ROOT/'runs'):
    if not re.fullmatch('[036][0-9]{5}', code) or not 0 < money <= 1e10 or flat not in (0,.5):
        raise ValueError('参数无效')
    now = datetime.now(timezone(timedelta(hours=8)))
    if end > now.date() or (end == now.date() and now.hour < 15):
        raise ValueError('请选择已收盘日期')
    start, cut = years_back(end,3), years_back(end,1)
    data = indicators(rows,flat)
    before = [b for b in data if b['t'] < cut]
    if (not data or not 0 <= (end-data[-1]['t']).days <= 10
            or len([b for b in before if b['t'] < start]) < 30
            or sum(b['t'] >= start for b in before) < 400 or len(data)-len(before)<200
            or any(b['t'].weekday()>4 for b in data)):
        raise ValueError('行情过期、越界或覆盖不足')
    train = [run(before,start,money,k)[0] for k in rules]
    candidate = select(train)
    check = [run(data,cut,money,k)[0] for k in rules]
    full = [run(data,start,money,k) for k in rules]
    split = [[a[0],*a[2:5],*b[2:5]] for a,b in zip(train,check)]
    decision = '前两年无策略同时满足闭合≥5笔、回撤≤20%、跑赢持有。'
    if candidate:
        s = next(s for s in check if s[0]==candidate)
        failures = []
        if s[4] < POLICY['min_check']: failures.append('闭合不足3笔')
        if float(s[3][:-1])/100 > POLICY['max_drawdown']: failures.append('回撤超过20%')
        if s[1] <= max(money,check[-1][1]): failures.append('未同时盈利并跑赢持有')
        decision = f'前两年筛选 {candidate}，最后一年' + ('未通过：'+'、'.join(failures) if failures else '通过研究门槛')
    versions = {p:sha256((ROOT/p).read_bytes()).hexdigest()
                for p in ('market.py','engine.py','strategies.py','harness.py')}
    spec = dict(code=code,money=money,end=str(end),flat=flat,source=source,
                versions=versions,policy=POLICY,data_hash=digest(rows))
    record = dict(id=digest(spec),spec=spec,start=str(start),cut=str(cut),rows=rows,
                  train=train,candidate=candidate,check=check,full=full,split=split,decision=decision)
    if directory is not None:
        directory.mkdir(exist_ok=True,parents=True)
        target = directory/(record['id']+'.json')
        with NamedTemporaryFile('w',dir=directory,delete=False,encoding='utf8') as f:
            json.dump(record,f,ensure_ascii=False,allow_nan=False)
        Path(f.name).replace(target)
    return record


def replay(path):
    old = json.loads(Path(path).read_text(encoding='utf8'))
    s = old['spec']
    new = experiment(s['code'],s['money'],date.fromisoformat(s['end']),old['rows'],
                     s['flat'],s['source'],None)
    if digest(old) != digest(new):
        raise ValueError('复现失败，请检查代码版本、数据和结果')
    return new['decision']


if __name__=='__main__':
    print(replay(sys.argv[1]))
