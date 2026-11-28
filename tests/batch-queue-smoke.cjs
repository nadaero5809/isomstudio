const assert=require('node:assert/strict');
const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),net=require('node:net'),crypto=require('node:crypto');
const {spawn,spawnSync}=require('node:child_process');
const {once}=require('node:events');
const rt=require('../tools/runtime.cjs').runtime();
const sleep=milliseconds=>new Promise(resolve=>setTimeout(resolve,milliseconds));

(async()=>{
  const data=fs.mkdtempSync(path.join(os.tmpdir(),'isom-batch-'));
  for(const [index,color] of ['red','blue','yellow','green'].entries()){
    const result=spawnSync(rt.ffmpeg,['-v','error','-f','lavfi','-i','color=c='+color+':s=160x240:r=30:d=2.4',
      '-c:v','libx264','-threads','1',path.join(data,'animal-'+index+'.mp4')]);
    assert.equal(result.status,0);
  }
  const port=await new Promise(resolve=>{const server=net.createServer().listen(0,'127.0.0.1',()=>{
    const selected=server.address().port;server.close(()=>resolve(selected));
  })});
  const secret=crypto.randomBytes(32).toString('hex'),origin='http://127.0.0.1:'+port;
  const headers={Authorization:'Bearer '+secret};
  const server=spawn(rt.python,['-B',path.join(rt.root,'tests/seller_fixture_server.py')],{stdio:'ignore',windowsHide:true,
    env:{...process.env,ISOM_FIXTURE_FAMOUS:'partial',ISOM_DATA_DIR:data,ISOM_FFPROBE:rt.ffprobe,ISOM_FFMPEG:rt.ffmpeg,SIDECAR_TOKEN:secret,SIDECAR_PORT:String(port)}});
  const closed=once(server,'exit');
  async function request(route,body){
    const response=await fetch(origin+route,{method:body?'POST':'GET',headers:{...headers,'Content-Type':'application/json'},
      body:body?JSON.stringify(body):undefined});
    const result=await response.json();
    assert.ok(result.ok,result.error);
    return result.data;
  }
  async function until(condition,limit=240){
    for(let i=0;i<limit;i++){const result=await condition();if(result)return result;await sleep(100)}
    throw Error('Timed out waiting for production');
  }
  try{
    await until(()=>request('/health').catch(()=>null),60);
    const route='/api/production/famous/start',requestId=crypto.randomUUID();
    const options={sites:[],count:3,category:'funny',requestId,rankOptions:{blur:'off'}};
    const original=await request(route,options);
    const duplicate=await request(route,options);
    assert.equal(duplicate.id,original.id);
    const batch=await until(async()=>{
      const result=(await request('/api/projects')).filter(item=>item.production?.batchId===requestId);
      return result.length===3&&result.every(item=>item.production.state==='sources')?result:null;
    });
    assert.equal(new Set(batch.map(item=>item.production.theme.id)).size,3);
    const first=batch.find(item=>item.production.batchIndex===1);
    const second=batch.find(item=>item.production.batchIndex===2);
    assert.ok(first.production.activity.at(-1).at<=second.production.activity.find(event=>event.message.includes('제작 시작')).at);
    const topic='고양이가 낮은 선반으로 뛰는 순간';
    const direct=await request(route,{sites:[],count:1,topic,requestId:crypto.randomUUID(),rankOptions:{blur:'off'},
      music:{mode:'none',track:'',volume:.2}});
    assert.equal(direct.production.theme.title,topic);
    assert.equal(direct.production.theme.queries.ko,topic);
    await until(async()=>{const p=await request('/api/projects/'+direct.id);return p.production.state==='sources'});
    for(const index of [2,3]){
      const filename='animal-'+index+'.mp4';
      const response=await fetch(origin+'/api/projects/'+direct.id+'/import',{method:'POST',
        headers:{...headers,'Content-Type':'application/octet-stream','X-File-Name':filename},body:fs.readFileSync(path.join(data,filename))});
      const result=await response.json();assert.ok(result.ok,result.error);
    }
    const final=await until(async()=>{
      const p=await request('/api/projects/'+direct.id);
      return p.render&&p.seo?.metadataSource?p:null;
    });
    assert.equal(final.timeline.tracks.some(track=>track.id==='music'),false);
    assert.equal(final.seo.coverText.length,2);
    assert.match(final.seo.description,/creativecommons\.org/);
    const playback=await request('/api/projects/'+direct.id+'/preview');
    const response=await fetch(origin+playback.path,{headers:{Range:'bytes=0-1023'}});
    assert.equal(response.status,206);
    assert.equal((await response.arrayBuffer()).byteLength,1024);
    const seo=await request('/api/projects/'+direct.id+'/publication',
      {language:'ko',line1:'고양이 점프',line2:'하이라이트',title:'수정한 제목',description:final.seo.description});
    assert.equal(seo.title,'수정한 제목');
    assert.equal((await request('/api/projects/'+direct.id)).render.path,final.render.path);
    const cover=await fetch(origin+'/api/projects/'+direct.id+'/cover',{headers});
    assert.equal(cover.headers.get('content-type'),'image/jpeg');
    assert.ok((await cover.arrayBuffer()).byteLength>1000);
    console.log('PASS deduplicated 3-episode queue, direct topic, silent BGM option, publishing artwork and Range preview');
  }finally{
    server.kill();await closed;
  }
})().catch(error=>{console.error(error);process.exitCode=1});
