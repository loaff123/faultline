"""Permutation oracle for single-attempt logical histories. No checker internals."""
from itertools import permutations,product
from collections import Counter
from pathlib import Path
from hashlib import sha256
import json,sys
from src.check import check
assert __debug__
assert sha256(Path('SEMANTICS.md').read_bytes()).hexdigest()==Path('deps/semantics.sha256').read_text().split()[0]

def oracle(rows):
    ids=range(len(rows))
    required={j for j in ids if 'end' in rows[j]}
    for length in range(len(required),len(rows)+1):
        for order in permutations(ids,length):
            if not required.issubset(order):
                continue
            if any(rows[l].get('end',float('inf')) < rows[k]['start'] for i,k in enumerate(order) for l in order[i+1:]):
                continue
            db={}
            for j in order:
                a=rows[j];k=a['key'];r=db.get(k)
                if a['op']=='put':
                    db[k]=a['value'];r=True
                elif a['op']=='cas':
                    r=r==a['expected']
                    if r:db[k]=a['value']
                if 'end' in a and r!=a['result']:
                    break
            else:
                return 'legal'
    return 'violation'

def get(id,start,end,r,key='x'):
    return dict(id=id,start=start,end=end,result=r,op='get',key=key)
def put(id,start,end,key='x'):
    return dict(id=id,start=start,end=end,result=True,op='put',key=key,value='A')
def pending(a):
    return {k:v for k,v in a.items() if k not in ('end','result')}
w=put('w',0,1)
lost=[w,get('r',2,3,None)]
t=[dict(pending(w),timeout=1),get('r',2,3,'A')]
cas=dict(w,op='cas',expected=None)
cases={
'lost_acknowledged':(lost,'violation'),
'overlap':([put('p',0,3),get('g',1,2,None)],'legal'),
'pending_required':(t,'legal'),
'pending_cannot_repair_prior_read':([get('g',0,1,'A'),pending(put('p',2,3))],'violation'),
'pending_omitted':([get('g',0,1,None),pending(put('p',2,3))],'legal'),
'retry_cas':([cas,dict(cas,start=2,end=3),get('g',4,5,'A')],'legal'),
'retry_conflicting':([cas,dict(cas,start=2,end=3,result=False)],'violation'),
'retry_after_timeout':(t+[put('w',4,5)],'legal'),
'failed_cas':([w,dict(cas,id='z',start=2,end=3,result=False,value='B'),get('g',4,5,'A')],'legal'),
'other_key':([w,get('g',2,3,None,'y')],'legal'),
'empty':([],'legal')}
answers={}
for name,(rows,want) in cases.items():
    out=check(rows)
    assert out['status']==want,(name,out)
    answers[name]=out
    if name in ('pending_required','lost_acknowledged'):
        Path('experiments/'+name+'.json').write_text(json.dumps(rows,indent=2))
assert answers['pending_required']['witness'][0]['pending']
assert check(lost,1)['status']=='unknown'
assert check([pending(put(str(i),i,i+1)) for i in range(19)])['status']=='unknown'
for invalid in ([w,dict(w,value='B',start=2,end=3)],[dict(w,result=1)],[dict(w,timeout=2)],[dict(w,start=1)],[dict(w,end=None)]):
    try:check(invalid)
    except ValueError:continue
    raise AssertionError(invalid)
# Exhaust every start/response interleaving (modulo invocation renaming),
# every pending mask, and every combination of five single-key commands/replies.
counts=Counter()
ops=[dict(w),get('r',0,1,None),get('r',0,1,'A'),cas,dict(cas,result=False)]
for n in range(1,4 if '--full' in sys.argv else 3):
    for perm in permutations(range(2*n)):
        if not all(perm[2*i]<perm[2*i+1] for i in range(n)) or list(perm[::2])!=sorted(perm[::2]):
            continue
        for commands in product(ops,repeat=n):
            for mask in range(1<<n):
                rows=[dict(pending(op) if mask>>j&1 else op,id=str(j),start=perm[2*j],**({} if mask>>j&1 else {'end':perm[2*j+1]})) for j,op in enumerate(commands)]
                actual=check(rows)['status'];wanted=oracle(rows)
                if actual!=wanted:
                    Path('experiments/disagreement.json').write_text(json.dumps(rows));raise AssertionError((actual,wanted))
                counts[actual]+=1
report={'label':'checker only, no protocol schedules','manual':answers,'malformed_rejected':5,'unknown_controls':2,'oracle':dict(counts),'comparisons':sum(counts.values())}
Path('experiments/'+('full' if '--full' in sys.argv else 'quick')+'.json').write_text(json.dumps(report,indent=2))
print(report['comparisons'],counts)
