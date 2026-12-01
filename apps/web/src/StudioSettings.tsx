import React,{useEffect,useRef,useState} from 'react';
import {sourcePlatforms} from './features/board/collection';
import {PublicationFields,emptyPublication,type PublicationValues} from './Publication';

export type Api=<T>(path:string,body?:unknown)=>Promise<T>;
export type MusicOptions={mode:'default'|'random'|'track'|'none';track:string;volume:number};
type Track={id:string;name:string;duration:number};
type MusicLibrary={options:MusicOptions;tracks:Track[]};
type Storage={path:string;free:number;state:string;progress:number;error?:string;target?:string};
type Codex={state:string;version?:string;path?:string};
type LoginState='signed_out'|'checking'|'connected'|'check'|'closed'|'unknown'|'external';
const loginStates:Record<LoginState,{label:string;tone:string;detail:string}>={
  signed_out:{label:'로그인 전',tone:'n',detail:'로그인 창을 열어 계정에 로그인하세요.'},
  checking:{label:'확인 중',tone:'b',detail:'플랫폼 화면에서 로그인 상태를 확인하고 있습니다.'},
  connected:{label:'로그인됨',tone:'g',detail:'검색 전용 Chrome에서 계정 프로필을 확인했습니다.'},
  check:{label:'로그인 필요',tone:'y',detail:'열린 Chrome 창에서 로그인 또는 인증을 완료하세요.'},
  closed:{label:'창 닫힘',tone:'y',detail:'상태 확인을 누르면 같은 검색 세션에서 플랫폼 페이지를 다시 엽니다.'},
  unknown:{label:'확인 불가',tone:'y',detail:'플랫폼 화면에서 프로필을 확인한 뒤 상태 확인을 누르세요.'},
  external:{label:'Chrome에서 확인',tone:'b',detail:'유튜브 로그인 상태는 일반 Chrome 오른쪽 위의 프로필에서 확인하세요. 앱의 자동 검색은 YouTube Data API 키를 사용합니다.'},
};
const loginPlatforms=['유튜브','틱톡','샤오홍슈',...sourcePlatforms.filter(name=>!['유튜브','틱톡','샤오홍슈'].includes(name))];

export function AudioPreview({ids,readTrack,volume=1,label,disabled=false}:{ids:string[];readTrack:(id:string)=>Promise<Blob>;
  volume?:number;label:string;disabled?:boolean}){
  const [requested,setRequested]=useState<{id:string}|null>(null);
  const [source,setSource]=useState('');
  const [error,setError]=useState('');
  const audio=useRef<HTMLAudioElement>(null);
  useEffect(()=>{
    if(!requested)return;
    let active=true,url='';
    void readTrack(requested.id).then(file=>{
      if(!active)return;
      url=URL.createObjectURL(file);
      setSource(url);
    }).catch(reason=>{if(active)setError(reason instanceof Error?reason.message:'음원을 불러오지 못했습니다.');});
    return ()=>{active=false;if(url)URL.revokeObjectURL(url);};
  },[requested,readTrack]);
  useEffect(()=>{if(audio.current)audio.current.volume=volume;},[volume,source]);
  return <div className="music-preview">
    <span>미리 듣기</span>
    {!source&&<button type="button" className="btn sm" aria-label={label+' 미리 듣기'} disabled={disabled||!ids.length||!!requested&&!error}
      onClick={()=>{setError('');setRequested({id:ids[Math.floor(Math.random()*ids.length)]});}}>{requested&&!error?'불러오는 중…':'▶ 재생'}</button>}
    {source&&<audio ref={audio} controls autoPlay aria-label={label+' 미리 듣기 재생기'} src={source}
      onError={()=>{setSource('');setError('음원을 재생하지 못했습니다.');}}/>}
    {error&&<small role="alert">{error}</small>}
  </div>;
}

