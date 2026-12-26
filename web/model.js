// A second, intentionally smaller model. One-deep log, fixed election and reliable links after recovery.
function miniature(cut,unsafe){
 const n=Array.from({length:3},()=>({value:null,term:1,applied:0,log:[]}));
 let leader=2,reply=null,replicas=1;
 function links(t){return t>=cut&&t<92?[0,1]:[0,1,2]}
 const events=[];
 for(let t=0;t<=100;t++){
  if(t===30){
   n[leader].log.push('north');
   for(let i of links(t))if(i!==leader&&links(t).includes(leader)){n[i].log.push(n[leader].log[0]);replicas++}
   if(replicas>=2){
    for(let state of n)if(state.log.length){state.value=state.log[0];state.applied=1}
   }
   if(unsafe||replicas>=2)reply=t;
   events.push({t,replicas,reply});
  }
  if(t===cut+24){
   leader=0;for(let i of links(t))n[i].term=2;
  }
  if(t===92){n[2]=JSON.parse(JSON.stringify(n[leader]));events.push({t,leader})}
 }
 let value=n[leader].value;
 return {replicas,ack:reply!==null,value,loss:reply!==null&&value!=='north',events};
}
