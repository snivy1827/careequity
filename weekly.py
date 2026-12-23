"""Generate a future-only Taiwan CDC forecast. Standard library, Python 3.10+."""
import csv, io, json, hashlib, math, sys, heapq, os
from pathlib import Path
from datetime import date, datetime, timezone, timedelta
from statistics import median

REGIONS=json.loads(Path('regions.json').read_text('utf8'))
C=list(REGIONS)
IDS=range(len(C))
LOW=sorted(IDS,key=lambda i:REGIONS[C[i]])[:6]
W=timedelta(days=7)
TZ=timezone(timedelta(hours=8))
AGES={'0~6','7~12','13~18','19~64','65+'}

def sunday(d):
    return d-timedelta(days=(d.weekday()+1)%7)

def first(y):
    return sunday(date(y,1,4))

def label(d):
    y=(d+timedelta(days=3)).year
    return f'{y}-W{1+(d-first(y)).days//7:02}'

def parse(blob):
    rows=csv.reader(io.StringIO(blob.decode('utf-8-sig')))
    if next(rows)[:5]!=['年','週','年齡別','縣市','類流感急診就診人次']:
        raise ValueError('CDC schema changed')
    table={}
    for y,w,a,c,n,*_ in rows:
        y,w=int(y),int(w)
        c=c.replace('台','臺')
        if y<2016 or c not in C:continue
        d=first(y)+(w-1)*W
        if d>=first(y+1) or w<1 or a not in AGES or not n.isdecimal():
            raise ValueError('Invalid CDC record')
        row=table.setdefault(d,{}).setdefault(c,{})
        if a in row:raise ValueError('Duplicate age group')
        row[a]=int(n)
    return {d:[sum(t[c].values()) if set(t.get(c,{}))==AGES else None for c in C] for d,t in table.items()}

def complete(a):
    return a is not None and all(n is not None for n in a) and sum(a)>0

def features(t,d,lag):
    h=[t.get(d-i*W) for i in range(lag+7,lag-1,-1)]
    if any(v is None for v in h):return None
    nat=[sum(n for n in v if n is not None) for v in h]
    if not median(nat):return None
    angle=2*math.pi*int(label(d)[-2:])/52
    out=[]
    for v in zip(*h):
        if None in v:
            out.append(None)
            continue
        base=median(v)
        scale=max(15,base)
        x=((v[-1]-base)/scale,(v[-1]-v[-2])/scale,.5*(v[-2]-v[-4])/scale,.12*math.log(scale),
           nat[-1]/median(nat)-1,(nat[-1]-nat[-2])/median(nat),.09*math.sin(angle),.09*math.cos(angle))
        out.append((x,v[-1],base,scale))
    return out

def issue(t,target,lag):
    train=[]
    for d in sorted(t):
        if d>=first(2024):continue
        h=features(t,d,lag)
        if h:
            for entry,actual in zip(h,t[d]):
                if entry and actual is not None:
                    x,last,base,scale=entry
                    train.append((x,(actual-last)/scale))
    if len(train)<5000:raise ValueError('Insufficient training data')
    query=features(t,target,lag)
    if not query or None in query:raise ValueError('Incomplete rolling window')
    forecasts=[]; gains=[]
    for x,last,base,scale in query:
        near=heapq.nsmallest(80,train,key=lambda pair:math.dist(pair[0],x))
        sample=[max(0,last+scale*z) for _,z in near]
        forecasts.append(round(median(sample),1))
        gains.append([sum(min(100,max(0,s-base-100*k)) for s in sample)/80 for k in range(10)])
    plans=[]
    for k in range(11):
        n=[0]*len(C)
        for j in range(10):
            i=max(LOW if j<k else IDS,key=lambda i:gains[i][n[i]])
            n[i]+=1
        plans.append(n)
    return dict(model='direct-knn80-v1',horizon=lag,forecast=forecasts,low=LOW,teams=plans,
                baseline=[r[1] for r in query],median8=[r[2] for r in query],examples=len(train))

def update(t,ledger,now,digest):
    current=sunday(now.date())
    cutoff=current-W
    target=current+W
    if not complete(t.get(cutoff)):
        raise ValueError('Expected complete prior CDC week '+label(cutoff)+'; keeping last publication')
    if target in t:raise ValueError('Future observations in source')
    key=label(target)
    stamp=now.isoformat(timespec='seconds')
    if ledger and max(ledger)>key:raise ValueError('Time regression')
    if key not in ledger:
        ledger[key]=dict(start=str(target),end=str(target+W-timedelta(days=1)),issued=stamp,
                         through=label(cutoff),source_sha256=digest,**issue(t,target,2))
    for k,item in ledger.items():
        d=date.fromisoformat(item['start'])
        if d<=cutoff and 'actual' not in item and complete(t.get(d)):
            item.update(actual=t[d],observed=stamp,actual_sha256=digest)
    return ledger

def render(ledger):
    template=Path('base.html').read_text('utf8')
    assert template.count('/*LIVE*/')==1
    combine='const ledger='+json.dumps(ledger,separators=(',',':'))+';\n'+Path('live.js').read_text('utf8')
    return template.replace('/*LIVE*/',combine).replace('</style>',Path('live.css').read_text('utf8')+'</style>')

if __name__=='__main__':
    blob=Path(sys.argv[1]).read_bytes()
    book=Path('archive.json')
    ledger=json.loads(book.read_text('utf8')) if book.exists() else {}
    now=datetime.now(TZ)
    data=parse(blob)
    digest=hashlib.sha256(blob).hexdigest()
    cutoff=sunday(now.date())-W
    if not all(complete(data.get(cutoff-i*W)) for i in range(8)):
        raise ValueError('Incomplete eight-week input')
    receipt=Path(sys.argv[1]).with_name('receipt.json')
    meta=dict(provider='Taiwan CDC',week=label(cutoff),sha256=digest)
    if receipt.exists():
        meta=json.loads(receipt.read_text('utf8'))
        assert meta['week']==label(cutoff) and meta['sha256']==digest
    key=label(cutoff+2*W)
    new=key not in ledger
    update(data,ledger,now,digest)
    if new:
        ledger[key]['source']=meta
        result='new'
    else:
        # Recompute for audit only. Never overwrite an issued forecast.
        check=issue(data,cutoff+2*W,2)['forecast']
        result='locked'
        meta=dict(meta,audit_matches=check==ledger[key]['forecast'],audit_total=round(sum(check),1))
        print('Audit forecast',key,'total',round(sum(check),1),'matches issued',check==ledger[key]['forecast'])
    meta=dict(meta,event=os.getenv('GITHUB_EVENT_NAME','local'),run=os.getenv('GITHUB_RUN_ID'),forecast_status=result)
    Path('source.json').write_text(json.dumps(dict(**meta,checked=now.isoformat(timespec='seconds')),indent=2)+'\n')
    html=render(ledger)
    book.write_text(json.dumps(ledger,indent=2)+'\n','utf8')
    Path('index.html').write_text(html,'utf8')
    print('Taiwan time',now,'target',max(ledger),'records',len(ledger),'scored',sum('actual' in v for v in ledger.values()))
