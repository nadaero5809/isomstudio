const test=require('node:test'),assert=require('node:assert/strict'),path=require('node:path'),fs=require('node:fs'),os=require('node:os'),net=require('node:net'),crypto=require('node:crypto'),{spawn,spawnSync}=require('node:child_process');const {runtime}=require('../tools/runtime.cjs');const {validateTimeline}=require('../packages/timeline/validate.cjs');
const rt=runtime(),data=fs.mkdtempSync(path.join(os.tmpdir(),'isom-mvp-')),token=crypto.randomBytes(32).toString('hex');let child,origin;
async function port(){return new Promise(resolve=>{const s=net.createServer();s.listen(0,'127.0.0.1',()=>{const p=s.address().port;s.close(()=>resolve(p))})})}
async function up(){let p=await port();origin='http://127.0.0.1:'+p; child=spawn(rt.python,['-u',path.join(rt.root,'sidecar/app/main.py')],{env:{...process.env,SIDECAR_PORT:String(p),SIDECAR_TOKEN:token,ISOM_DATA_DIR:data,ISOM_FFMPEG:rt.ffmpeg,ISOM_FFPROBE:rt.ffprobe},cwd:rt.root,windowsHide:true,stdio:['ignore','ignore','pipe']});let stderr='';child.stderr.on('data',b=>stderr+=b);for(let i=0;i<100;i++){try{await api('/health');return}catch{}if(child.exitCode!==null)throw Error(stderr);await new Promise(r=>setTimeout(r,100))}throw Error('sidecar startup '+stderr)}
async function down(){if(child&&child.exitCode===null){let done=new Promise(r=>child.once('exit',r));child.kill();await done}}
async function api(p,body){const r=await fetch(origin+p,{method:body===undefined?'GET':'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});let j=await r.json();if(!j.ok)throw Error(j.error);return j.data}
test('구동, 인증, 샘플부터 MP4까지, 재실행 저장 확인',{timeout:180000},async t=>{
 await up();t.after(down);assert.equal((await fetch(origin+'/api/projects')).status,401);
 let list=await api('/api/projects');assert.equal(list.length,1);let p=list[0];assert.equal(p.sample,1);assert.equal(p.items.length,3);assert.equal(p.stage,'ST1');
 let sel=await api('/api/board/'+p.id+'/select',{ids:p.items.map(x=>x.id)});assert.equal(sel.items.length,3);
 await api('/api/projects/'+p.id+'/script',{text:'작은 청소기 샘플입니다.\n책상 위 사용 장면을 확인하세요.\n크기와 구성을 비교해 보세요.',voiceMode:'none'});
 let timeline=await api('/api/projects/'+p.id+'/timeline',{secondsPerLine:1,fontSize:54});validateTimeline(timeline);assert.equal(timeline.duration,3);
 let j=await api('/api/export/'+p.id,{kind:'mp4'});for(let i=0;i<120;i++){j=await api('/api/jobs/'+j.id);if(['done','failed'].includes(j.status))break;await new Promise(r=>setTimeout(r,500))}
 assert.equal(j.status,'done',j.error);
 let out=path.join(data,'projects',p.id,j.output);let ff=spawnSync(rt.ffprobe,['-v','error','-show_entries','stream=width,height,r_frame_rate:format=duration','-of','json',out],{encoding:'utf8'});assert.equal(ff.status,0);let info=JSON.parse(ff.stdout);assert.equal(info.streams[0].width,1080);assert.equal(info.streams[0].height,1920);assert.equal(info.streams[0].r_frame_rate,'30/1');assert.ok(Math.abs(Number(info.format.duration)-3)<.1);console.log('MP4 '+out+' '+JSON.stringify(info));
 await api('/api/projects/'+p.id+'/seo',{title:'샘플 쇼츠',description:'샘플 테스트',hashtags:'#샘플 #쇼츠'});assert.equal((await api('/api/projects/'+p.id)).stage,'ST7');await api('/api/projects/'+p.id+'/finish',{});assert.equal((await api('/api/projects/'+p.id)).stage,'DONE');
 const n=await api('/api/projects',{title:'테스트 상품',url:'https://www.coupang.com/vp/products/123'});assert.equal(n.project_no,2);await api('/api/start/resolve',{projectId:n.id,title:'테스트 상품',url:'https://www.coupang.com/vp/products/123'});assert.equal((await api('/api/projects/'+n.id)).items[0].platform,'쿠팡');await assert.rejects(api('/api/board/'+n.id+'/select',{ids:['missing']}));await down();await up();assert.equal((await api('/api/projects/'+p.id)).stage,'DONE');assert.equal((await api('/api/projects')).length,2);console.log('data persistence: OK');
});

test('reused video renders separate source positions', {timeout:90000}, async t => {
 await up();
 t.after(down);
 const project=await api('/api/projects',{title:'반복 영상 구간 테스트'});
 const input=path.join(data,'distinct-scenes.mp4');
 const fixture=spawnSync(rt.ffmpeg,['-v','error','-f','lavfi','-i','color=red:s=180x320:d=1.5','-f','lavfi','-i','color=blue:s=180x320:d=1.5','-filter_complex','[0:v][1:v]concat=n=2:v=1:a=0','-c:v','libx264','-pix_fmt','yuv420p',input],{encoding:'utf8'});
 assert.equal(fixture.status,0,fixture.stderr);
 const upload=await fetch(origin+'/api/projects/'+project.id+'/import',{
  method:'POST',headers:{Authorization:'Bearer '+token,'X-File-Name':'distinct-scenes.mp4'},body:fs.readFileSync(input),
 });
 const item=await upload.json();
 assert.ok(item.ok,item.error);
 await api('/api/board/'+project.id+'/select',{ids:[item.data.id]});
 await api('/api/projects/'+project.id+'/script',{text:'첫 번째 장면\n두 번째 장면',voiceMode:'none'});
 const timeline=await api('/api/projects/'+project.id+'/timeline',{secondsPerLine:1});
 assert.deepEqual(timeline.tracks[0].clips.map(clip=>clip.source.in),[0,2.04]);
 let job=await api('/api/export/'+project.id,{kind:'mp4'});
 for(let i=0;i<100&&!['done','failed'].includes(job.status);i++){
  await new Promise(r=>setTimeout(r,250));
  job=await api('/api/jobs/'+job.id);
 }
 assert.equal(job.status,'done',job.error);
 const out=path.join(data,'projects',project.id,job.output);
 for(const [time,channel] of [['0.25',0],['1.25',2]]){
  const frame=spawnSync(rt.ffmpeg,['-v','error','-ss',time,'-i',out,'-vf','crop=16:16:480:120,scale=1:1','-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','pipe:1']);
  assert.equal(frame.status,0,frame.stderr.toString());
  assert.ok(frame.stdout[channel]>180,`Expected source color for ${time}s`);
 }
});
