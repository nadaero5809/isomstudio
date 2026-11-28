const test=require('node:test'),assert=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs'),os=require('node:os'),net=require('node:net'),crypto=require('node:crypto'),{spawn,spawnSync}=require('node:child_process');const{runtime}=require('../tools/runtime.cjs');
const rt=runtime(),data=fs.mkdtempSync(path.join(os.tmpdir(),'isom-seller-')),token=crypto.randomBytes(32).toString('hex');let child,origin;
const video=path.join(data,'seller-test.mp4');
async function up(){const p=await new Promise(r=>{const s=net.createServer();s.listen(0,'127.0.0.1',()=>{const x=s.address().port;s.close(()=>r(x))})});origin='http://127.0.0.1:'+p;child=spawn(rt.python,['-u',path.join(rt.root,'tests/seller_fixture_server.py')],{cwd:rt.root,env:{...process.env,SIDECAR_PORT:String(p),SIDECAR_TOKEN:token,ISOM_DATA_DIR:data,ISOM_FFMPEG:rt.ffmpeg,ISOM_FFPROBE:rt.ffprobe,ISOM_FIXTURE_VIDEO:video},windowsHide:true,stdio:['ignore','ignore','pipe']});let stderr='';child.stderr.on('data',b=>stderr+=b);for(let i=0;i<100;i++){try{await api('/health');return}catch{}if(child.exitCode!==null)throw Error(stderr);await new Promise(r=>setTimeout(r,100))}throw Error('startup '+stderr)}
async function down(){if(child&&child.exitCode===null){const w=new Promise(r=>child.once('exit',r));child.kill();await w}}
async function api(p,body){const r=await fetch(origin+p,{method:body===undefined?'GET':'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});const j=await r.json();if(!j.ok)throw Error(j.error);return j.data}
async function wait(pid,ids){for(let i=0;i<120;i++){const rows=(await api('/api/collect/seller/status/'+pid)).filter(x=>ids.includes(x.id));if(rows.length===ids.length&&rows.every(x=>!['queued','running'].includes(x.status)))return rows;await new Promise(r=>setTimeout(r,200))}throw Error('seller job timeout')}
test('seller metadata collection, independent candidates, blocked source, authorized direct download, SHA duplicate, actual MP4; offline transport',{timeout:90000},async t=>{
 const ff=spawnSync(rt.ffmpeg,['-v','error','-y','-f','lavfi','-i','color=c=blue:s=720x1280:r=30:d=1','-c:v','libx264','-pix_fmt','yuv420p',video],{encoding:'utf8'});assert.equal(ff.status,0,ff.stderr);
 await up();t.after(down);const p=await api('/api/projects',{title:'해외 판매자 테스트'}),pid=p.id;
 const tb='https://item.taobao.com/item.htm?id=1234567890',ali='https://www.aliexpress.com/item/1005001234567890.html',amazon='https://www.amazon.com/dp/B006LXOJC0';
 const catalogPath='/api/collect/seller/catalog';
 const catalogProject=await api('/api/projects',{title:'카탈로그 기준 상품'});
 const catalogId=catalogProject.id;
 const domestic=await api('/api/projects',{title:'국내 기준 상품 조회'});
 const coupang='/api/start/coupang',domesticId=domestic.id;
 const domesticQuery={projectId:domesticId,query:'무선 청소기 & 패키지'};
 assert.deepEqual(await api(coupang),{configured:false,credentialSource:'none'});
 await assert.rejects(api(coupang+'/search',domesticQuery),/키를 설정/);
 assert.deepEqual(await api(coupang,{accessKey:'fixture-coupang',secretKey:'fixture-secret'}),{configured:true,credentialSource:'session'});
 await assert.rejects(api(coupang+'/search',{...domesticQuery,query:'조회 오류'}), e=>/검색을 완료하지 못했습니다/.test(e.message)&&!e.message.includes('fixture-secret'));
 assert.equal((await api(coupang+'/search',{...domesticQuery,query:'결과 없음'})).products.length,0);
 const domesticResults=await api(coupang+'/search',domesticQuery);
 const domesticProduct=domesticResults.products[0];
 assert.equal(domesticResults.products.length,2);
 assert.equal(domesticProduct.url,'https://www.coupang.com/vp/products/12345678?itemId=123&vendorItemId=456');
 assert.equal(domesticResults.products[1].url,'https://www.coupang.com/vp/products/22334455');
 const domesticPick={revision:domesticResults.revision,url:domesticProduct.url};
 await assert.rejects(api('/api/start/resolve',{projectId:catalogId,coupang:domesticPick}),/다시 검색/);
 await assert.rejects(api('/api/start/resolve',{projectId:domesticId,coupang:{...domesticPick,url:'https://untrusted.example/x'}}),/검색 결과에 없습니다/);
 const chosen=await api('/api/start/resolve',{projectId:domesticId,coupang:domesticPick});
 assert.equal(chosen.title,domesticProduct.title);
 assert.equal(chosen.product_url,domesticProduct.url);
 assert.equal(chosen.items[0].metadata.source,'coupang-partners');
 assert.equal((await api(catalogPath+'/'+domesticId)).reference.brand,'Acme');
 const reference={title:'Acme cordless vacuum cleaner',brand:'Acme',model:'MX-200',gtin:'036000291452'};
 const catalog=[
  'productUrl,title,brand,model,gtin,mediaUrl',
  `${tb},"便携,吸尘器",Acme,MX-200,0036000291452,https://video.alicdn.com/fixture-a.mp4`,
  `${tb}&spm=tracking,便携吸尘器,ACME,MX200,036000291452,https://video.alicdn.com/fixture-b.mp4`,
  `${ali},Cordless handheld vacuum,Acme,MX200,,`,
  `${amazon},Acme cordless vacuum cleaner,Acme,MX-201,,`,
  'https://detail.1688.com/offer/2345678901.html,Cordless vacuum cleaner,,,,',
  'https://detail.1688.com/offer/2345678902.html,Malformed GTIN,,,036000291453,',
  `${tb},Different GTIN,Acme,MX200,042100005264,https://video.alicdn.com/invalid.mp4`,
  'https://example.org/not-a-product,Invalid,,,,',
 ].join('\r\n');
 const stored=await api(catalogPath,{projectId:catalogId,reference,catalog});
 assert.deepEqual(stored.matches.map(x=>x.reason),['GTIN 일치','브랜드·모델 일치','상품명 유사']);
 assert.equal(stored.matches[0].videoCount,2);
 assert.equal(stored.warnings.length,2);
 assert.equal(stored.searchLinks.length,4);
 assert.ok(stored.searchLinks.every(x=>x.url.includes('MX-200')));
 await assert.rejects(api(catalogPath+'/collect',{projectId:catalogId,revision:stored.revision,urls:[amazon]}),/검색 결과에 있는/);
 await assert.rejects(api(catalogPath,{projectId:catalogId,reference,catalog:'bad,data\nno,header'}),/헤더/);
 assert.equal((await api(catalogPath+'/'+catalogId)).revision,stored.revision);
 const rematched=await api(catalogPath,{projectId:catalogId,reference});
 await assert.rejects(api(catalogPath+'/collect',{projectId:catalogId,revision:stored.revision,urls:[tb]}),/변경됐습니다/);
 const fromCatalog=await api(catalogPath+'/collect',{projectId:catalogId,revision:rematched.revision,urls:[tb,ali]});
 assert.deepEqual(fromCatalog,{registered:2,scans:1,errors:[]});
 const catalogJobs=await api('/api/collect/seller/status/'+catalogId);
 assert.deepEqual((await wait(catalogId,catalogJobs.map(x=>x.id))).map(x=>x.status),['done']);
 assert.equal((await api('/api/projects/'+catalogId)).items.filter(x=>x.origin==='seller').length,3);
 const affiliate='/api/collect/seller/affiliate';
 const livePath=catalogPath+'/live';
 const checkPath=catalogPath+'/live-check/'+catalogId;
 const liveBody={projectId:catalogId,reference,query:'cordless vacuum cleaner'};
 assert.equal(await api(checkPath),null);
 assert.deepEqual(await api(affiliate),{configured:false,credentialSource:'none'});
 await assert.rejects(api(livePath,liveBody),/Tracking ID를 설정/);
 assert.equal(await api(checkPath),null);
 const configured=await api(affiliate,{appKey:'fixture-key',appSecret:'fixture-secret',trackingId:'fixture-tracking'});
 assert.deepEqual(configured,{configured:true,credentialSource:'session'});
 const live=await api(livePath,liveBody);
 assert.deepEqual(live.matches.map(x=>[x.reason,x.videoCount]),[
  ['상품명 유사',1],['API 검색 결과 · 확인 필요',0],['API 검색 결과 · 확인 필요',0],
 ]);
 const initialCheck=await api(checkPath);
 assert.equal(initialCheck.productCount,3);
 assert.equal(initialCheck.productsWithVideo,1);
 assert.equal(initialCheck.directVideoCount,1);
 assert.equal(initialCheck.selectedProducts,0);
 assert.equal(initialCheck.videoCandidates,0);
 assert.equal(initialCheck.downloads.complete,0);
 await assert.rejects(api(livePath,{...liveBody,query:'fixture permission'}),
  e=>/서명 또는 상품 검색 권한/.test(e.message)&&!e.message.includes('fixture-secret'));
 await assert.rejects(api(livePath,{...liveBody,query:'fixture limit'}),/요청 한도/);
 assert.deepEqual(await api(checkPath),initialCheck);
 const combined=await api(catalogPath+'/'+catalogId);
 assert.equal(combined.revision,rematched.revision);
 assert.equal(combined.live.revision,live.revision);
 const officialSource=await api(catalogPath+'/collect',{
  projectId:catalogId,revision:live.revision,urls:[live.matches[0].productUrl],
 });
 assert.deepEqual(officialSource,{registered:1,scans:0,errors:[]});
 assert.equal((await api(checkPath)).downloads.notStarted,1);
 const fallbackUrls=live.matches.slice(1).map(match=>match.productUrl);
 assert.deepEqual(await api(catalogPath+'/collect',{
  projectId:catalogId,revision:live.revision,urls:fallbackUrls,
 }),{registered:0,scans:2,errors:[]});
 const fallbackJobs=(await api('/api/collect/seller/status/'+catalogId)).filter(job=>fallbackUrls.includes(job.input.productUrl));
 await wait(catalogId,fallbackJobs.map(job=>job.id));
 const officialItem=(await api('/api/projects/'+catalogId)).items.find(x=>x.metadata?.source==='aliexpress-affiliate');
 assert.equal(officialItem.metadata.evidence,'product_video_url');
 assert.equal(officialItem.rights_confirmed,0);
 const liveDownload=await api('/api/collect/seller/download',{projectId:catalogId,ids:[officialItem.id]});
 assert.deepEqual((await wait(catalogId,liveDownload.jobs.map(x=>x.id))).map(x=>x.status),['done']);
 const verified=await api(checkPath);
 assert.equal(verified.selectedProducts,3);
 assert.equal(verified.videoCandidates,1);
 assert.deepEqual(verified.scans,{complete:0,noVideo:1,pending:0,blocked:1,failed:0});
 assert.deepEqual(verified.downloads,{complete:1,pending:0,blocked:0,failed:0,notStarted:0});
 const emptyProject=await api('/api/projects',{title:'빈 검색 검증'});
 const empty=await api(livePath,{...liveBody,projectId:emptyProject.id,query:'fixture empty'});
 assert.equal(empty.totalMatches,0);
 assert.equal((await api(catalogPath+'/live-check/'+emptyProject.id)).productCount,0);
 assert.deepEqual(await api(affiliate,{clear:true}),{configured:false,credentialSource:'none'});
 assert.deepEqual(await api(affiliate,{appKey:'fixture-key',appSecret:'fixture-secret',trackingId:'fixture-tracking'}),configured);
 const imageSignature=affiliate+'/image-signature';
 const imgProject=await api('/api/projects',{title:'상품 이미지 테스트'});
 const pngPath=path.join(data,'product.png');
 const png=spawnSync(rt.ffmpeg,['-v','error','-y','-i',video,'-frames:v','1','-threads','1',pngPath],{encoding:'utf8'});
 assert.equal(png.status,0,png.stderr);
 const imgBody={projectId:imgProject.id,reference,image:fs.readFileSync(pngPath).toString('base64')};
 await assert.rejects(api(livePath,imgBody),/app_signature를 설정/);
 assert.deepEqual(await api(imageSignature,{appSignature:'fixture-image-signature'}),{configured:true,session:true});
 await assert.rejects(api(livePath,{...imgBody,image:Buffer.from('text').toString('base64')}),/읽을 수 없습니다/);
 const imageResults=await api(livePath,imgBody);
 assert.equal(imageResults.searchMode,'image');
 assert.deepEqual(imageResults.matches.map(x=>[x.reason,x.videoCount]),[['이미지 유사 후보',0],['이미지 유사 후보',1]]);
 assert.equal(imageResults.matches[0].imageUrl,'https://ae01.alicdn.com/kf/image-result.jpg');
 assert.equal(imageResults.matches[1].imageUrl,null);
 const imagePicked=await api(catalogPath+'/collect',{projectId:imgProject.id,revision:imageResults.revision,urls:[imageResults.matches[1].productUrl]});
 assert.deepEqual(imagePicked,{registered:1,scans:0,errors:[]});
 const imageAsset=(await api('/api/projects/'+imgProject.id)).items[0];
 assert.equal(imageAsset.metadata.discoveryMethod,'image');
 const imageDiagnostics=fs.readFileSync(path.join(data,'projects',imgProject.id,'aliexpress-search-check.json'),'utf8');
 assert.ok(!imageDiagnostics.includes(imgBody.image)&&!imageDiagnostics.includes('fixture-image-signature'));
 const snapshot=fs.readFileSync(path.join(data,'projects',catalogId,'seller-catalog.json'),'utf8');
 assert.ok(!snapshot.includes('fixture-secret')&&!snapshot.includes('live-fixture.mp4'));
 const manual=await api('/api/projects/'+pid+'/source',{title:'Original source',url:tb});
 const request={projectId:pid,urls:[tb,'https://detail.1688.com/offer/1234567890.html','https://detail.1688.com/offer/1234567891.html',ali,amazon,'https://untrusted.example/item']};
 const batch=await api('/api/collect/seller/scan',request);assert.equal(batch.jobs.length,5);assert.equal(batch.errors.length,1);
 let rows=await wait(pid,batch.jobs.map(x=>x.id));assert.equal(rows.filter(x=>x.status==='done').length,3);assert.equal(rows.filter(x=>x.status==='blocked').length,2);assert.ok(rows.some(x=>x.error?.includes('이번 검사 묶음')));
 assert.equal(rows.find(x=>x.input.platform==='아마존').result.count,0);
 let s=await api('/api/projects/'+pid),seller=s.items.filter(x=>x.origin==='seller');assert.equal(seller.length,3);assert.equal(seller.filter(x=>x.url===tb).length,2);assert.equal(s.items.filter(x=>x.url===tb).length,3);
 assert.equal((await api('/api/projects/'+pid+'/source',{title:'Same product',url:tb})).id,manual.id);
 let cache=await api('/api/collect/seller/scan',{projectId:pid,urls:[tb]});assert.equal(cache.jobs[0].id,rows.find(x=>x.input.platform==='타오바오').id);
 let imported=await api('/api/collect/seller/parse',{projectId:pid,productUrl:tb,html:'<video src="https://video.alicdn.com/fixture-a.mp4"></video>'});assert.equal(imported.result.count,1);
 const feed=await api('/api/collect/seller/feed',{projectId:pid,records:[{productUrl:tb,mediaUrl:'https://video.alicdn.com/invalid.mp4',title:'invalid fixture'},{productUrl:tb,mediaUrl:'https://evil.example/vid.mp4'}]});assert.equal(feed.count,1);assert.equal(feed.errors.length,1);
 const dl=await api('/api/collect/seller/download',{projectId:pid,ids:[...seller.map(x=>x.id),feed.itemIds[0]]});rows=await wait(pid,dl.jobs.map(x=>x.id));assert.equal(rows.filter(x=>x.status==='done').length,3);assert.equal(rows.filter(x=>x.status==='failed').length,1);
 s=await api('/api/projects/'+pid);seller=s.items.filter(x=>x.origin==='seller'&&x.local_path);assert.equal(seller.length,3);
 assert.equal(new Set(seller.map(x=>x.sha256)).size,1);assert.equal(new Set(seller.map(x=>x.local_path)).size,1);assert.ok(seller.every(x=>x.rights_confirmed===0&&x.metadata.width===720&&x.metadata.height===1280));
 await api('/api/board/'+pid+'/select',{ids:seller.slice(0,2).map(x=>x.id)});await api('/api/projects/'+pid+'/script',{text:'첫 장면\n두 번째 장면',voiceMode:'none'});await api('/api/projects/'+pid+'/timeline',{secondsPerLine:1,fontSize:54});let j=await api('/api/export/'+pid,{kind:'mp4'});for(let i=0;i<100;i++){j=await api('/api/jobs/'+j.id);if(['done','failed'].includes(j.status))break;await new Promise(r=>setTimeout(r,250))}assert.equal(j.status,'done',j.error);
 await down();await up();s=await api('/api/projects/'+pid);assert.ok(s.render);assert.equal(s.items.filter(x=>x.origin==='seller'&&x.local_path).length,3);assert.equal(s.selection.items[0].url,seller[0].url);
 assert.deepEqual(await api(catalogPath+'/'+catalogId),rematched);
 assert.deepEqual(await api(coupang),{configured:false,credentialSource:'none'});
 assert.equal((await api(catalogPath+'/'+domesticId)).reference.title,domesticProduct.title);
 assert.equal((await api('/api/projects/'+domesticId)).product_url,domesticProduct.url);
 assert.deepEqual(await api(checkPath),verified);
 assert.equal(await api(catalogPath+'/live-check/'+pid),null);
 const diagnostics=fs.readFileSync(path.join(data,'projects',catalogId,'aliexpress-search-check.json'),'utf8');
 assert.ok(!diagnostics.includes('fixture-secret')&&!diagnostics.includes('fixture-tracking')&&!diagnostics.includes('live-fixture.mp4'));
 await assert.rejects(api(catalogPath+'/collect',{projectId:catalogId,revision:live.revision,urls:[live.matches[0].productUrl]}),/변경됐습니다/);
 assert.deepEqual(await api(affiliate),{configured:false,credentialSource:'none'});
 assert.deepEqual(await api(imageSignature),{configured:false,session:false});
 assert.ok((await api('/api/projects/'+catalogId)).items.find(x=>x.id===officialItem.id).local_path);
 console.log('Seller collection: signed official API fixture, rejected invalid videos, preserved provenance and catalog, in-memory keys, 4 fixture platforms, SHA dedup and 1080x1920 render');
});
