"""Read only the public Taiwan CDC RODS release. Never run any downloaded code."""
import csv, gzip, hashlib, io, json, re, sys, time
from datetime import datetime, timedelta
from pathlib import Path
from urllib.request import urlopen
from weekly import TZ, W, complete, first, label, parse, sunday, update

REPO='aakhmetz/taiwan-cdc-vintages'
FILE='RODS_Influenza_like_illness.csv'
TRAIN='64fd7848b6850e724915e7db9ddce116f3525c49b5e02628e559732168a795d8'
REFERENCE='58de405fcd8c738f91b555e84412a6efd8dc4c96d6b52b5b4dd3b48660cbd8e5'

def get(url,limit):
    for retry in range(3):
        try:
            with urlopen(url,timeout=25) as res:
                data=res.read(limit+1)
            if len(data)>limit: raise ValueError('Too large')
            return data
        except OSError:
            if retry==2:raise
            time.sleep(2)

def manifest(name):
    text=get(f'https://raw.githubusercontent.com/{REPO}/main/manifests/{name}.tsv',2000000).decode('utf-8-sig')
    return [r for r in csv.DictReader(io.StringIO(text),delimiter='\t') if r['file']==FILE]

def load(row):
    tag=row['release_tag']
    if not re.fullmatch(r'v[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{6}Z',tag) or row['asset']!=FILE+'.gz':
        raise ValueError('Invalid release identifier')
    packed=get(f'https://github.com/{REPO}/releases/download/{tag}/{FILE}.gz',3000000)
    with gzip.GzipFile(fileobj=io.BytesIO(packed)) as f:
        blob=f.read(9000001)
    digest=hashlib.sha256(blob).hexdigest()
    if len(blob)>9000000 or len(blob)!=int(row['bytes']) or digest!=row['sha256']:
        raise ValueError('Invalid release bytes')
    t=parse(blob)
    frozen=sorted((label(d),v) for d,v in t.items() if d<first(2024))
    if hashlib.sha256(json.dumps(frozen).encode()).hexdigest()!=TRAIN:
        raise ValueError('Historical training data changed')
    print('CDC archive',tag,label(max(t)),digest,flush=True)
    return blob,t

def validate(t,now):
    cutoff=sunday(now.date())-W
    if max(t)!=cutoff or not all(complete(t.get(cutoff-i*W)) for i in range(8)):
        raise ValueError('Stale or incomplete CDC archive')
    if any(not 0<n<100000 for i in range(8) for n in t[cutoff-i*W]):
        raise ValueError('Unexpected count')
    return label(cutoff)

def download():
    row,=manifest('latest')
    now=datetime.now(TZ)
    captured=datetime.fromisoformat(row['captured_utc'].replace('Z','+00:00'))
    if not timedelta(0)<=now-captured<timedelta(days=8):
        raise ValueError('Archive timestamp out of range')
    blob,t=load(row)
    week=validate(t,now)
    meta=dict(provider=REPO,tag=row['release_tag'],week=week,sha256=row['sha256'])
    Path('receipt.json').write_text(json.dumps(meta))
    Path('cdc.csv').write_bytes(blob)

def replay():
    # Historical integration test only. Never read or write the production ledger.
    history=manifest('index')
    ledger={}
    for tag in ['v2026-12-13T150215Z','v2026-12-15T020701Z','v2026-12-22T020731Z']:
        row,=[r for r in history if r['release_tag']==tag]
        blob,t=load(row)
        latest=max(t)
        # Simulated reference dates for testing the week rollover, not actual issues.
        clock=datetime.combine(latest+W+timedelta(days=3),datetime.min.time(),tzinfo=TZ)
        validate(t,clock)
        if ledger:
            try:validate(previous,clock)
            except ValueError:pass
            else:raise AssertionError('Stale release accepted')
        previous=t
        update(t,ledger,clock,row['sha256'])
        same=json.dumps(ledger)
        update(t,ledger,clock,row['sha256'])
        assert same==json.dumps(ledger)
    assert row['sha256']==REFERENCE
    assert sorted(ledger)==['2026-W50','2026-W51','2026-W52']
    assert [k for k,v in ledger.items() if 'actual' in v]==['2026-W50']
    assert ledger['2026-W50']['actual']==t[max(t)]
    print('REPLAY PASS: 3 releases, 3 simulated forecasts, 1 outcome, stale rejected and duplicates preserved')

if __name__=='__main__':
    replay() if sys.argv[1:]==['replay'] else download()
