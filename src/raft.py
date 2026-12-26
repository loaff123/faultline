"""Pure transition F(state,event) -> new state, outbox. Persist hard state before sending."""
from copy import deepcopy

def boot(node,hard=None):
    assert node in (0,1,2)
    return dict(id=node,hard=deepcopy(hard) if hard is not None else dict(term=0,vote=None,log=[(0,None)]),
                leader=None,role='follower',votes=set(),commit=0,applied=0,db={},results={},next={},match={},pending=set())

def transition(state,event):
    s=deepcopy(state);h=s['hard'];log=h['log'];me=s['id'];peers=[x for x in range(3) if x!=me]
    out=[]
    def send(to,kind,**data):
        out.append(dict(src=me,to=to,type=kind,term=h['term'],**deepcopy(data)))
    def step_down(term):
        if term>h['term']:
            h.update(term=term,vote=None)
        s.update(role='follower',leader=None,votes=set(),pending=set(),next={},match={})
    def replicate(i):
        start=s['next'][i]
        send(i,'append',prev=start-1,prior=log[start-1][0],entries=log[start:],commit=s['commit'])
    def heartbeat():
        for i in peers:replicate(i)
    def apply():
        while s['applied']<s['commit']:
            s['applied']+=1
            _,request=log[s['applied']]
            if request is None:continue
            rid,op,key,value,expected=request
            if rid not in s['results']:
                current=s['db'].get(key)
                if op=='get':answer=current
                else:
                    answer=op=='put' or current==expected
                    if answer:s['db'][key]=value
                s['results'][rid]=(request,answer)
            req,answer=s['results'][rid]
            if req!=request:raise ValueError('conflicting request ID')
            if rid in s['pending'] and s['role']=='leader':
                send('client','reply',id=rid,result=answer,index=s['applied'])
                s['pending'].remove(rid)
    def receive():
        kind=event['type']
        if kind=='election':
            if s['role']=='leader':return
            step_down(h['term']+1);h['vote']=me;s.update(role='candidate',votes={me})
            for i in peers:send(i,'vote',last=(log[-1][0],len(log)-1))
            return
        if kind=='tick':
            if s['role']=='leader':heartbeat()
            return
        if kind=='client':
            if s['role']!='leader':
                send('client','redirect',id=event['id'],leader=s['leader']);return
            req=tuple(event.get(k) for k in ('id','op','key','value','expected'))
            if req[1] not in ('put','get','cas'):raise ValueError('operation')
            if any(item and item[0]==req[0] and item!=req for _,item in log):raise ValueError('conflicting request ID')
            log.append((h['term'],req));s['pending'].add(req[0]);heartbeat();return
        who=event['src'];term=event['term']
        assert event['to']==me and who in peers
        if term>h['term']:step_down(term)
        if term<h['term']:
            if kind=='vote':send(who,'voted',yes=False)
            if kind=='append':send(who,'ack',ok=False,prev=event['prev'])
            return
        if kind=='vote':
            yes=h['vote'] in (None,who) and tuple(event['last'])>=(log[-1][0],len(log)-1)
            if yes:h['vote']=who
            send(who,'voted',yes=yes)
        elif kind=='voted' and s['role']=='candidate' and event['yes']:
            s['votes'].add(who)
            if len(s['votes'])>=2:
                s.update(role='leader',leader=me,next={i:len(log) for i in peers},match={i:0 for i in peers})
                log.append((h['term'],None));heartbeat()
        elif kind=='append':
            step_down(term);s['leader']=who
            prev=event['prev']
            if prev>=len(log) or log[prev][0]!=event['prior']:
                send(who,'ack',ok=False,prev=prev);return
            for j,entry in enumerate(event['entries'],prev+1):
                if j<len(log) and log[j][0]!=entry[0]:
                    assert j>s['commit'],'overwrite committed entry'
                    del log[j:]
                if j==len(log):log.append(deepcopy(entry))
                else:assert log[j]==entry
            last=prev+len(event['entries'])
            s['commit']=max(s['commit'],min(last,event['commit']));apply()
            send(who,'ack',ok=True,last=last,prev=prev)
        elif kind=='ack' and s['role']=='leader':
            if not event['ok']:
                if s['next'][who]==event['prev']+1:
                    s['next'][who]=max(s['match'][who]+1,1,event['prev'])
                    replicate(who)
                return
            last=event['last'];assert last<len(log)
            s['match'][who]=max(s['match'][who],last)
            s['next'][who]=s['match'][who]+1
            # Any one additional replica makes a majority for this fixed 3-node cluster.
            if last>s['commit'] and log[last][0]==h['term']:
                s['commit']=last;apply();heartbeat()
    receive()
    assert s['applied']==s['commit']<len(log)
    return s,out
