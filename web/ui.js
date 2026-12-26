'use strict';
const $=x=>document.getElementById(x),txt=(id,v)=>$(id).textContent=v;
const db=JSON.parse($('records').textContent),keys=['early','stale','retry'];
let zh=false,bug='early',fixed=false,native=false,cursor=200,timer=null,chosen=1,objectUrl;
const tr=(en,cn)=>zh?cn:en;
const item=()=>db[bug],run=()=>native?db['native-example']:item().runs[fixed?'fixed':bug];
const limit=()=>native?run().events.length:200;
const fmt=x=>x===null?'∅':x===undefined?tr('No reply','未回复'):x===true?tr('OK','成功'):x===false?tr('False','失败'):String(x);
const time=x=>Math.floor(x/10000);
function explain(){
 const tags={
 early:[['Acknowledged, then gone','确认写入后，数据消失了'],['The minority cannot confirm','少数派不能确认写入'],
 ['N2 replied before replication. The next leader returned an empty parcel.','N2 在复制之前就确认了写入。新主节点随后读到空值。'],
 ['The client times out. An empty read is consistent because the write was never confirmed.','写请求超时，未得到确认。随后的空值读取符合一致性语义。']],
 stale:[['The old leader served a stale read','旧主节点返回了过期数据'],['The isolated read waits','被隔离的读取等待多数确认'],
 ['N2 committed the parcel. Isolated N0 answered from its old local state.','N2 提交了包裹信息，被隔离的 N0 仍按过期的本地状态回复。'],
 ['The read enters the log. Without a quorum N0 cannot reply, so the request times out.','读取也进入日志。N0 缺少多数确认，请求超时。']],
 retry:[['One operation, conflicting replies','同一操作得到两个相反回复'],['The retry reuses the result','重试复用原结果'],
 ['The same compare-and-set ID was applied twice. Its second condition failed.','同一条件更新被执行了两次，第二次条件不再成立。'],
 ['The second delivery returns the recorded first answer without changing the seal again.','第二次投递复用第一次的结果，不重复修改封条。']]};
 const row=tags[bug];
 txt('title',native?tr('A lost reply survives a process restart','重启后找回丢失的回复'):tr(...row[+fixed]));
 txt('explain',native?tr('Recorded loopback trial 0. The client retried a committed update after the leader was killed. Read B survived.','真实回环实验 0。主进程被终止后重试已提交的条件更新，最终读到 B。'):tr(...row[2+Number(fixed)]));
 txt('tag',native?tr('NATIVE PROCESS RECORD · TRIAL 0','真实进程记录 · 第 0 次'):tr('SIMULATION REPLAY · SEED ','模拟记录回放 · 种子 ')+item().seed+'  /  '+item().original.actions.length+' → '+item().minimal.actions.length+tr(' actions',' 个外部事件'));
 let ok=run().checker.status==='legal';txt('verdict',ok?tr('LEGAL','合法'):tr('VIOLATION','违规'));$('verdict').className=ok?'good':'';
}
function client(){
 const h=run().history;chosen=Math.min(chosen,h.length-1);
 $('history').textContent='';
 h.forEach((a,i)=>{
  const b=document.createElement('button'),res=document.createElement('strong');
  b.textContent=a.op.toUpperCase()+' '+a.key+(a.value?' ← '+a.value:'');
  res.textContent=fmt(a.result);
  b.setAttribute('aria-pressed',String(i===chosen));b.append(res);b.onclick=()=>{chosen=i;client();if(!native){stop();cursor=time(a.end||a.timeout||a.start);draw()}};$('history').append(b);
 });
 const a=h[chosen],known=h.filter(b=>b.id!==a.id&&b.end!=null&&b.end<a.start);
 txt('before',tr('Must precede ','必须先于 ')+a.id+tr('  •  ',' 完成的操作  •  ')+(known.length?known.map(b=>b.op.toUpperCase()+' '+b.key+' '+(b.value||'')+' (#'+b.id+')').join(', '):tr('none','无'))+(a.end==null?tr(' · Timeout leaves the outcome open.',' · 超时结果未知。'):''));
}
const kind=m=>m.type==='append'&&!m.entries.length?'heartbeat':m.type;
function describe(m){
 const ix=m.index!=null?m.index:m.last!=null?(Array.isArray(m.last)?m.last[1]:m.last):m.prev!=null?m.prev+(m.entries||[]).length:'–';
 let payload=m.entries?.length?JSON.stringify(m.entries):m.id?m.id+' → '+fmt(m.result):m.yes!==undefined?'vote '+m.yes:m.ok!==undefined?'ok '+m.ok:'';
 return kind(m)+' · '+tr('term ','任期 ')+(m.term||'–')+' · '+tr('index ','索引 ')+ix+'  '+payload;
}
function draw(){
 const svg=$('chart'),small=innerWidth<680,ww=small?345:1100,h=small?224:215,margin=small?52:91;
 const X=t=>margin+(ww-margin-17)*t/limit(),Y=i=>32+i*49;
 svg.setAttribute('viewBox','0 0 '+ww+' '+h);
 let markup='',message=[];
 function line(x1,y1,x2,y2,color,width,dash=''){
  return '<line x1="'+x1+'" y1="'+y1+'" x2="'+x2+'" y2="'+y2+'" stroke="'+color+'" stroke-width="'+width+'" stroke-dasharray="'+dash+'"/>';
 }
 function label(x,y,str,color='#cde1df'){
  return '<text x="'+x+'" y="'+y+'" style="fill:'+color+'">'+str+'</text>';
 }
 let start=native?null:item().minimal.actions.find(a=>a.kind==='isolate');
 if(start)markup+='<rect x="'+X(start.t)+'" y="'+(Y(1+start.node)-17)+'" height="34" width="'+(X(92)-X(start.t))+'" fill="#75402f" rx="4"/>';
 for(let i=0;i<4;i++){
  markup+=label(0,Y(i)+4,i?'N'+(i-1):tr('Client','客户端'));
  markup+=line(margin,Y(i),ww-16,Y(i),'#48666d',1);
 }
 for(let t=0;t<=limit();t+=native?10:small?50:20)markup+=label(X(t)-6,h-5,t,'#a4b9bd');
 function arrow(t0,t1,from,to,clr,desc,wide=1.3){
  if(t1>cursor)return;
  const x=X(t0),x2=X(t1),y=Y(from),y2=Y(to),sgn=y2>y?1:-1;
  let id=message.push(desc)-1;
  markup+='<g data-i="'+id+'" style="cursor:pointer"><title>'+desc.replace(/&/g,'&amp;').replace(/</g,'&lt;')+'</title>'+line(x,y,x2,y2,clr,wide)+
   '<path d="M'+x2+' '+y2+' l-4 '+(-6*sgn)+' h8 Z" fill="'+clr+'"/>'+line(x,y,x2,y2,'transparent',8)+'</g>';
 }
 const rows=native?run().events.map((v,i)=>({event:'deliver',sent:i,t:i+1,message:v.event,to:v.to})):run().trace;
 let raw=[],terms=[0,0,0];
 for(const e of rows){
  if(e.t>cursor)continue;
  if(e.event==='state')terms[e.node]=e.hard.term;
  if(e.event==='deliver'){
   const m=e.message;if(m.type==='inspect')continue;const source=m.src===undefined?0:m.src+1,dest=(native?e.to:m.to)+1;
   const str='t'+e.t+' '+describe(m);raw.push(str+' '+JSON.stringify(m));
   if(m.src!==undefined&&(m.type!=='ack'||!m.ok||native)&&kind(m)!=='heartbeat')arrow(e.sent,e.t,source,dest,'#80a9c0',str);
   if(native&&m.type==='client')arrow(e.sent,e.t,0,dest,'#bdf681',describe({type:'client',term:run().events[e.sent].term})+' '+JSON.stringify(m),3);
  }
  if(e.event==='action'&&e.action.kind==='client'&&e.target>=0)arrow(e.t,e.t,0,e.target+1,'#c2ee8a','t'+e.t+' '+describe({type:'client',term:terms[e.target]})+' '+JSON.stringify(e.action),2.8);
  if(e.event==='response')arrow(e.t-1,e.t,e.message.src+1,0,fixed?'#83e2c2':'#ff9b75',describe(e.message),3);
  if(e.event==='state'&&e.role==='leader'){
   markup+='<circle cx="'+X(e.t)+'" cy="'+Y(e.node+1)+'" r="4" fill="#ffc777"/>';
   raw.push('t'+e.t+' N'+e.node+' leader T'+e.hard.term+' commit '+e.commit);
  }
  if(e.event==='timeout')raw.push('t'+e.t+' timeout '+e.id);
 }
 if(!native)for(const a of run().history){
  const t=time(a.end||a.timeout||a.start);if(t>cursor)continue;
  markup+=label(Math.max(margin,Math.min(ww-77,X(t)-9)),16,fmt(a.result),'#f5cf9b');
 }
 markup+=line(X(cursor),21,X(cursor),h-22,'#eaf7f5',1,'3,3');
 svg.innerHTML=markup;svg.querySelectorAll('g').forEach(g=>{
  const show=()=>txt('hover',message[+g.dataset.i]);g.onmouseenter=show;g.onclick=show;g.onfocus=show;
  g.setAttribute('tabindex','0');g.setAttribute('role','img');g.setAttribute('aria-label',message[+g.dataset.i]);
 });
 txt('log',raw.join('\n'));txt('hover',message.length?message[message.length-1]:tr('Select a message arrow','选择消息箭头'));
 txt('when',(native?'#':'t ')+cursor+' / '+limit());$('cursor').max=limit();$('cursor').value=cursor;
 txt('play',timer?tr('Pause','暂停'):tr('▶ Replay','▶ 重放'));
}
function model(){
 const cut=+$('cut').value;
 txt('label',tr('Isolate N2 at tick ','隔离 N2 的时刻 ')+cut+tr(' · write at 30',' · 写入时刻 30'));
 const result=[true,false].map((unsafe,i)=>{
  const x=miniature(cut,unsafe);
  return (unsafe?tr('Bug','缺陷'):tr('Fix','修复'))+'   '+x.replicas+'/3  '+(x.ack?tr('ACK','确认'):tr('pending','未决'))+' → '+fmt(x.value)+(x.loss?tr(' · LOST',' · 丢失'):'');
 });
 txt('model',result.join('\n'));$('model').style.whiteSpace='pre-line';
}
function render(){
 document.documentElement.lang=zh?'zh-CN':'en';
 const terms={lang:['简中','English'],broken:['Fault on','缺陷版'],fixed:['Fixed','修复版'],native:['Process log','进程记录'],reset:['Reset','重置'],client:['Final client history','最终客户端历史'],messages:['Inspect messages at this time','查看截至此刻的消息'],audit:['Final replica logs and checker verdict','最终副本日志与检查结论'],download:['Save evidence','保存证据'],live:['LIVE MINI MODEL · EARLY ACK ONLY','实时简化模型 · 仅提前确认'],legend:['Gold = leader · green = request · shaded = isolation','金色为主节点 · 绿色为请求 · 阴影为隔离'],clock:native?['Event order','事件序号']:['Virtual ticks','虚拟时刻']};
 for(const key in terms)txt(key,tr(...terms[key]));
 if(native)txt('legend',tr('Process inputs · network and client events','进程输入 · 网络和客户端事件'));
 $('pick').textContent='';keys.forEach((k,i)=>$('pick').add(new Option(tr(...[['Early acknowledgement','提前确认'],['Stale read','过期读取'],['Repeated CAS','重复条件更新']][i]),k)));
 $('pick').value=bug;
 ['broken','fixed','native'].forEach((id,i)=>$(id).setAttribute('aria-pressed',String(i===(native?2:+fixed))));
 $('chart').setAttribute('aria-label',tr('Client and replica timeline','客户端和副本时间轴'));
 $('cursor').setAttribute('aria-label',tr('Time','时间'));$('pick').setAttribute('aria-label',tr('Scenario','案例'));
 explain();draw();client();model();
 txt('snap',JSON.stringify({checker:run().checker,final:run().final},null,2));
 let fixedStats=db['schedules-full'].summary.fixed;
 txt('stats',tr('Fixed · ','修复版 · ')+fixedStats.legal+tr(' legal schedules · pending attempts ',' 个合法日程 · 未决请求 ')+fixedStats.pendingAttempts);
 if(objectUrl)URL.revokeObjectURL(objectUrl);
 $('download').href=objectUrl=URL.createObjectURL(new Blob([JSON.stringify(native?run():item(),null,2)],{type:'application/json'}));
}
function stop(){clearInterval(timer);timer=null}
function choose(isFixed,isNative=false){
 stop();native=isNative;fixed=isFixed;cursor=limit();chosen=run().history.length-1;render();
}
$('broken').onclick=()=>choose(false);$('fixed').onclick=()=>choose(true);$('native').onclick=()=>choose(false,true);
$('pick').onchange=()=>{bug=$('pick').value;choose(false)};
$('lang').onclick=()=>{zh=!zh;render()};$('cut').oninput=model;
$('cursor').oninput=()=>{stop();cursor=+$('cursor').value;draw()};
$('reset').onclick=()=>{bug='early';$('cut').value=21;choose(false)};
$('step').onclick=()=>{stop();cursor=cursor===limit()?0:cursor+1;draw()};
$('play').onclick=()=>{if(timer)stop();else{if(cursor>=limit())cursor=0;timer=setInterval(()=>{cursor++;if(cursor>=limit())stop();draw()},48)}draw()};
window.addEventListener('resize',draw);
window.addEventListener('keydown',e=>{
 if(['INPUT','SELECT','BUTTON','A','SUMMARY'].includes(e.target.tagName))return;
 if(e.code==='Space'){e.preventDefault();$('play').click()}
 if(e.key==='ArrowRight')$('step').click();
 if(e.key==='ArrowLeft'){stop();cursor=Math.max(0,cursor-1);draw()}
 if(e.key==='r')$('reset').click();
});
choose(false);
