const test=require('node:test'),assert=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs'),os=require('node:os'),net=require('node:net'),crypto=require('node:crypto'),{spawn,spawnSync}=require('node:child_process');const {runtime}=require('../tools/runtime.cjs');
const rt=runtime();const data=fs.mkdtempSync(path.join(os.tmpdir(),'isom-collect-'));const token=crypto.randomBytes(32).toString('hex');let child,origin;
async function up(){const p=await new Promise(r=>{const s=net.createServer();s.listen(0,'127.0.0.1',()=>{const x=s.address().port;s.close(()=>r(x))})});origin='http://127.0.0.1:'+p;let env={...process.env,SIDECAR_PORT:''+p,SIDECAR_TOKEN:token,ISOM_DATA_DIR:data,ISOM_FFMPEG:rt.ffmpeg,ISOM_FFPROBE:rt.ffprobe};delete env.ISOM_YOUTUBE_API_KEY;child=spawn(rt.python,['-u',path.join(rt.root,'tests/seller_fixture_server.py')],{cwd:rt.root,env,windowsHide:true,stdio:['ignore','ignore','pipe']});let stderr='';child.stderr.on('data',b=>stderr+=b);for(let i=0;i<100;i++){try{await api('/health');return}catch{}if(child.exitCode!==null)throw Error(stderr);await new Promise(r=>setTimeout(r,100))}throw Error('startup '+stderr)}
async function down(){if(child&&child.exitCode===null){const wait=new Promise(r=>child.once('exit',r));child.kill();await wait}}
async function api(p,body){const r=await fetch(origin+p,{method:body===undefined?'GET':'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});const j=await r.json();if(!j.ok)throw Error(j.error);return j.data}
async function upload(pid,sourceId,rights,bytes){const h={Authorization:'Bearer '+token,'X-File-Name':'authorized.png','X-Rights-Confirmed':rights?'1':'0','Content-Type':'application/octet-stream'};if(sourceId)h['X-Source-Id']=sourceId;const r=await fetch(origin+'/api/projects/'+pid+'/import',{method:'POST',headers:h,body:bytes});const j=await r.json();if(!j.ok)throw Error(j.error);return j.data}
test('collection sessions, URL dedup, file provenance, SSE, DB persistence and rendering recovery',{timeout:180000},async t=>{
 await up();t.after(down);assert.equal((await api('/health')).tables,17);
 const staticRes=await fetch(origin+'/');assert.equal(staticRes.status,200);assert.match(await staticRes.text(),/Isom Studio/);
 const caps=await api('/api/collect/capabilities');assert.equal(caps.length,6);assert.equal(caps.find(x=>x.platform==='유튜브').status,'not_configured');
 const sample=(await api('/api/projects'))[0];const bytes=fs.readFileSync(path.join(data,'projects',sample.id,sample.items[0].local_path));
 const p=await api('/api/projects',{title:'미니 청소기',url:'https://www.coupang.com/vp/products/123'});const pid=p.id;
 const body={projectId:pid,queries:{ko:'미니 청소기',zh:'迷你吸尘器',en:'mini vacuum'},sources:['타오바오','틱톡','더우인','샤오홍슈','인스타','유튜브']};
 const board=await api('/api/collect/search',body);assert.equal(board.sources.length,6);assert.equal(board.sources.find(x=>x.platform==='타오바오').query,'迷你吸尘器');assert.equal(board.sources.find(x=>x.platform==='유튜브').state,'not_configured');
 assert.equal((await api('/api/collect/search',body)).id,board.id);assert.equal((await api('/api/board/'+board.id)).project_id,pid);
 let searchResult;
 for(let i=0;i<60;i++){
  searchResult=await api('/api/board/'+board.id);
  if(!searchResult.sources.some(x=>['queued','running'].includes(x.state)))break;
  await new Promise(resolve=>setTimeout(resolve,100));
 }
 assert.equal(searchResult.sources.find(x=>x.platform==='더우인').count,1);
 assert.equal(searchResult.sources.find(x=>x.platform==='타오바오').count,1);
 assert.equal(searchResult.sources.find(x=>x.platform==='샤오홍슈').state,'blocked');
 const importPublic='/api/collect/public/import';
 const xhsText='샤오홍슈 예시 https://www.xiaohongshu.com/discovery/item/6432faab000000001234abcd?xsec_token=hidden\nhttps://xhslink.com/a/test123';
 const copied=await api(importPublic,{projectId:pid,platform:'샤오홍슈',html:'<script>https://www.xiaohongshu.com/explore/6432faab000000001234abce</script>',text:xhsText});
 assert.equal(copied.count,2);assert.equal(copied.shortLinks,1);
 const rebuilt=await api(importPublic,{projectId:pid,platform:'샤오홍슈',html:'<a href="/explore/6432faab000000001234abcd">샤오홍슈 예시</a>',text:''});
 assert.deepEqual(rebuilt.itemIds,[copied.itemIds[0]]);
 await assert.rejects(api(importPublic,{projectId:pid,platform:'샤오홍슈',text:'https://private.example/item/1'}),/주소를 찾지 못했습니다/);
 const publicItems=(await api('/api/projects/'+pid)).items;
 assert.ok(publicItems.some(x=>x.metadata.source==='public-search'&&x.platform==='더우인'));
 assert.equal(publicItems.find(x=>x.id===copied.itemIds[0]).url,'https://www.xiaohongshu.com/explore/6432faab000000001234abcd');
 const one=await api('/api/projects/'+pid+'/source',{title:'판매자 상품 A',url:'https://item.taobao.com/item.htm?id=123&spm=track'});const duplicate=await api('/api/projects/'+pid+'/source',{title:'중복',url:'https://www.taobao.com/item.htm?id=123&utm_source=other'});assert.equal(one.id,duplicate.id);
 await api('/api/board/'+board.id+'/select',{ids:[one.id]});assert.equal((await api('/api/projects/'+pid)).stage,'ST2');
 const asset=await upload(pid,one.id,false,bytes);assert.equal(asset.id,one.id);assert.equal(asset.url,one.url);assert.equal(asset.kind,'image');assert.equal(asset.rights_confirmed,0);
 const two=await api('/api/projects/'+pid+'/source',{title:'판매자 상품 B',url:'https://www.aliexpress.com/item/321.html'});let attached=await upload(pid,two.id,true,bytes);assert.equal(attached.local_path,asset.local_path);assert.equal(attached.sha256,asset.sha256);
 const batch=await api('/api/collect/import',{projectId:pid,text:'기존 후보\thttps://item.taobao.com/item.htm?id=123\n새 상품\thttps://detail.1688.com/offer/998.html\nnot a url'});assert.equal(batch.added,1);assert.equal(batch.duplicates,1);assert.equal(batch.errors.length,1);
 const d=await api('/api/board/'+board.id+'/detail',{ids:[one.id,two.id]});assert.equal(d.length,2);assert.equal(d[0].state,'manual');
 await api('/api/board/'+board.id+'/select',{ids:[two.id,one.id]});let s=await api('/api/projects/'+pid);assert.deepEqual(s.selection.items.map(x=>x.id),[two.id,one.id]);assert.equal(s.stage,'ST3');
 const third=await api('/api/projects',{title:'다른 편'});const dupOther=await api('/api/projects/'+third.id+'/source',{title:'다른 편 후보',url:'https://item.taobao.com/item.htm?id=123'});
 assert.equal(dupOther.used_by[0].id,pid);
 const controller=new AbortController();const event=await fetch(origin+'/api/events',{headers:{Authorization:'Bearer '+token},signal:controller.signal});assert.match(event.headers.get('content-type'),/text\/event-stream/);const reader=event.body.getReader();const chunk=await reader.read();assert.match(Buffer.from(chunk.value).toString(),/event: log/);controller.abort();
 await api('/api/projects/'+pid+'/script',{text:'테스트 첫 장면\n두 번째 장면',voiceMode:'none'});
 const timeline=await api('/api/projects/'+pid+'/timeline',{secondsPerLine:1,fontSize:54});
 // Simulate an interrupted queued render by writing a legitimate recovery row to the isolated test database.
 await down();
 const py='import sqlite3,json,hashlib,sys; db=sqlite3.connect(sys.argv[1]); t=json.load(open(sys.argv[2],encoding="utf-8")); h=hashlib.sha256(json.dumps(t,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest(); db.execute("INSERT INTO jobs(id,project_id,kind,status,progress,payload_hash,created_at,updated_at,payload_json) VALUES(?,?,?,?,?,?,?,?,?)",("job_recovery",t["id"],"render.final","running",0.3,h,"2026-11-25T00:00:00Z","2026-11-25T00:00:00Z",json.dumps({"timelineHash":h}))); db.commit()';
 const pyResult=spawnSync(rt.python,['-c',py,path.join(data,'app.db'),path.join(data,'projects',pid,'timeline.json')],{encoding:'utf8'});assert.equal(pyResult.status,0,pyResult.stderr);
 await up();let j;for(let i=0;i<160;i++){j=await api('/api/jobs/job_recovery');if(j.status==='done'||j.status==='failed'||j.status==='interrupted')break;await new Promise(r=>setTimeout(r,400))}
 assert.equal(j.status,'done',j.error);s=await api('/api/projects/'+pid);assert.equal(s.stage,'ST6');assert.equal(s.board.id,board.id);assert.equal(s.selection.items[0].url,two.url);
 assert.equal((await api('/health')).schemaVersion,2);console.log('17 tables; 6-source plan; URL/SHA256 dedup; provenance persisted; streaming SSE; recovered real MP4');
});
