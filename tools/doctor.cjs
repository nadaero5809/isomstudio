const{spawnSync}=require('node:child_process'),{runtime}=require('./runtime.cjs'),fs=require('node:fs'),path=require('node:path');
const rt=runtime();function probe(command,args){const r=spawnSync(command,args,{encoding:'utf8',timeout:12000,windowsHide:true});return r.status===0?String(r.stdout||r.stderr).split(/\r?\n/)[0]:'미확인'}
console.log('Isom Studio v0.2 · 실행 환경 점검');
console.log('Node',process.version);console.log('Python',probe(rt.python,['--version']));console.log('FFmpeg',probe(rt.ffmpeg,['-version']));console.log('FFprobe',probe(rt.ffprobe,['-version']));
for(const name of ['react','react-dom','vite','electron'])try{console.log(name,require(require.resolve(name+'/package.json',{paths:[rt.root]})).version)}catch{console.log(name,'미설치')}
console.log('Web build',fs.existsSync(path.join(rt.root,'apps/web/dist/index.html'))?'준비됨':'빌드 필요');
const deps=spawnSync(rt.python,['-c','import importlib.util as u; print("FastAPI",bool(u.find_spec("fastapi")),"uvicorn",bool(u.find_spec("uvicorn")),"Pillow",bool(u.find_spec("PIL")))'],{encoding:'utf8',windowsHide:true});
console.log(String(deps.stdout||'Python dependencies unverified').trim());
console.log('YouTube Data API',process.env.ISOM_YOUTUBE_API_KEY?'키 설정됨 (호출 미검증)':'미설정 (직접 검색)');
console.log('Electron sandbox: Windows ACL/실행 계정에 따라 확인 필요. 보안 설정을 변경하지 않습니다.');
