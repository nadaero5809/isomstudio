import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import {fileURLToPath} from 'node:url';
import {createRequire} from 'node:module';
import {createInterface} from 'node:readline';
import {collectIsomLinks} from '../browser-helper/extract.mjs';

const sleep=ms=>new Promise(resolve=>setTimeout(resolve,ms));
function sameSearch(actual,expected){
  try {
    const a=new URL(actual), b=new URL(expected);
    return a.origin===b.origin && decodeURIComponent(a.pathname).replace(/\/$/,'')===decodeURIComponent(b.pathname).replace(/\/$/,'')
      && [...b.searchParams].every(([key,value])=>a.searchParams.get(key)===value);
  } catch {return false;}
}

export async function collectTab(page,site,emit,{limit=180000,interval=1400}={}){
  const report=(state,rows,observed)=>emit({platform:site.platform,state,rows,observed});
  try {
    report('opening');
    try{await page.goto(site.searchUrl,{waitUntil:'commit',timeout:20000});}
    catch(error){if(error.name==='TimeoutError'||(String(error).includes('net::ERR_')&&!String(error).includes('ERR_ABORTED'))){report('network');return;}}
    let lastState='',lastCount=-1,firstFound=0,sawLogin=false,returned=false;
    const found=new Map(),started=Date.now();
    let until=started+Math.min(limit,25000);
    while(!page.isClosed() && Date.now()<until){
      let state='waiting';
      const current=new URL(page.url()), original=new URL(site.searchUrl);
      if(/login|passport|signin/i.test(current.host+current.pathname)){
        sawLogin=true;
        state='login';
      }
      if(sawLogin&&!returned&&current.origin===original.origin&&current.pathname==='/'){
        returned=true;
        await page.goto(site.searchUrl,{waitUntil:'commit',timeout:15000}).catch(()=>{});
      }
      if(sameSearch(page.url(),site.searchUrl)){
        const scan=await page.evaluate(collectIsomLinks,true).catch(()=>null);
        if(scan?.state==='ready'){
          state='reading';
          for(const row of scan.rows || []) if(found.size<30)found.set(row.url,row);
          if(found.size && !firstFound)firstFound=Date.now();
        }else if(scan?.state==='restricted'){
          state='restricted';
        }
      }
      if(state!==lastState||found.size!==lastCount){
        report(state,undefined,state==='reading'?found.size:undefined);
        lastState=state;
        lastCount=found.size;
      }
      if(state==='login'||state==='restricted')until=started+limit;
      if(found.size && (found.size>=30 || Date.now()-firstFound>=2*interval)){
        report('ok',[...found.values()]);return;
      }
      await sleep(interval);
    }
    if(found.size)report('ok',[...found.values()]);
    else report(page.isClosed()?'closed':['login','restricted'].includes(lastState)?'login_timeout':'empty');
  }catch{report(page.isClosed()?'closed':'failed');}
}

export function browserRuntime(){
  const req=createRequire(import.meta.url);
  const root=fileURLToPath(new URL('../',import.meta.url));
  const primary=path.join(process.env.USERPROFILE||'','.cache','codex-runtimes','codex-primary-runtime','dependencies','node','node_modules');
  return req(req.resolve('playwright-core',{paths:[process.env.ISOM_PLAYWRIGHT_DIR,path.join(root,'sidecar/vendor/browser'),root,primary].filter(Boolean)}));
}
export function browserBinary(){
  return [process.env.ISOM_BROWSER_EXE,...[process.env.PROGRAMFILES,process.env['PROGRAMFILES(X86)'],process.env.LOCALAPPDATA]
    .filter(Boolean).flatMap(base=>['Google/Chrome/Application/chrome.exe','Microsoft/Edge/Application/msedge.exe'].map(rel=>path.join(base,rel)))].find(exe=>exe&&fs.existsSync(exe));
}

export async function saveUserDownload(page,url,target,timeout=90000){
  const event=page.waitForEvent('download',{timeout,predicate:download=>download.page()===page && sameSearch(page.url(),url)});
  // Observe rejection even if navigation fails or the user closes the window.
  event.catch(()=>{});
  await page.goto(url,{waitUntil:'commit',timeout:20000});
  const download=await event;
  const ext=path.extname(download.suggestedFilename()).toLowerCase();
  if(!['.mp4','.mov','.webm','.mkv'].includes(ext)){await download.cancel();throw Error('format');}
  await download.saveAs(target+ext);
  return ext;
}

