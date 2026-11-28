import assert from 'node:assert/strict';
import path from 'node:path';
import fs from 'node:fs';
import {browserRuntime,browserBinary,collectTab,referenceProduct,saveUserDownload} from '../tools/browser-search.mjs';
const input=JSON.parse(process.argv[2]);
const context=await browserRuntime().chromium.launchPersistentContext(input.profile,{executablePath:browserBinary(),headless:true,acceptDownloads:true});
try{
  const entries={
    '더우인':'https://www.douyin.com/video/7234567890123456789',
    '샤오홍슈':'https://www.xiaohongshu.com/explore/6432faab000000001234abcd',
    '타오바오':'https://item.taobao.com/item.htm?id=8822200000',
    '틱톡':'https://www.tiktok.com/@fixture/video/7400000000000000001',
    '유튜브':'https://www.youtube.com/shorts/AbcdeFGH123',
    '인스타':'https://www.instagram.com/reel/ABC123_DEF/'
  };
  if(input.download){
    const page=context.pages()[0];
    const video=fs.readFileSync(path.join(input.profile,'..','spaceship.mp4')).toString('base64');
    const body='<a download="spaceship.mp4">Download</a><script>document.querySelector("a").href=URL.createObjectURL(new Blob([Uint8Array.from(atob("'+video+'"),c=>c.charCodeAt(0))],{type:"video/mp4"}))</script>';
    await context.route('**/*',route=>route.fulfill({contentType:'text/html',body}));
    const download=saveUserDownload(page,input.download,input.target,8000);
    download.catch(()=>{});
    await page.waitForURL(input.download,{waitUntil:'domcontentloaded'});
    await page.getByText('Download').click();
    console.log(JSON.stringify({ext:await download}));
  }else if(input.reference){
    const url='https://www.coupang.com/vp/products/8822200000?itemId=123&vendorItemId=456';
    await context.route('**/*',r=>r.request().url()===input.reference&&r.request().url()!==url?r.fulfill({contentType:'text/html',body:'<script>location.replace('+JSON.stringify(url)+')</script>'}):
      r.fulfill({contentType:'text/html;charset=utf-8',body:'<title>우주선 장난감</title><script type="application/ld+json">'+JSON.stringify({'@type':'Product',name:'우주선 장난감',brand:{name:'Fixture Toys'},model:'Rocket-X'})+'</script>'}));
    const reference=await referenceProduct(context.pages()[0],input.reference);
    assert.equal(reference.title,'우주선 장난감');console.log(JSON.stringify(reference));
  }else{
    const handled=new Map();
    const attemptsFile=path.join(input.profile,'fixture-search-trace.json');
    const trace=fs.existsSync(attemptsFile)?JSON.parse(fs.readFileSync(attemptsFile,'utf8')):[];
    const firstSearch=!trace.length;
    trace.push(input.sites.map(site=>site.platform));
    fs.writeFileSync(attemptsFile,JSON.stringify(trace));
    await context.route('**/*',async route=>{
      const site=input.sites.find(x=>x.searchUrl===route.request().url() || new URL(x.searchUrl).href===route.request().url());
      if(!site)return route.abort();
      handled.set(site.platform,(handled.get(site.platform)||0)+1);
      if(firstSearch && site.platform==='유튜브')return route.abort('internetdisconnected');
      return route.fulfill({contentType:'text/html; charset=utf-8',body:'<title>登录</title><main></main><script>setTimeout(()=>{document.title="검색 결과";document.querySelector("main").innerHTML='+JSON.stringify('<a href="'+entries[site.platform]+'">우주선 '+site.platform+'</a>')+'},400)</script>'});
    });
    await Promise.all(input.sites.map(async site=>{
      const page=await context.newPage();
      await collectTab(page,site,event=>console.log(JSON.stringify(event)),{limit:8000,interval:120});
      assert.equal(handled.get(site.platform),1);
    }));
  }
}finally{await context.close();}
