"""Validate independent evidence and catch corruption, including a changed verdict."""
import json,copy
from suite import D,FAULTS,BASE,write,fingerprint
from incidents import check_report,generate,replay,reduce_schedule,VERSION
def read(key):return json.loads((D/(key+'.json')).read_text())
def verify(case):
    assert case['version']==VERSION
    check_report(case)
    minimal,trials=reduce_schedule(case['original'],case['bug'])
    assert case['minimal']==minimal and case['attempts']==trials
    for r in case['runs'].values():
        assert [e['action'] for e in r['trace'] if e['event']=='action']==minimal['actions']
        replies=[(e['logical'],e['message']['result']) for e in r['trace'] if e['event']=='response']
        assert replies==[(a['id'],a['result']) for a in sorted(r['history'],key=lambda x:x.get('end',1e9)) if 'end' in a]
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    caught=[]
    for f in FAULTS:
        case=read(f);verify(case)
        for key in ['checker','trace']:
            tampered=copy.deepcopy(case)
            if key=='trace':tampered['runs'][f]['trace'].pop()
            else:tampered['runs'][f]['checker']['status']='legal'
            try:verify(tampered)
            except AssertionError:caught.append(f+'-'+key)
            else:raise AssertionError('undetected corruption')
    report=read('schedules-full')
    assert report['fingerprint']==fingerprint()
    assert report['summary']['fixed']['legal']==10000
    for seed in (BASE,BASE+102,BASE+200,BASE+9999):
        s=generate(seed);full=replay(s,'fixed',True);full['trace']=[]
        assert full==replay(generate(seed))
    write(D/'audit.json',dict(corruption_detected=caught,detail_equivalence=4))
    print(caught)