function readReferenceDocument(){
  let product;
  for(const script of [...document.querySelectorAll('script[type="application/ld+json"]')].slice(0,30)){
    if(script.textContent.length>200000)continue;
    try{
      const data=JSON.parse(script.textContent);
      const entries=Array.isArray(data)?data:[data];
      product=entries.flatMap(item=>[item,...(Array.isArray(item?.['@graph'])?item['@graph']:[])])
        .find(item=>[item?.['@type']].flat().includes('Product')&&typeof item.name==='string');
      if(product)break;
    }catch{}
  }
  const value=text=>typeof text==='string'?text.trim().slice(0,1200):'';
  let image=[product?.image].flat()[0];
  if(image&&typeof image==='object')image=image.url??image.contentUrl;
  const meta=name=>document.querySelector('meta[property="'+name+'"]')?.content;
  return {
    titles:[product?.name,meta('og:title'),document.querySelector('h1')?.innerText,document.title].map(value),
    brand:value(product?.brand?.name??product?.brand),
    model:value(product?.model?.name??product?.model??product?.mpn),
    gtin:value(product?.gtin??product?.gtin13??product?.gtin12??product?.gtin14??product?.gtin8),
    image:value(image??meta('og:image'))
  };
}

export async function referenceProduct(page,url){
  const families=[
    ['link.coupang.com','www.coupang.com','m.coupang.com','coupang.com','login.coupang.com'],
    ['v.douyin.com','www.douyin.com','douyin.com'],
    ['xhslink.com','www.xhslink.com','www.xiaohongshu.com','xiaohongshu.com'],
    ['e.tb.cn','m.tb.cn','item.taobao.com','detail.tmall.com','www.taobao.com'],
    ['vt.tiktok.com','vm.tiktok.com','www.tiktok.com','m.tiktok.com','tiktok.com'],
    ['www.instagram.com','instagram.com','m.instagram.com'],
    ['youtu.be','www.youtube.com','youtube.com','m.youtube.com']
  ];
  const group=families.find(hosts=>hosts.includes(new URL(url).hostname));
  if(!group)return {error:'reference_redirect'};
  let gate=false;
  let seenDetail=false;
  page.on('request',request=>{
    if(request.isNavigationRequest()&&request.redirectedFrom()){
      const next=new URL(request.url());
      if(next.protocol!=='https:'||!group.includes(next.hostname))gate=true;
    }
  });
  const context=page.context();
  const guardNavigation=route=>{
    const request=route.request();
    if(!request.isNavigationRequest()||request.frame()!==page.mainFrame())return route.fallback();
    const next=new URL(request.url());
    if(next.protocol==='https:'&&group.includes(next.hostname)&&!next.username&&!next.password&&!next.port)return route.fallback();
    gate=true;
    return route.abort();
  };
  await context.route('**/*',guardNavigation);
  page.once('close',()=>{void context.unroute('**/*',guardNavigation).catch(()=>{});});
  try{await page.goto(url,{waitUntil:'commit',timeout:15000});}
  catch(error){
    if(gate)return {error:'reference_redirect'};
    if(!String(error).includes('ERR_ABORTED'))return {error:'reference_network'};
  }
  let login=false;
  for(let i=0;i<40&&!page.isClosed();i++){
    const current=new URL(page.url());
    const detail=/^\/(?:vp\/products\/\d+|video\/\d+|note\/\d+|(?:explore|discovery\/item)\/[0-9a-f]{24}|item\.htm|@[\w.-]+\/video\/\d+|(?:reels?|p|tv|shorts|live|embed)\/[\w-]+|watch)\/?$/i;
    if(gate)return {error:'reference_redirect'};
    if(/login|passport|signin/i.test(current.hostname+current.pathname))login=true;
    if(current.protocol==='https:'&&group.includes(current.hostname)&&detail.test(current.pathname)){
      seenDetail=true;
      const value=await page.evaluate(readReferenceDocument).catch(()=>null);
      if(value){
        const blocked=/captcha|access denied|verify to continue|login|sign in|验证|登录|로그인|접근 제한/i;
        if(blocked.test(value.titles.at(-1)))login=true;
        else {
          const title=value.titles.find(title=>title&&!blocked.test(title)&&
            !/^(쿠팡!?|youtube|instagram|tiktok|淘宝网|小红书|抖音)$/i.test(title));
          if(title){
            const {titles,...fields}=value;
            return {title:title.slice(0,160),url:current.href,...fields};
          }
        }
      }
    }
    await sleep(850);
  }
  return {error:page.isClosed()?'reference_closed':login?'reference_login':seenDetail?'reference_title':'reference_redirect'};
}

