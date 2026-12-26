"""Finite KV linearizability checker. No simulator or server imports."""
from dataclasses import dataclass, replace
import json, argparse

@dataclass(frozen=True)
class Call:
    id: str
    start: int
    end: int | None
    op: str
    key: str
    value: str | None
    expected: str | None
    result: str | bool | None

def require(value, reason):
    if not value:
        raise ValueError(reason)

def normalize(attempts):
    requests, events, conflicting = {}, set(), set()
    require(type(attempts) is list, 'expected JSON array')
    def text(t):
        return type(t) is str and len(t)>0
    for row in attempts:
        require(type(row) is dict and {'id','op','key','start'} <= row.keys(), 'missing fields')
        a=Call(**{k:row.get(k) for k in Call.__annotations__})
        require(text(a.id) and text(a.key), 'id and key must be nonempty strings')
        require(a.op in ('get','put','cas'), 'unknown operation')
        require((a.value is None if a.op=='get' else text(a.value)), 'bad value')
        require(a.expected is None or a.op=='cas' and text(a.expected), 'bad expected')
        require(a.op!='cas' or 'expected' in row, 'CAS needs expected')
        require((a.end is not None)==('result' in row), 'end/result must be paired')
        require('timeout' not in row or (a.end is None and row['timeout'] is not None), 'timeout must be unknown')
        for i,tick in enumerate([a.start,a.end,row.get('timeout')]):
            if i and tick is None:
                continue
            require(type(tick) is int and tick>=0 and tick not in events and (not i or tick>a.start), 'invalid event order')
            events.add(tick)
        if a.end is not None:
            require((a.result is None or text(a.result)) if a.op=='get' else type(a.result) is bool, 'bad result type')
        old=requests.get(a.id)
        if old is None:
            requests[a.id]=a
            continue
        require((old.op,old.key,old.value,old.expected)==(a.op,a.key,a.value,a.expected), 'ID collision')
        if old.end is not None and a.end is not None and old.result!=a.result:
            conflicting.add(a.id)
        first=a if old.end is None or a.end is not None and a.end<old.end else old
        requests[a.id]=replace(first,start=min(old.start,a.start))
    return list(requests.values()),sorted(conflicting)

def sequential(db,a):
    previous=db.get(a.key)
    if a.op=='get':
        return db,previous
    success=a.op=='put' or a.expected==previous
    return (db|{a.key:a.value} if success else db),success

def check(attempts,budget=50000):
    require(type(budget) is int and budget>=0,'bad budget')
    calls,bad=normalize(attempts)
    if bad:
        return dict(status='violation',conflicting_replies=bad,states=0)
    if len(calls)>18:
        return dict(status='unknown',reason='operation limit',states=0)
    must=sum(1<<j for j,a in enumerate(calls) if a.end is not None)
    predecessors=[sum(1<<i for i,a in enumerate(calls) if a.end is not None and a.end<b.start) for b in calls]
    refuted=set()
    states=0
    def dfs(mask,db):
        nonlocal states
        token=(mask,tuple(sorted(db.items())))
        if token in refuted:
            return None
        if states>=budget:
            raise TimeoutError
        states+=1
        if mask&must==must:
            return []
        for j,a in enumerate(calls):
            if mask>>j&1 or predecessors[j]&~mask:
                continue
            nxt,value=sequential(db,a)
            if a.end is not None and a.result!=value:
                continue
            rest=dfs(mask|1<<j,nxt)
            if rest is not None:
                return [dict(id=a.id,result=value,pending=a.end is None)]+rest
        refuted.add(token)
        return None
    try:
        witness=dfs(0,{})
    except TimeoutError:
        return dict(status='unknown',reason='budget',states=states)
    if witness is None:
        return dict(status='violation',states=states)
    used={a['id'] for a in witness}
    return dict(status='legal',states=states,witness=witness,omitted=[a.id for a in calls if a.id not in used])

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('history')
    parser.add_argument('--budget',type=int,default=50000)
    args=parser.parse_args()
    with open(args.history) as f:
        print(json.dumps(check(json.load(f),args.budget),indent=2))
