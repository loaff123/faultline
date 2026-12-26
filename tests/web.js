(async()=>{
 const report={checks:[],width:innerWidth,ua:navigator.userAgent};
 const test=(v,n)=>{if(!v)throw Error(n);report.checks.push(n)};
 const delay=ms=>new Promise(r=>setTimeout(r,ms));
 const snap=async key=>{await delay(350);document.title='shot-'+key;await delay(470)};
 try{
  test(document.documentElement.lang==='en'&&$('verdict').textContent==='VIOLATION','default incident');
  test(document.documentElement.scrollWidth<=innerWidth,'fits');
  test($('history').textContent.includes('north')&&$('history').textContent.includes('∅'),'lost parcel');
  test($('before').textContent.includes('PUT'),'read predecessors');
  test($('chart').querySelectorAll('g').length>5,'messages');
  let matched=0;
  for(let cut=8;cut<=52;cut++)for(const unsafe of [true,false]){
   const x=miniature(cut,unsafe);
   if(x.ack===(unsafe||cut>30)&&x.loss===(unsafe&&cut<=30)&&x.value===(cut<=30?null:'north'))matched++;
  }
  test(matched===90,'90 model outcomes');
  const arrow=$('chart').querySelector('g');arrow.focus();
  test(document.activeElement===arrow&&$('hover').textContent===arrow.getAttribute('aria-label'),'keyboard arrow');
  await snap('failure');
  $('chart').querySelector('g').dispatchEvent(new MouseEvent('mouseenter'));
  test($('hover').textContent.includes('term'),'inspect term');
  $('play').click();await delay(380);$('play').click();test(cursor>0&&cursor<200&&!timer,'play pause');
  const at=cursor;$('step').click();test(cursor===at+1,'step');
  $('fixed').click();test($('verdict').textContent==='LEGAL'&&$('history').textContent.includes('No reply'),'corrected');
  test(!$('before').textContent.includes('PUT'),'pending predecessor excluded');
  await snap('fixed');
  $('cut').value=31;$('cut').dispatchEvent(new Event('input'));
  test(!$('model').textContent.includes('LOST')&&$('model').textContent.includes('north'),'live quorum');
  $('cut').value=30;$('cut').dispatchEvent(new Event('input'));test($('model').textContent.includes('LOST'),'live loss');
  for(const b of ['stale','retry']){
   $('pick').value=b;$('pick').dispatchEvent(new Event('change'));
   test(run().checker.status==='violation',b+' violation');
   $('fixed').click();test(run().checker.status==='legal',b+' fixed');
  }
  const download=await (await fetch($('download').href)).json();
  test(download.seed===item().seed&&download.runs.retry.trace.length>10,'download bytes');
  $('native').click();test($('tag').textContent.includes('NATIVE')&&$('history').textContent.includes('B'),'real process log');
  $('lang').click();test($('verdict').textContent==='合法','language');await snap('native');
  $('reset').click();test($('verdict').textContent==='违规'&&cursor===200,'reset');
  window.dispatchEvent(new KeyboardEvent('keydown',{key:'ArrowLeft'}));test(cursor===199,'keyboard');
  test([...document.querySelectorAll('a,button,input,select,svg')].every(e=>e.textContent.trim()||e.getAttribute('aria-label')||e.labels?.length),'control names');
 }catch(e){report.error=e.message+' '+e.stack}
 await fetch('./result',{method:'POST',body:JSON.stringify(report)});
})()
