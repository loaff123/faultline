"""Local deterministic event lab. The native transport never imports the fault adapter."""
from heapq import heappush,heappop
from collections import Counter
from random import Random
from copy import deepcopy
from .raft import transition,boot
from .check import check

VERSION='0.2'
NODES=range(3)
FAULTS=('early','stale','retry')
LIMIT=2000
HORIZON=200

def generate(seed):
    """Generate external inputs only. Roles, log results and client replies are never assigned."""
    rng=Random(seed); a,b,c=rng.sample(range(3),3)
    actions=[]
    def add(t,kind,node,**kw):actions.append(dict(t=t,kind=kind,node=node,**kw))
    def op(t,node,verb,rid,value=None,expected=None,key='parcel'):
        kw=dict(op=verb,id=rid,key=key)
        if verb!='get':kw['value']=value
        if verb=='cas':kw['expected']=expected
        add(t,'client',node,**kw)
    add(0,'elect',a)
    for j in range(rng.randint(1,4)):
        add(rng.randint(3,50),rng.choice(['delay','drop','duplicate']),rng.randrange(3),until=rng.randint(51,73),dst=rng.randrange(3),extra=rng.randint(4,11))
    if rng.random()<.65:op(rng.randint(5,11),a,'put','aux','ok',key='audit')
    when=rng.randint(14,22)
    if rng.random()<.83:add(when,'isolate',a)
    if rng.random()<.84:add(when+rng.randint(2,7),'elect',b)
    if rng.random()<.35:
        down=rng.choice((a,c))
        add(when+9,'crash',down);add(when+rng.randint(16,36),'recover',down)
    value=rng.choice(['north','south','east'])
    node=rng.choice((a,b))
    op(when+rng.randint(7,16),node,'put','w',value)
    if rng.random()<.7:
        target=rng.choice((a,b))
        op(when+rng.randint(18,27),target,'cas','cx','sealed',key='seal')
        op(when+rng.randint(31,40),target,'cas','cx','sealed',key='seal')
    op(when+rng.randint(33,44),rng.choice((a,b,c)),'get','r')
    if rng.random()<.65:op(when+45,rng.choice((a,b)),'get','r2')
    add(rng.randint(70,84),'heal',a)
    # A fixed external final request. Its router targets the highest-term live leader.
    op(164,'route','get','probe')
    return dict(seed=seed,actions=sorted(actions,key=lambda x:x['t']))