export async function referenceTitle(page,url){return (await referenceProduct(page,url)).title??null;}

const LOGIN={
  '유튜브':['https://www.youtube.com/','youtube.com','.//button[@id="avatar-btn"]'],
  '틱톡':['https://www.tiktok.com/','tiktok.com','[data-e2e="profile-icon"],[data-e2e="profile-avatar"]'],
  '인스타':['https://www.instagram.com/','instagram.com','a[href="/accounts/edit/"],[aria-label="Profile picture"]'],
  '샤오홍슈':['https://www.xiaohongshu.com/','xiaohongshu.com','a[href*="/user/profile/"] [class*="avatar"]'],
  '더우인':['https://www.douyin.com/','douyin.com','[data-e2e="user-avatar"]'],
  '타오바오':['https://www.taobao.com/','taobao.com','.site-nav-user a.site-nav-login-info-nick']
};

export async function sharedSession(context,send){
  const commands=createInterface({input:process.stdin});
  const tabs=new Map(), logins=new Map(), opened=new Set(), cancelled=new Set();
  const fresh=async()=>context.newPage();
  const loginState=async name=>{
    const page=logins.get(name);
    if(!page||page.isClosed())return opened.has(name)?'check':'signed_out';
    const current=new URL(page.url());
    if(current.protocol==='about:')return 'checking';
    if(/login|passport|signin|challenge|checkpoint/i.test(current.hostname+current.pathname))return 'check';
    const [,domain,signal]=LOGIN[name];
    if(current.hostname!==domain&&!current.hostname.endsWith('.'+domain))return 'unknown';
    const observed=await page.locator(signal.startsWith('.//')?'xpath='+signal:signal).first().isVisible().catch(()=>false);
    return observed?'connected':'unknown';
  };
  async function command(input){
    const {id}=input;
    const finish=value=>send({id,done:true,...value});
    const name=input.platform;
    if(input.action==='stop'){
      cancelled.add(input.target);
      if(cancelled.size>128)cancelled.delete(cancelled.values().next().value);
      await Promise.allSettled((tabs.get(input.target)||[]).map(page=>page.close()));
      return finish({});
    }
    if(input.action==='platforms'){
      return finish({states:Object.fromEntries(await Promise.all(Object.keys(LOGIN).map(async name=>[name,await loginState(name)])))});
    }
    if(input.action==='login'||input.action==='logout'){
      if(!Object.hasOwn(LOGIN,name))return finish({error:'worker_failed'});
      if(input.action==='logout'){
        const [,domain]=LOGIN[name];
        const domains=name==='유튜브'?[domain,'google.com']:name==='타오바오'?[domain,'tmall.com']: [domain];
        const matches=host=>domains.some(value=>host===value||host.endsWith('.'+value));
        for(const page of context.pages()){
          if(!matches(new URL(page.url()).hostname))continue;
          await page.evaluate(()=>{localStorage.clear();sessionStorage.clear();}).catch(()=>{});
          await page.close().catch(()=>{});
        }
        for(const value of domains){
          await context.clearCookies({domain:new RegExp('(^|\\.)'+value.replaceAll('.','\\.')+'$','i')});
        }
        logins.delete(name);opened.delete(name);
        return finish({state:'signed_out'});
      }
      let page=logins.get(name);
      if(!page||page.isClosed()){
        page=await fresh();
        logins.set(name,page);opened.add(name);
        void page.goto(LOGIN[name][0],{waitUntil:'commit',timeout:15000}).catch(()=>{});
      }
      await page.bringToFront();
      return finish({state:await loginState(name)});
    }
    if(input.sites){
      const pages=[];
      tabs.set(id,pages);
      try{
        await Promise.all(input.sites.map(async site=>{
          if(cancelled.has(id))return;
          const page=await fresh();pages.push(page);
          if(cancelled.has(id))return;
          await collectTab(page,site,event=>send({id,...event}));
        }));
      }finally{
        await Promise.allSettled(pages.map(page=>page.close()));
        tabs.delete(id);cancelled.delete(id);
      }
      return finish({});
    }
    const page=await fresh();
    try{
      if(input.reference)return finish(await referenceProduct(page,input.reference));
      if(input.download){
        try{return finish({ext:await saveUserDownload(page,input.download,input.target)});}
        catch(error){
          return finish({error:page.isClosed()?'download_closed':error.message==='format'?'download_format':
            error.name==='TimeoutError'?'download_timeout':'download_failed'});
        }
      }
    }finally{await page.close().catch(()=>{});}
    return finish({error:'worker_failed'});
  }
  commands.on('line',line=>{
    let input;
    try{input=JSON.parse(line);}catch{return;}
    void command(input).catch(()=>send({id:input.id,done:true,error:'worker_failed'}));
  });
  await new Promise(resolve=>{
    commands.once('close',resolve);
    context.once('close',()=>{commands.close();resolve();});
    send({ready:true});
  });
}