export function MusicFields({options,tracks,change,preview}:{options:MusicOptions;tracks:Track[];change:(value:MusicOptions)=>void;
  preview?:{readTrack:(id:string)=>Promise<Blob>;category:string}}){
  const track=tracks.find(item=>item.id===options.track);
  const selected=options.mode==='track'?'track:'+options.track:options.mode;
  const previewIds=options.mode==='random'?tracks.map(item=>item.id):
    options.mode==='track'&&track?[track.id]:options.mode==='default'&&preview?['default-'+preview.category]:[];
  return <div className={'compact-row wrap music-fields'+(preview?' with-music-preview':'')}>
    <label className="music-choice">배경음악 <select className="in" aria-label="배경음악" value={selected} onChange={e=>{
      const value=e.target.value;
      change(value.startsWith('track:')?{...options,mode:'track',track:value.slice(6)}:
        {...options,mode:value as 'default'|'random'|'none'});
    }}>
      <option value="default">기본 음악</option><option value="random">내 음악 무작위</option>
      <option value="none">사용 안 함</option>
      {options.mode==='track'&&!track&&<option disabled value={selected}>{options.track?'편에 저장된 음원':'곡 선택'}</option>}
      {!!tracks.length&&<optgroup label="내 음악">
        {tracks.map(item=><option key={item.id} value={'track:'+item.id}>{item.name} · {item.duration.toFixed(1)}초</option>)}
      </optgroup>}
    </select></label>
    {options.mode!=='none'&&<label className="music-volume">볼륨 {Math.round(options.volume*100)}% <input aria-label="배경음악 볼륨" type="range" min="0" max="100" value={Math.round(options.volume*100)} onChange={e=>change({...options,volume:Number(e.target.value)/100})}/></label>}
    {preview&&options.mode!=='none'&&<AudioPreview key={selected+'/'+preview.category} ids={previewIds} readTrack={preview.readTrack} volume={options.volume} label="배경음악"/>}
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
  const [platforms,setPlatforms]=useState<Record<string,LoginState>>({});
  const [platformStatus,setPlatformStatus]=useState('');
  const [platformError,setPlatformError]=useState('');
  const [platformBusy,setPlatformBusy]=useState('');
  const platformPollVersion=useRef(0);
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
      if(section==='platforms'&&platformPollVersion.current%2===0){
        const version=platformPollVersion.current;
        void request<Record<string,LoginState>>('/api/collect/browser/platforms').then(states=>{
          if(platformPollVersion.current===version)setPlatforms(states);
        }).catch(()=>{});
      }
      if(section==='files')void request<Storage>('/api/settings/storage').then(setStorage).catch(()=>{});
    };
    load();
    if(section==='codex')return;
    const timer=window.setInterval(load,1400);
    return()=>window.clearInterval(timer);
  },[request,section]);
  useEffect(()=>()=>{if(listening)URL.revokeObjectURL(listening)},[listening]);
  async function platformAction(name:string,label:string,action:'login'|'logout'|'check'){
    if(platformPollVersion.current%2!==0)return;
    platformPollVersion.current++;
    setPlatformBusy(name);setPlatformError('');
    setPlatformStatus(action==='login'?`Chrome에서 ${label} 로그인 창을 여는 중입니다.`:'');
    try{
      const {state}=await request<{state:LoginState}>('/api/collect/browser/platforms',{platform:name,action});
      setPlatforms(previous=>({...previous,[name]:state}));
      setPlatformStatus(state==='external'
        ? (action==='login'?'Chrome에서 Google 로그인 화면을 열었습니다.':'Chrome에서 유튜브를 열었습니다. 오른쪽 위 프로필을 확인하세요.')
        : action==='login'&&state!=='connected'
        ? `Chrome에서 ${label} 창을 열었습니다. 창이 뒤에 있으면 Alt+Tab으로 찾으세요.`
        : `${label} · ${loginStates[state].label}`);
    }catch(error){
      setPlatformStatus('');
      setPlatformError(`${label} · ${error instanceof Error?error.message:String(error)}`);
    }finally{platformPollVersion.current++;setPlatformBusy('');}
  }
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
    <p className="muted">플랫폼 옆 <b>로그인 창 열기</b>를 누르면 Google Chrome이 열립니다.</p>
    {loginPlatforms.map(name=>{
      const label=name==='인스타'?'인스타그램':name;
      const state=name==='유튜브'?'external':platforms[name]||'signed_out';
      const {label:stateLabel,tone,detail}=loginStates[platformBusy===name?'checking':state];
      const loginLabel=state==='connected'?'연결 창 보기':'로그인 창 열기';
      return <section key={name} aria-label={`${label} 수집 연결`} className={'platform-setting'+(initialPlatform===name?' highlighted':'')}>
        <div className="compact-row wrap">
          <b>{label}</b><span className={`tag ${tone}`} aria-live="polite">{stateLabel}</span><div className="spacer"/>
          <button className={`btn sm ${state==='connected'?'':'primary'}`} disabled={!!platformBusy}
            aria-label={`${label} ${loginLabel}`} onClick={()=>void platformAction(name,label,'login')}>
            <span aria-hidden="true">↗</span> {loginLabel}</button>
          <button className="btn sm" disabled={!!platformBusy||state==='signed_out'} aria-label={`${label} 상태 확인`}
            onClick={()=>void platformAction(name,label,'check')}>{state==='external'?'프로필 확인 ↗':'상태 확인'}</button>
          {state!=='signed_out'&&state!=='external'&&<button className="btn xs ghost" disabled={!!platformBusy} aria-label={`${label} 로그아웃`}
            onClick={()=>void platformAction(name,label,'logout')}>로그아웃</button>}
        </div>
        <small className="muted">{detail}</small>
      </section>;
    })}
    {platformStatus&&<p role="status">{platformStatus}</p>}
    {platformError&&<p role="alert" className="seller-result bad">{platformError}</p>}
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