class Lab:
    def __init__(self,schedule,bug='fixed',detail=False):
        assert bug in ('fixed',*FAULTS)
        self.rng=Random(schedule['seed']);self.bug=bug;self.detail=detail
        self.nodes=[boot(i) for i in NODES];self.disk=[s['hard'] for s in self.nodes]
        self.active=set(NODES);self.cut=set();self.filters=[]
        self.q=[];self.count=0;self.clock=0;self.now=0;self.eventNo=0
        self.history=[];self.trace=[];self.triggers=[];self.stats=Counter()
        self.deadlines=[self.rng.randint(26,40) for i in NODES]
        self.leaders={};self.committed={};self.replies={};self.alias={}
        for item in schedule['actions']:self.queue(item['t'],'external',item)
        self.queue(92,'stabilize',{})
        for t in range(1,HORIZON+1):self.queue(t,'timer',{})
    def queue(self,t,k,v):
        self.count+=1;heappush(self.q,(t,self.count,k,v))
    def stamp(self):
        self.clock+=1
        return self.now*10000+self.clock
    def record(self,k,**data):
        if self.detail:self.trace.append(dict(t=self.now,event=k,**data))
    def trigger(self,**fields):
        self.triggers.append(dict(t=self.now,fault=self.bug,**fields))
    def route(self):
        return max((i for i in self.active if self.nodes[i]['role']=='leader'),key=lambda i:self.disk[i]['term'],default=-1)
    def send(self,m):
        a,b=m['src'],m['to']
        if b=='client':
            if m['type']=='reply':self.queue(self.now+1,'answer',m)
            return
        self.stats['sent']+=1
        delay=1;copies=1
        if a in self.cut or b in self.cut:
            self.stats['partition_drop']+=1;self.record('blocked',message=m);return
        for rule in self.filters:
            if rule['node']==a and rule['dst']==b and self.now<rule['until']:
                kind=rule['kind'];self.stats[kind]+=1
                if kind=='drop':self.record('drop',message=m);return
                if kind=='duplicate':copies=2
                if kind=='delay':delay+=rule['extra']
        for j in range(copies):
            self.queue(self.now+delay+2*j,'packet',(self.now,m))
    def advance(self,i,e):
        if i not in self.active:return
        before=self.nodes[i];term=before['hard']['term']
        if e['type']=='client' and before['role']=='leader':
            rid=e['id']
            if self.bug=='stale' and e['op']=='get' and i in self.cut:
                self.trigger(id=rid,node=i,reason='local read while isolated')
                self.send(dict(type='reply',src=i,to='client',term=term,id=rid,result=before['db'].get(e['key']),index=before['applied']))
                return
            if self.bug=='retry' and rid in before['results'] and e['op']=='cas':
                self.trigger(id=rid,node=i,reason='lost deduplication on retry')
                alias=rid+'@'+str(self.now);self.alias[alias]=rid;e=dict(e,id=alias)
        s,mail=transition(before,e)
        self.nodes[i]=s;self.disk[i]=s['hard']
        if e['type']=='client' and self.bug=='early' and e['op']=='put' and s['role']=='leader':
            # A real append happened, but the reply is released before any replication.
            s['pending'].discard(e['id'])
            self.trigger(id=e['id'],node=i,reason='reply before majority',index=len(s['hard']['log'])-1)
            mail.append(dict(type='reply',src=i,to='client',term=term,id=e['id'],result=True,index=len(s['hard']['log'])-1))
        if e['type']=='election' or (e['type']=='append' and e['term']>=term) or any(m.get('yes') for m in mail):
            self.deadlines[i]=self.now+self.rng.randint(25,39)
        if s['role']=='leader':
            assert self.leaders.setdefault(s['hard']['term'],i)==i,'two leaders'
        for j in range(before['commit']+1,s['commit']+1):
            v=s['hard']['log'][j];assert self.committed.setdefault(j,v)==v,'conflicting commit'
        if self.detail and (before['role']!=s['role'] or before['commit']!=s['commit'] or before['hard']!=s['hard']):
            self.record('state',node=i,role=s['role'],commit=s['commit'],hard=s['hard'],db=s['db'])
        for m in mail:self.send(m)
    def external(self,a):
        k,i=a['kind'],a['node']
        if i=='route':i=self.route()
        self.record('action',action=a,target=i)
        if k=='elect':self.advance(i,dict(type='election'))
        elif k=='isolate':self.cut.add(i)
        elif k=='heal':self.cut.clear();self.filters.clear()
        elif k=='crash':self.active.discard(i)
        elif k=='recover':
            if i not in self.active:
                self.nodes[i]=boot(i,self.disk[i]);self.active.add(i);self.deadlines[i]=self.now+self.rng.randint(25,39)
        elif k in ('drop','duplicate','delay'):self.filters.append(a)
        elif k=='client':
            data={k:v for k,v in a.items() if k not in ('t','kind','node')}
            row=dict(data,start=self.stamp());self.history.append(row)
            self.queue(self.now+14,'timeout',row)
            self.advance(i,dict(data,type='client'))
        else:raise ValueError(k)
    def run(self):
        while self.q:
            self.now,self.eventNo,k,v=heappop(self.q)
            if self.now>HORIZON:break
            self.stats['events']+=1
            if self.stats['events']>LIMIT:raise TimeoutError('event budget')
            if k=='external':self.external(v)
            elif k=='stabilize':
                self.cut.clear();self.filters.clear()
                for i in sorted(set(NODES)-self.active):self.external(dict(kind='recover',node=i,t=self.now))
                self.record('reliable')
            elif k=='packet':
                start,m=v;i=m['to']
                if i in self.active and i not in self.cut and m['src'] not in self.cut:
                    self.record('deliver',sent=start,message=m);self.advance(i,m)
                else:self.record('lost',sent=start,message=m)
            elif k=='timer':
                for i in sorted(self.active):
                    if self.nodes[i]['role']=='leader':
                        if self.now%10==0:self.advance(i,dict(type='tick'))
                    elif self.now>=self.deadlines[i]:
                        self.record('deadline',node=i);self.advance(i,dict(type='election'))
            elif k=='answer':
                rid=self.alias.get(v['id'],v['id'])
                row=next((r for r in self.history if r['id']==rid and 'end' not in r and 'timeout' not in r),None)
                if row is not None:
                    row.update(end=self.stamp(),result=v['result']);self.record('response',message=v,logical=rid)
            elif k=='timeout' and 'end' not in v:
                v['timeout']=self.stamp();self.record('timeout',id=v['id'])
        result=check(self.history)
        progress=any(a['id']=='probe' and 'end'in a for a in self.history)
        converged=all(n['db']==self.nodes[0]['db'] and n['hard']['log']==self.disk[0]['log'] and n['commit']==len(n['hard']['log'])-1 for n in self.nodes)
        return dict(history=self.history,checker=result,trace=self.trace,progress=progress,converged=converged,
                    final=[dict(role=n['role'],hard=n['hard'],commit=n['commit'],db=n['db']) for n in self.nodes],
                    stats=dict(self.stats),triggers=self.triggers)
def replay(s,bug='fixed',detail=False):
    return Lab(s,bug,detail).run()
