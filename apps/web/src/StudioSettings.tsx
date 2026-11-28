import React,{useEffect,useState} from 'react';
import {sourcePlatforms} from './features/board/collection';
import {PublicationFields,emptyPublication,type PublicationValues} from './Publication';

export type Api=<T>(path:string,body?:unknown)=>Promise<T>;
export type MusicOptions={mode:'default'|'random'|'track'|'none';track:string;volume:number};
type Track={id:string;name:string;duration:number};
type MusicLibrary={options:MusicOptions;tracks:Track[]};
type Storage={path:string;free:number;state:string;progress:number;error?:string;target?:string};
type Codex={state:string;version?:string;path?:string};
const stateText:Record<string,string>={signed_out:'로그인 전',checking:'로그인 확인 중',connected:'연결됨',check:'만료·확인 필요',unknown:'상태 확인 불가'};

export function MusicFields({options,tracks,change}:{options:MusicOptions;tracks:Track[];change:(value:MusicOptions)=>void}){
  return <div className="compact-row wrap">
    <label>배경음악 <select className="in" value={options.mode} onChange={e=>change({...options,mode:e.target.value as MusicOptions['mode']})}>
      <option value="default">기본 음악</option><option value="random">내 음악 무작위</option>
      <option value="track">지정 곡</option><option value="none">사용 안 함</option>
    </select></label>
    {options.mode==='track'&&<label>음원 <select className="in" value={options.track} onChange={e=>change({...options,track:e.target.value})}>
      <option value="">곡 선택</option>{options.track&&!tracks.some(track=>track.id===options.track)&&<option value={options.track}>편에 저장된 음원</option>}
      {tracks.map(track=><option key={track.id} value={track.id}>{track.name} · {track.duration.toFixed(1)}초</option>)}
    </select></label>}
    {options.mode!=='none'&&<label>볼륨 {Math.round(options.volume*100)}% <input aria-label="배경음악 볼륨" type="range" min="0" max="100" value={Math.round(options.volume*100)} onChange={e=>change({...options,volume:Number(e.target.value)/100})}/></label>}
  </div>;
}

export function useMusicLibrary(request:Api){
  const [library,setLibrary]=useState<MusicLibrary|null>(null);
  useEffect(()=>{let active=true;void request<MusicLibrary>('/api/settings/bgm').then(value=>{if(active)setLibrary(value)}).catch(()=>{});return()=>{active=false}},[request]);
  return library;
}

export function ProjectMusic({projectId,request,refresh}:{projectId:string;request:Api;refresh:()=>Promise<unknown>}){
  const library=useMusicLibrary(request);
  const [options,setOptions]=useState<MusicOptions|null>(null),[status,setStatus]=useState(''),[busy,setBusy]=useState(false);
  const route='/api/projects/'+projectId+'/music';
  useEffect(()=>{void request<MusicOptions>(route).then(setOptions).catch(()=>{});},[route,request]);
  if(!options)return null;
  return <details className="panel settings-extra"><summary>이 편의 배경음악</summary>
    <MusicFields options={options} tracks={library?.tracks||[]} change={setOptions}/>
    <button className="btn sm" disabled={busy} onClick={async()=>{
      setBusy(true);
      try{const result=await request<{message:string}>(route,options);setStatus(result.message);await refresh()}
      catch(error){setStatus(String(error instanceof Error?error.message:error))}
      finally{setBusy(false)}
    }}>배경음악 적용 · 새 영상 만들기</button>
    {status&&<small role="status">{status}</small>}
  </details>;
}

