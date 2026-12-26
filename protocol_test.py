from src.raft import boot,transition
import json,unittest
from copy import deepcopy
from pathlib import Path

class Cluster:
    def __init__(self):
        self.nodes=[boot(i) for i in range(3)]
        self.disk=[deepcopy(n['hard']) for n in self.nodes]
        self.q=[];self.replies=[];self.cut=set()
    def post(self,i,kind,**kwargs):
        old=self.nodes[i]
        new,mail=transition(old,dict(type=kind,**kwargs))
        assert old['hard']==self.disk[i]
        self.disk[i]=deepcopy(new['hard'])
        self.nodes[i]=new
        self.q.extend(mail)
    def drain(self,drop=False):
        for _ in range(256):
            if not self.q:return
            m=self.q.pop(0);a=m['src'];b=m['to']
            if b=='client':
                if not drop and m['type']=='reply':self.replies.append(m)
            elif a not in self.cut and b not in self.cut:
                self.post(b,m.pop('type'),**m)
        raise AssertionError('network failed to quiesce')
    def elect(self,i):
        self.post(i,'election');self.drain();assert self.nodes[i]['role']=='leader'
    def client(self,i,id,op='put',value='A',expected=None,drop=False):
        self.post(i,'client',id=id,op=op,key='x',value=None if op=='get' else value,expected=expected)
        self.drain(drop)
    def restart(self,i):
        self.nodes[i]=boot(i,self.disk[i])

class Core(unittest.TestCase):
    def setUp(self):
        self.c=c=Cluster();c.elect(0)
    def test_minority_never_replies(self):
        c=self.c;c.cut={1,2};c.client(0,'w');c.client(0,'r','get')
        self.assertFalse(c.replies);self.assertEqual(c.nodes[0]['db'],{})
    def test_old_leader_conflict(self):
        c=self.c;c.cut={0};c.client(0,'lost');c.elect(1);c.client(1,'new',value='B')
        c.cut.clear();c.post(1,'tick');c.drain()
        self.assertEqual(c.nodes[0]['role'],'follower')
        self.assertEqual([n['db'] for n in c.nodes],[{'x':'B'}]*3)
        self.assertTrue(all(n['log']==c.disk[1]['log'] for n in c.disk))
    def test_vote_survives(self):
        c=self.c;c.restart(1)
        c.post(1,'vote',to=1,src=2,last=(99,99),term=1)
        self.assertFalse(c.q[-1]['yes'])
    def test_retry_cas(self):
        c=self.c;c.client(0,'cas','cas');c.client(0,'cas','cas')
        self.assertEqual([m['result'] for m in c.replies],[True,True])
    def test_crash_before_delivery(self):
        c=self.c;c.client(0,'w','cas',drop=True);c.restart(0);c.elect(2);c.client(2,'w','cas')
        self.assertTrue(c.replies[0]['result']);self.assertEqual(c.nodes[2]['db'],{'x':'A'})
    def test_restart_everyone(self):
        c=self.c;c.client(0,'w')
        for i in range(3):c.restart(i)
        c.elect(1);c.client(1,'r','get')
        self.assertEqual(c.replies[-1]['result'],'A')
    def test_stale_vote_rejected(self):
        c=self.c;c.cut={2};c.client(0,'w');c.cut.clear()
        c.post(2,'election');c.drain();self.assertNotEqual(c.nodes[2]['role'],'leader')
    def test_old_term_ack_not_enough(self):
        c=self.c;c.restart(0);c.post(0,'election')
        c.post(0,'voted',to=0,src=1,term=2,yes=True)
        c.post(0,'ack',to=0,src=1,term=2,ok=True,last=1,prev=0)
        self.assertEqual(c.nodes[0]['commit'],0)
    def test_duplicate_and_stale_nack(self):
        c=self.c;c.post(0,'client',id='w',op='put',key='x',value='A')
        c.q.extend(deepcopy(c.q));c.q.reverse();c.drain()
        idx=c.nodes[0]['next'][1]
        c.post(0,'ack',to=0,src=1,term=1,ok=False,prev=0)
        self.assertEqual(c.nodes[0]['next'][1],idx)
        self.assertEqual(len(c.replies),1)
    def test_read_waits_for_majority(self):
        c=self.c;c.client(0,'w');c.cut={0};c.elect(1);c.client(1,'w2',value='B');c.client(0,'stale','get')
        self.assertNotIn('stale',[m['id'] for m in c.replies])
        c.cut.clear();c.post(1,'tick');c.drain();c.client(1,'read','get')
        self.assertEqual(c.replies[-1]['result'],'B')
if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(Core)
    names=[t.id() for t in suite]
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    Path('experiments/protocol.json').write_text(json.dumps(dict(tests=names,count=result.testsRun,ok=result.wasSuccessful(),processTests=0,randomSchedules=0),indent=2))
    raise SystemExit(not result.wasSuccessful())