async function main(){
  const input=JSON.parse(process.argv[2]);
  let context,stopping=false;
  // A flowing stdin drops the first command while Chromium is still starting.
  if(!input.shared)process.stdin.resume();
  process.stdin.on('end',()=>{if(input.reference||input.download||input.diagnose||input.shared)return;stopping=true;if(context)void context.close();});
  const send=value=>process.stdout.write(JSON.stringify(value)+'\n');
  try{
    const executablePath=browserBinary();
    if(!executablePath){send({error:'browser_missing'});return;}
    let chromium;
    try{chromium=browserRuntime().chromium;}catch{send({error:'playwright_missing'});return;}
    try{
      context=await chromium.launchPersistentContext(input.profile,{
        executablePath,
        chromiumSandbox:true,
        headless:!!input.diagnose,
        acceptDownloads:!!input.download||!!input.shared,
        timeout:input.diagnose?10000:20000
      });
    }catch(error){
      const locked=/SingletonLock|ProcessSingleton|profile.*(?:in use|is locked)|existing browser session/i.test(String(error));
      send({error:locked?'profile_busy':'browser_start'});return;
    }
    if(stopping)return;
    if(input.shared){await sharedSession(context,send);return;}
    const first=context.pages()[0]??await context.newPage();
    if(input.diagnose){
      await first.goto('data:text/html,<title>Isom Studio</title>',{timeout:3000});
      send({ready:(await first.title())==='Isom Studio'});
      return;
    }
    if(input.download){
      const ext=await saveUserDownload(first,input.download,input.target);
      process.stdout.write(JSON.stringify({ext}));
      return;
    }
    if(input.reference){
      send(await referenceProduct(first,input.reference));
      return;
    }
    const tabs=[first];
    for(let i=1;i<input.sites.length;i++)tabs.push(await context.newPage());
    const emit=event=>process.stdout.write(JSON.stringify(event)+'\n');
    await Promise.all(input.sites.map((site,index)=>collectTab(tabs[index],site,emit)));
  }finally{
    if(context)await context.close().catch(()=>{});
    process.stdin.destroy();
    if(input.shared&&/^isom-browser-session-[a-z0-9_-]+$/i.test(path.basename(input.profile||''))
      &&path.resolve(path.dirname(input.profile))===path.resolve(os.tmpdir())){
      await fs.promises.rm(input.profile,{recursive:true,force:true,maxRetries:3}).catch(()=>{});
    }
  }
}
if(process.argv[1] && path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  main().catch(()=>{process.stdout.write(JSON.stringify({error:'worker_failed'})+'\n');process.exitCode=1;});
}
