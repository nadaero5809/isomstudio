const assert=require('node:assert/strict');
const {spawn}=require('node:child_process');
const {createInterface}=require('node:readline');
const {once}=require('node:events');
const root=require('node:path').resolve(__dirname,'..');

const launch=`
import {browserRuntime,browserBinary,sharedSession} from './tools/browser-search.mjs';
const browser=await browserRuntime().chromium.launch({executablePath:browserBinary(),headless:true});
try{
  const context=await browser.newContext();
  let youtubeLogin=false,rednoteLogin=false;
  await context.route('**/*',async route=>{
    const url=new URL(route.request().url());
    if(url.hostname==='www.youtube.com'){
      const headers=await route.request().allHeaders();
      if(url.pathname==='/results'){
        return route.fulfill({contentType:'text/html',body:headers.cookie?.includes('isom_fixture=on')
          ?'<a href="https://www.youtube.com/watch?v=abcdefghijk">Fixture video</a>':'<p>Sign in</p>'});
      }
      if(url.pathname==='/signin'){
        assert.equal(url.searchParams.get('next'),'/');
        youtubeLogin=true;
        return route.fulfill({contentType:'text/html',body:'<h1>Sign in</h1>'});
      }
      return route.fulfill({contentType:'text/html',headers:{'Set-Cookie':'isom_fixture=on; Path=/; Secure'},body:'<button id="avatar-btn">Account</button>'});
    }
    if(url.hostname==='www.tiktok.com'){
      assert.equal(url.pathname,'/login');
      return route.fulfill({contentType:'text/html',body:'<button data-e2e="profile-icon">Account</button>'});
    }
    if(url.hostname==='www.xiaohongshu.com'){
      assert.equal(url.pathname,'/explore');
      return route.fulfill({status:302,headers:{Location:'https://www.rednote.com/'}});
    }
    if(url.hostname==='www.rednote.com'){
      if(url.pathname==='/login'){
        rednoteLogin=true;
        return route.fulfill({contentType:'text/html',body:'<h1>登录</h1><main><a href="/user/profile/author"><span class="avatar">Article author</span></a></main>'});
      }
      return route.fulfill({contentType:'text/html',body:'<aside><a href="/user/profile/self"><span class="avatar">Account</span></a></aside>'});
    }
    return route.abort();
  });
  const states=()=>Array.from(context.pages());
  const simulateLogin=setInterval(()=>{
    for(const page of states()){
      const url=new URL(page.url());
      if(youtubeLogin&&url.hostname==='www.youtube.com'&&url.pathname==='/signin'){
        youtubeLogin=false;void page.goto('https://www.youtube.com/').catch(()=>{});
      }
      if(rednoteLogin&&url.hostname==='www.rednote.com'&&url.pathname==='/login'){
        rednoteLogin=false;void page.goto('https://www.rednote.com/').catch(()=>{});
      }
    }
  },1200);
  try{await sharedSession(context,event=>process.stdout.write(JSON.stringify(event)+'\\n'));}
  finally{clearInterval(simulateLogin);}
}finally{await browser.close()}
`;

(async()=>{
  const worker=spawn(process.execPath,['--input-type=module','-e',launch],{cwd:root,windowsHide:true,stdio:['pipe','pipe','inherit']});
  const exit=once(worker,'exit');
  const lines=createInterface({input:worker.stdout});
  const listeners=new Map();
  let serial=0;
  lines.on('line',line=>{const event=JSON.parse(line);listeners.get(event.id||'ready')?.(event)});
  const ready=new Promise(resolve=>listeners.set('ready',resolve));
  const timer=setTimeout(()=>worker.kill(),25000);
  function command(body){
    const id=String(++serial);
    return new Promise((resolve,reject)=>{
      const events=[];
      listeners.set(id,event=>{
        events.push(event);
        if(event.done){listeners.delete(id);event.error?reject(Error(event.error)):resolve({event,events})}
      });
      worker.stdin.write(JSON.stringify({id,...body})+'\n');
    });
  }
  try{
    await Promise.race([ready,exit.then(()=>{throw Error('Browser session ended before ready')})]);
    assert.equal((await command({action:'check',platform:'유튜브'})).event.state,'signed_out');
    assert.equal((await command({action:'login',platform:'유튜브'})).event.state,'check');
    await command({action:'login',platform:'틱톡'});
    assert.equal((await command({action:'login',platform:'샤오홍슈'})).event.state,'check');
    await new Promise(resolve=>setTimeout(resolve,1400));
    assert.equal((await command({action:'platforms'})).event.states['유튜브'],'connected');
    assert.equal((await command({action:'check',platform:'샤오홍슈'})).event.state,'connected');
    const query={sites:[{platform:'유튜브',query:'fixture',searchUrl:'https://www.youtube.com/results?search_query=fixture'}]};
    for(let i=0;i<2;i++){
      const result=await command(query);
      assert.ok(result.events.some(event=>event.state==='ok'&&event.rows.length===1));
    }
    await command({action:'logout',platform:'유튜브'});
    const states=(await command({action:'platforms'})).event.states;
    assert.equal(states['유튜브'],'signed_out');
    assert.equal(states['틱톡'],'connected');
    console.log('PASS shared login, search tab reuse, platform-only logout');
  }finally{
    clearTimeout(timer);worker.stdin.end();lines.close();await exit;
  }
})().catch(error=>{console.error(error);process.exitCode=1});
