"""Deterministic shards. Each worker owns one output. Never treats timeouts as safety passes."""
from src.sim import generate,replay,FAULTS,VERSION
from collections import Counter
from hashlib import sha256
from pathlib import Path
import argparse, json,time,platform,sys
from concurrent.futures import ProcessPoolExecutor
BASE=920000
D=Path('experiments')
def fingerprint():
    h=sha256()
    for p in sorted([*Path('src').glob('*.py'),Path('suite.py'),Path('SEMANTICS.md')]):h.update(p.read_bytes())
    return h.hexdigest()
def write(path,obj):
    tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(obj,sort_keys=True,separators=(',',':')));tmp.replace(path)
def shard(args):
    first,fp,resume=args
    dest=D/'shards'/f'{first}.json'
    if resume and dest.exists():
        prev=json.loads(dest.read_text())
        if prev['fingerprint']==fp and len(prev['rows'])==(200 if first<BASE+300 else 100):return prev
    rows=[];t=time.monotonic()
    for seed in range(first,first+100):
        schedule=generate(seed)
        variants=['fixed']
        if seed<BASE+300:variants.append(FAULTS[(seed-BASE)//100])
        for variant in variants:
            try:
                r=replay(schedule,variant)
                rows.append(dict(seed=seed,variant=variant,status=r['checker']['status'],progress=r['progress'],converged=r['converged'],
                                 pending=sum('end' not in x for x in r['history']),stats=r['stats'],states=r['checker']['states'],triggers=len(r['triggers'])))
            except TimeoutError as e:rows.append(dict(seed=seed,variant=variant,status='timeout',reason=str(e)))
            except Exception as e:
                write(D/f'failure-{seed}-{variant}.json',dict(input=schedule,reason=repr(e)))
                raise
    obj=dict(first=first,fingerprint=fp,rows=rows,seconds=time.monotonic()-t)
    write(dest,obj);return obj
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    ap=argparse.ArgumentParser();ap.add_argument('--full',action='store_true');ap.add_argument('--resume',action='store_true')
    args=ap.parse_args();n=10000 if args.full else 100
    fp=fingerprint();(D/'shards').mkdir(exist_ok=True)
    t=time.monotonic()
    with ProcessPoolExecutor(max_workers=4) as pool:
        blocks=list(pool.map(shard,[(s,fp,args.resume) for s in range(BASE,BASE+n,100)]))
    summary={};events=Counter()
    for b in blocks:
        for r in b['rows']:
            c=summary.setdefault(r['variant'],Counter(legal=0,violation=0,unknown=0,timeout=0,failedRecovery=0,pendingAttempts=0))
            c[r['status']]+=1;c['pendingAttempts']+=r.get('pending',0)
            if not r.get('progress') or not r.get('converged'):c['failedRecovery']+=1
            if r['variant']=='fixed':events.update(r.get('stats',{}))
    result=dict(version=VERSION,python=platform.python_version(),seeds=[BASE,BASE+n-1],summary=summary,events=events,
                seconds=time.monotonic()-t,workers=4,fingerprint=fp,shards=len(blocks),resume=args.resume)
    write(D/('schedules-full.json' if args.full else 'schedules-quick.json'),result)
    print(json.dumps(result,indent=2))
    assert summary['fixed']['legal']==n and not summary['fixed']['failedRecovery']
    assert all(not c['timeout'] and not c['unknown'] for c in summary.values())
    if args.full:assert sum(c['violation']>0 for c in summary.values())>=2