export function StudioSettings({request,upload,readTrack,refreshCodex,initialPlatform,section}:{request:Api;upload:(file:File)=>Promise<unknown>;
  readTrack:(id:string)=>Promise<Blob>;refreshCodex:()=>void;initialPlatform?:string;section:'codex'|'platforms'|'files'}){
  const [status,setStatus]=useState(''),[busy,setBusy]=useState(false);
  const [codex,setCodex]=useState<Codex|null>(null),[cliPath,setCliPath]=useState('');
  const [platforms,setPlatforms]=useState<Record<string,string>>({});
  const [library,setLibrary]=useState<MusicLibrary|null>(null),[listening,setListening]=useState('');
  const [storage,setStorage]=useState<Storage|null>(null),[folder,setFolder]=useState('');
  const [preset,setPreset]=useState<PublicationValues>(emptyPublication('ko'));
  const [presets,setPresets]=useState<Record<string,PublicationValues>>({});
  async function run(callback:()=>Promise<unknown>){
    setBusy(true);setStatus('');
    try{await callback()}catch(error){setStatus(error instanceof Error?error.message:String(error))}
    finally{setBusy(false)}
  }
  useEffect(()=>{
    if(section==='codex')void request<Codex>('/api/settings/codex').then(setCodex).catch(()=>setStatus('CLI 상태를 읽지 못했습니다.'));
    if(section==='files'){
      void request<MusicLibrary>('/api/settings/bgm').then(setLibrary).catch(()=>{});
      void request<Record<string,PublicationValues>>('/api/settings/publication').then(value=>{setPresets(value);if(value.ko)setPreset(value.ko)}).catch(()=>{});
    }
    const load=()=>{
      if(section==='platforms')void request<Record<string,string>>('/api/collect/browser/platforms').then(setPlatforms).catch(()=>{});
      if(section==='files')void request<Storage>('/api/settings/storage').then(setStorage).catch(()=>{});
    };
    load();
    if(section==='codex')return;
    const timer=window.setInterval(load,1400);
    return()=>window.clearInterval(timer);
  },[request,section]);
  useEffect(()=>()=>{if(listening)URL.revokeObjectURL(listening)},[listening]);
  const notice=status&&<small role="status">{status}</small>;
  if(section==='codex')return <div className="stack">
    <div className="compact-row wrap"><span className="tag b">Codex CLI</span><b>{codex?({available:'감지됨',login:'로그인 필요',missing:'실행 파일 없음',error:'실행 오류'}[codex.state]||codex.state):'확인 중'}</b>
      {codex?.version&&<small>{codex.version}</small>}
      <button className="btn xs" disabled={busy} onClick={()=>run(async()=>{setCodex(await request('/api/settings/codex',{}));refreshCodex()})}>다시 검색</button></div>
    <details><summary>실행 파일 상세</summary>{codex?.path&&<small className="mono">{codex.path}</small>}
      <div className="compact-row wrap"><input className="in" value={cliPath} onChange={e=>setCliPath(e.target.value)} aria-label="Codex 실행 파일" placeholder="codex.exe 전체 경로"/>
        <button className="btn xs" disabled={busy||!cliPath.trim()} onClick={()=>run(async()=>{setCodex(await request('/api/settings/codex',{path:cliPath.trim()}));refreshCodex()})}>실행 파일 지정</button>
        <button className="btn xs" disabled={busy} onClick={()=>run(async()=>{setCliPath('');setCodex(await request('/api/settings/codex',{path:''}));refreshCodex()})}>자동 탐색</button></div>
    </details>{notice}
  </div>;
  if(section==='platforms')return <div className="platform-settings">
    {sourcePlatforms.map(name=><div key={name} className={'compact-row platform-setting'+(initialPlatform===name?' highlighted':'')}>
      <b>{name==='인스타'?'인스타그램':name}</b><small>{stateText[platforms[name]||'signed_out']}</small><div className="spacer"/>
      <button className="btn xs" disabled={busy} onClick={()=>run(async()=>{
        const result=await request<{state:string}>('/api/collect/browser/platforms',{platform:name,action:'login'});
        setPlatforms(previous=>({...previous,[name]:result.state}));
      })}>로그인</button>
      <button className="btn xs ghost" disabled={busy||!platforms[name]||platforms[name]==='signed_out'} onClick={()=>run(async()=>{
        await request('/api/collect/browser/platforms',{platform:name,action:'logout'});setPlatforms(previous=>({...previous,[name]:'signed_out'}));
      })}>로그아웃</button>
    </div>)}
    <small className="muted">열린 플랫폼 탭에서 직접 로그인하세요. 검색 전용 브라우저는 앱을 닫을 때 함께 종료됩니다.</small>{notice}
  </div>;
  return <>
    <section className="panel settings-extra stack"><h3>배경음악</h3>
      <div className="compact-row wrap">
        <button className="btn xs" onClick={()=>run(()=>request('/api/settings/storage/open',{folder:'bgm'}))}>폴더 열기</button>
        <label className="btn xs">파일 추가 <input aria-label="음원 파일 추가" type="file" accept=".mp3,.wav,.m4a" multiple hidden onChange={e=>{
          const files=Array.from(e.target.files||[]);e.target.value='';
          void run(async()=>{for(const file of files)await upload(file);setLibrary(await request('/api/settings/bgm'));setStatus('음원을 추가했습니다.')});
        }}/></label>
        <button className="btn xs" onClick={()=>run(async()=>setLibrary(await request('/api/settings/bgm')))}>목록 새로고침</button>
      </div>
      {library&&<><MusicFields options={library.options} tracks={library.tracks} change={options=>setLibrary({...library,options})}/>
        <button className="btn sm" disabled={busy} onClick={()=>run(async()=>{await request('/api/settings/bgm',library.options);setStatus('기본 배경음악을 저장했습니다.')})}>기본 BGM 저장</button>
        {library.tracks.map(track=><div key={track.id} className="compact-row"><span>{track.name} · {track.duration}초</span><button className="btn xs" onClick={()=>run(async()=>setListening(URL.createObjectURL(await readTrack(track.id))))}>미리 듣기</button></div>)}</>}
      {listening&&<audio controls autoPlay src={listening}/>}
    </section>
    <section className="panel settings-extra stack"><h3>저장 폴더</h3>
      {storage&&<><small className="mono">{storage.path}</small><small>남은 용량 {(storage.free/1024**3).toFixed(1)} GB</small></>}
      <div className="compact-row wrap">
        <button className="btn xs" onClick={()=>run(()=>request('/api/settings/storage/open',{folder:'data'}))}>현재 폴더 열기</button>
        <button className="btn xs" disabled={busy} onClick={()=>run(async()=>{
          const path=window.isom?.pickFolder?await window.isom.pickFolder():(await request<{path:string}>('/api/settings/storage/pick',{})).path;
          if(path)setFolder(path);
        })}>폴더 고르기</button></div>
      <label>옮길 경로 <input className="in" value={folder} onChange={e=>setFolder(e.target.value)}/></label>
      <button className="btn sm" disabled={busy||!folder.trim()||storage?.state==='moving'||storage?.state==='restart'} onClick={()=>run(async()=>setStorage(await request('/api/settings/storage/move',{path:folder})))}>이 폴더로 옮기기</button>
      {storage?.state==='moving'&&<div className="compact-row"><progress value={storage.progress} max={100}/><button className="btn xs" onClick={()=>run(()=>request('/api/settings/storage/cancel',{}))}>복사 취소</button></div>}
      {storage?.state==='restart'&&<p role="status">복사 완료 · {storage.target} · 앱을 닫고 다시 실행하세요.</p>}
      {storage?.error&&<small role="alert">{storage.error}</small>}
    </section>
    <section className="panel settings-extra stack"><h3>언어별 공통 게시 문구</h3>
      <PublicationFields value={preset} change={value=>setPreset(value.language===preset.language?value:presets[value.language]||emptyPublication(value.language))}/>
      <button className="btn sm" disabled={busy} onClick={()=>run(async()=>{setPresets(await request('/api/settings/publication',preset));setStatus('공통 게시 문구를 저장했습니다.')})}>공통 문구 저장</button>
    </section>{notice}
  </>;
}
