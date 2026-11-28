const assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
const {mkdtempSync}=require('node:fs');
const {tmpdir}=require('node:os');
const {join,resolve}=require('node:path');
const {createInterface}=require('node:readline');
const {once}=require('node:events');

(async()=>{
  const root=resolve(__dirname,'..');
  const profile=mkdtempSync(join(tmpdir(),'isom-browser-session-'));
  const worker=spawn(process.execPath,[join(root,'tools/browser-search.mjs'),JSON.stringify({profile,shared:true})],
    {cwd:root,windowsHide:true,stdio:['pipe','pipe','inherit']});
  const exit=once(worker,'exit');
  const lines=createInterface({input:worker.stdout});
  const started=performance.now();
  const ready=new Promise((resolve,reject)=>{
    lines.on('line',line=>{
      const event=JSON.parse(line);
      if(event.error)reject(Error(event.error));
      if(event.id==='first'&&event.done)resolve(event);
    });
    worker.stdin.write(JSON.stringify({id:'first',action:'platforms'})+'\n');
  });
  const timeout=setTimeout(()=>worker.kill(),25000);
  try{
    const first=await Promise.race([ready,exit.then(()=>{throw Error('No reply to the first worker command')})]);
    assert.equal(Object.keys(first.states).length,6);
    console.log('PASS real Chromium cold start, first command replied in '+Math.round(performance.now()-started)+'ms');
  }finally{
    clearTimeout(timeout);
    worker.stdin.end();
    lines.close();
    await exit;
  }
})().catch(error=>{console.error(error);process.exitCode=1});
