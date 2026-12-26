from pathlib import Path as P
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
import json
def build():
    data={k:json.loads(P('experiments/'+k+'.json').read_text()) for k in ['early','stale','retry','native-example','schedules-full']}
    data["schedules-full"]={"summary":data["schedules-full"]["summary"]}
    for k in ['early','stale','retry']:
        data[k].pop('originalRuns')
    root=P('dist/faultline');root.mkdir(exist_ok=True,parents=True)
    code=P('web/model.js').read_text()+'\n'+P('web/ui.js').read_text()
    html=P('web/index.html').read_text().replace('/*RECORDS*/',json.dumps(data,separators=(',',':')).replace('<','\\u003c')).replace('/*APP*/',code)
    (root/'index.html').write_text(html);(root/'.nojekyll').write_text('')
    (root/'NOTICE.txt').write_text(P('NOTICE.txt').read_text())
    with ZipFile('dist/Faultline-Preview.zip','w') as archive:
        for f in sorted(root.iterdir()):
            assert f.name in ('.nojekyll','index.html','NOTICE.txt')
            archive.writestr(ZipInfo(f.name,(2026,12,26,0,0,0)),f.read_bytes(),compress_type=ZIP_DEFLATED)
if __name__=='__main__':build()
