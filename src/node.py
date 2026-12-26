"""Single nonprivileged child. Receives one parent-owned loopback connection."""
import json,os,sys,socket
from pathlib import Path
from raft import boot,transition

def entries(seq):
    return [(term,tuple(req) if req is not None else None) for term,req in seq]

def load(path):
    if not path.exists():return None
    h=json.loads(path.read_text())
    h['log']=entries(h['log'])
    return h

def save(path,h):
    work=path.with_suffix('.new')
    with work.open('w') as stream:
        json.dump(h,stream);stream.flush();os.fsync(stream.fileno())
    work.replace(path)
    fd=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY)
    try:os.fsync(fd)
    finally:os.close(fd)

def serve(node,folder,fd):
    path=Path(folder)/'state.json'
    s=boot(node,load(path))
    with socket.socket(fileno=fd) as conn,conn.makefile('rb') as source:
        conn.settimeout(10)
        for raw in source:
            event=json.loads(raw)
            if event.get('type')=='inspect':
                out=[]
            else:
                if event.get('type')=='append':event['entries']=entries(event['entries'])
                new,out=transition(s,event)
                if new['hard']!=s['hard']:save(path,new['hard'])
                s=new
            result=dict(mail=out,db=s['db'],role=s['role'],commit=s['commit'],hard=s['hard'])
            conn.sendall(json.dumps(result).encode()+b'\n')

if __name__=='__main__':
    serve(int(sys.argv[1]),sys.argv[2],int(sys.argv[3]))
