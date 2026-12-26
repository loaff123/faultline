"""Original local test lab. Only a connected loopback file descriptor reaches each child."""
from pathlib import Path
import tempfile, socket, subprocess, json, sys, os, time
from src.check import check
assert __debug__
class Lab:
    def __init__(self,root):
        self.root=Path(root);self.nodes={};self.children=[];self.q=[];self.clients=[];self.cut=set();self.events=[]
        for i in range(3):(self.root/str(i)).mkdir()
    def start(self,i):
        with socket.socket() as listener:
            listener.bind(('127.0.0.1',0));listener.listen(1);listener.settimeout(3)
            client=socket.create_connection(listener.getsockname(),timeout=5)
            accepted,addr=listener.accept()
            with accepted:
                assert addr==client.getsockname()
                fd=accepted.fileno()
                p=subprocess.Popen([sys.executable,'-B','src/node.py',str(i),str(self.root/str(i)),str(fd)],pass_fds=(fd,),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL)
                self.children.append(p)
        self.nodes[i]=p,client,client.makefile('rb')
        return self.request(i,dict(type='inspect'))
    def stop(self,i,abrupt=False):
        p,conn,reader=self.nodes.pop(i)
        if abrupt:p.kill()
        reader.close();conn.close()
        try:p.wait(timeout=2)
        except subprocess.TimeoutExpired:p.kill();p.wait(timeout=2);raise
        if abrupt:assert p.returncode==-9
        else:assert p.returncode==0
    def request(self,i,event):
        _,conn,stream=self.nodes[i];conn.sendall(json.dumps(event).encode()+b'\n')
        chunk=stream.readline()
        if not chunk:raise RuntimeError('child stopped unexpectedly')
        r=json.loads(chunk)
        self.events.append(dict(to=i,event=event,term=r['hard']['term'],commit=r['commit']))
        self.q.extend(r['mail']);return r
    def drain(self,drop=False):
        for _ in range(400):
            if not self.q:return
            e=self.q.pop(0)
            if e['to']=='client':
                if e['type']=='reply' and not drop:self.clients.append(e)
            elif e['src'] not in self.cut and e['to'] not in self.cut and e['to'] in self.nodes:
                self.request(e['to'],e)
        raise RuntimeError('queue limit')
    def post(self,i,kind,drop=False,**kw):
        self.request(i,dict(type=kind,**kw));self.drain(drop)
    def close(self):
        errors=[]
        for i in list(self.nodes):
            try:self.stop(i)
            except Exception as e:errors.append(str(e))
        assert not errors and all(p.poll() is not None for p in self.children),errors

def run(n):
    start=time.monotonic()
    with tempfile.TemporaryDirectory(dir='experiments') as folder:
        lab=Lab(folder)
        try:
            for i in range(3):lab.start(i)
            a=n%3;b=(a+1)%3;c=(a+2)%3
            lab.post(a,'election')
            # Isolate third replica, then verify catch-up on a higher term after a real leader kill.
            lab.cut={c}
            lab.post(a,'client',id='first',op='put',key='cargo',value='A')
            assert lab.clients[-1]['result'] is True
            cas=dict(id='second',op='cas',key='cargo',expected='A',value='B')
            lab.post(a,'client',drop=True,**cas)
            disk=lab.request(a,dict(type='inspect'))
            assert disk['db']=={'cargo':'B'} and len(lab.clients)==1
            lab.stop(a,True)
            lab.cut.clear()
            lab.post(b,'election')
            lab.post(b,'client',**cas)
            assert lab.clients[-1]['id']=='second' and lab.clients[-1]['result'] is True
            restored=lab.start(a);assert restored['hard']==disk['hard']
            lab.post(b,'tick')
            lab.post(b,'client',id='read',op='get',key='cargo')
            expected=[('first',True),('second',True),('read','B')]
            assert [(m['id'],m['result']) for m in lab.clients]==expected
            final=[lab.request(i,dict(type='inspect')) for i in range(3)]
            assert all(x['db']=={'cargo':'B'} and x['hard']['log']==final[0]['hard']['log'] and x['commit']==len(x['hard']['log'])-1 for x in final)
            history=[dict(id='first',op='put',key='cargo',value='A',start=0,end=1,result=lab.clients[0]['result']),
                     dict(**cas,start=2,timeout=3),dict(**cas,start=4,end=5,result=lab.clients[1]['result']),
                     dict(id='read',op='get',key='cargo',start=6,end=7,result=lab.clients[2]['result'])]
            outcome=check(history);assert outcome['status']=='legal'
            if n==0:Path('experiments/native-example.json').write_text(json.dumps(dict(events=lab.events,beforeKill=disk,recovered=restored,final=final,history=history,checker=outcome),indent=2))
        finally:lab.close()
        return dict(trial=n,leader=a,successor=b,kills=1,restarts=1,allReaped=True,history=outcome['status'],messages=len(lab.events),elapsed=time.monotonic()-start)

if __name__=='__main__':
    total=20 if '--full' in sys.argv else 1
    file=Path('experiments/native-'+str(total)+'.json')
    rows=json.loads(file.read_text()) if '--resume' in sys.argv and file.exists() else []
    for n in range(len(rows),total):
        try:rows.append(run(n))
        except Exception as e:
            Path('experiments/native-failure.json').write_text(json.dumps(dict(trial=n,error=type(e).__name__,replay='python3 native.py --full --resume')))
            raise
        tmp=file.with_suffix('.tmp');tmp.write_text(json.dumps(rows,indent=2));tmp.replace(file)
    print('native',len(rows),'reaped',sum(r['allReaped'] for r in rows),'seconds',sum(r['elapsed'] for r in rows))
