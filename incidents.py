"""Discover a failure, minimize its external schedule and verify both variants from reset."""
from src.sim import replay,generate,FAULTS,VERSION
from suite import BASE,write,D
from pathlib import Path
import json,sys
def witness(s,bug):
    bad=replay(s,bug)
    if not bad['triggers'] or bad['checker']['status']!='violation':return False
    good=replay(s)
    if good['checker']['status']!='legal':return False
    rows=bad['history']
    if bug=='retry':
        return bool(bad['checker'].get('conflicting_replies'))
    if not any('end' in w and w['op']=='put' and g['op']=='get' and 'end' in g and g['start']>w['end'] and g['key']==w['key'] and g['result']!=w['value'] for w in rows for g in rows):return False
    if bug=='early':
        return any('end' in w and w['op']=='put' and w['key']=='parcel' and all(n['db'].get(w['key'])!=w['value'] for n in bad['final']) for w in rows)
    return any(t['id']==g['id'] and 'end'in g for g in rows for t in bad['triggers'])
def remove(s,i):
    return dict(s,actions=s['actions'][:i]+s['actions'][i+1:])
def reduce_schedule(s,bug):
    trials=[]
    while True:
        for i in sorted(range(len(s['actions'])),key=lambda j:s['actions'][j]['kind']!='client'):
            test=remove(s,i);ok=witness(test,bug)
            trials.append(dict(removed=s['actions'][i],retained=ok,size=len(test['actions'])))
            if ok:s=test;break
        else:break
    assert all(not witness(remove(s,i),bug) for i in range(len(s['actions'])))
    return s,trials
def discover(bug):
    first=BASE+100*FAULTS.index(bug)
    for seed in range(first,first+100):
        s=generate(seed)
        if not witness(s,bug):continue
        m,log=reduce_schedule(s,bug)
        # A collision should remain legible even after removing redundant actions.
        if not any('end' in z for z in replay(m)['history']):continue
        return dict(version=VERSION,bug=bug,seed=seed,original=s,minimal=m,attempts=log,
                    originalRuns={b:replay(s,b,True) for b in (bug,'fixed')},
                    runs={b:replay(m,b,True) for b in (bug,'fixed')})
    raise ValueError('No witness in declared seed window: '+bug)
def check_report(data):
    bug=data['bug'];s=data['minimal']
    assert data['original']==generate(data['seed'])
    assert witness(s,bug)
    for key,kind in [('original','originalRuns'),('minimal','runs')]:
        for b in (bug,'fixed'):
            again=replay(data[key],b,True)
            assert json.loads(json.dumps(again))==data[kind][b]
    assert not any(witness(remove(s,i),bug) for i in range(len(s['actions'])))
    print(bug,data['seed'],len(data['original']['actions']),'->',len(s['actions']))
    for b,r in data['runs'].items():
        print(b,r['checker']['status'],[(o['id'],o.get('result','?')) for o in r['history']])
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    for bug in FAULTS:
        path=D/(bug+'.json')
        if '--discover' in sys.argv:write(path,discover(bug))
        check_report(json.loads(path.read_text()))
