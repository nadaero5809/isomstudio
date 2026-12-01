import React,{useEffect,useState} from 'react';
import {sourceStateLabel,type BoardSession} from './features/board/collection';
import {loadRankOptions,RankOptionsFields,type RankOptions} from './RankEditor';
import {AudioPreview,MusicFields,useMusicLibrary,type Api,type MusicOptions} from './StudioSettings';
import {languageLabels} from './Publication';
import type {TypecastVoice} from './TtsSettings';

const categories={food:'음식·먹거리 랭킹',kpop:'K-팝·아이돌·음악 랭킹',shopping:'쇼핑·꿀템 랭킹',
  gaming:'게임·애니·캐릭터 티어리스트',sports:'스포츠 랭킹',animal:'동물·귀여움 랭킹',
  travel:'여행·장소 랭킹',facts:'지식·충격 사실 랭킹',lifestyle:'뷰티·패션·라이프스타일 랭킹',
  funny:'밈·웃음·만족 영상 랭킹',viral:'바이럴 스타일'} as const;
export type FamousCategory=keyof typeof categories;
type TtsProvider='none'|'local'|'typecast';
const searchLanguageLabels={ko:'한국어',en:'영어',zh:'중국어'} as const;
type SearchLanguage=keyof typeof searchLanguageLabels;
const allSearchLanguages=Object.keys(searchLanguageLabels) as SearchLanguage[];
export type FamousRecord={
  downloads?:Record<string,{state:string;reason?:string;orientation?:string}>;
  themeRejected?:string[];
  clipRejected?:string[];
  category?:FamousCategory;autoContinue?:boolean;chooseSources?:boolean;
  clearCaptionsOnly?:boolean;
  captionChecks?:Record<string,'clear'|'detected'|'unavailable'|'failed'>;
  topic?:string;batchId?:string;batchIndex?:number;batchCount?:number;
  topicSelection?:{method:string;windowDays?:number;compared?:number;samples?:number};
  theme:{title:string}; message?:string; searchMessage?:string; rankMessage?:string; voiceMessage?:string;
  ranked?:{sourceId:string;rank:number;caption:string;in:number;duration:number;timelineAt?:number;evidence?:string}[];
};
export type FamousProject={
  id:string;board?:BoardSession|null;
  items:{id:string;title?:string;kind?:string;local_path:string|null;metadata?:{orientation?:string};sha256?:string}[];
  render?:{path:string};
};
export function readyVideos(items:FamousProject["items"]){
  const unique=new Map<string,FamousProject["items"][number]>();
  for(const item of items){
    if(!item.local_path||item.kind!=='video')continue;
    const key=item.sha256||item.local_path;
    if(!unique.has(key)||item.metadata?.orientation)unique.set(key,item);
  }
  return [...unique.values()];
}
type SourceEligibility=Pick<FamousRecord,'themeRejected'|'clipRejected'|'clearCaptionsOnly'|'captionChecks'>;
export function eligibleVideos(project:FamousProject,record?:SourceEligibility){
  return readyVideos(project.items.filter(item=>!record?.themeRejected?.includes(item.id)&&!record?.clipRejected?.includes(item.id)
    &&(!record?.clearCaptionsOnly||record.captionChecks?.[item.sha256||item.local_path||'']==='clear')));
}
type Props={
  aiAvailable:boolean;busy:boolean;
  tools:{downloader:boolean;javascript:boolean}|null;
  request:Api;
  readTrack:(id:string)=>Promise<Blob>;
  readTtsPreview:(id:string)=>Promise<Blob>;
  initialTopic?:string;
  start:(options:{sites:string[];searchLanguages:SearchLanguage[];useAI:boolean;ttsProvider:TtsProvider;typecastVoiceId:string;category:FamousCategory;rankOptions:RankOptions;topic:string;count:number;music?:MusicOptions;language:string;chooseSources:boolean;clearCaptionsOnly:boolean})=>void;
};
const platforms=['유튜브','틱톡','샤오홍슈','인스타'];
const label=(site:string)=>site==='인스타'?'인스타그램':site;
const statusNames:Record<string,string>={queued:'제작 대기',selecting:'유튜브 최근 영상 비교 중',collecting:'사용 가능한 원본 찾는 중',sources:'소재 확인',analyzing:'하이라이트 분석 중',render:'영상 합성 중',error:'제작 실패',cancelled:'제작 취소'};
const directions:Record<string,string>={portrait:'세로',landscape:'가로',square:'정사각형'};
const topicLabels:Record<string,string>={
  local:'내장 주제 목록에서 선정했습니다.',
  insufficient:'유튜브 비교 표본이 부족해 내장 주제 목록에서 선정했습니다.',
  youtube_error:'유튜브 조회에 실패해 내장 주제 목록에서 선정했습니다. 검색 키, API 할당량, 네트워크를 확인하세요.',
  interrupted:'유튜브 비교 도중 앱이 종료되어 내장 주제를 사용합니다.',
  direct:'직접 입력한 주제를 사용합니다.',
};

export function FamousStart({aiAvailable,busy,tools,start,request,readTrack,readTtsPreview,initialTopic=''}:Props){
  const [sites,setSites]=useState(['유튜브','틱톡','샤오홍슈']),[useAI,setUseAI]=useState(true);
  const [searchLanguages,setSearchLanguages]=useState(allSearchLanguages);
  const [category,setCategory]=useState<FamousCategory>("animal");
  const [ttsProvider,setTtsProvider]=useState<TtsProvider>('none');
  const [voices,setVoices]=useState<TypecastVoice[]>([]);
  const [voiceId,setVoiceId]=useState('');
  const [voiceError,setVoiceError]=useState('');
  const [sourceMode,setSourceMode]=useState<'auto'|'manual'|'clearCaptions'>('clearCaptions');
  const chooseSources=sourceMode==='manual';
  const clearCaptionsOnly=sourceMode==='clearCaptions';
  const [rankOptions,setRankOptions]=useState(loadRankOptions);
  const [direct,setDirect]=useState(!!initialTopic),[topic,setTopic]=useState(initialTopic),[count,setCount]=useState(1),[language,setLanguage]=useState('ko');
  const [music,setMusic]=useState<MusicOptions>();
  const library=useMusicLibrary(request);
  const selectedVoice=voices.find(voice=>voice.id===voiceId)??voices[0];
  const ttsPreviewId=ttsProvider==='local'?'local':selectedVoice?.id;
  useEffect(()=>{
    if(ttsProvider!=='typecast')return;
    let active=true;
    void request<TypecastVoice[]>('/api/settings/tts/voices').then(items=>{
      if(active)setVoices(items);
    }).catch(reason=>{if(active)setVoiceError(String(reason instanceof Error?reason.message:reason));});
    return ()=>{active=false;};
  },[ttsProvider,request]);
  return <section className="panel">
    <div className="panel-h"><span className="h">TOP 4 만들기</span></div>
    <div className="panel-b stack">
      <p>유튜브를 선택하고 검색 키를 연결하면 최근 영상의 조회수를 비교해 주제를 고릅니다.</p>
      <div className="compact-row wrap"><button className={'btn xs '+(!direct?'primary':'')} aria-pressed={!direct} onClick={()=>setDirect(false)}>주제 유형</button>
        <button className={'btn xs '+(direct?'primary':'')} aria-pressed={direct} onClick={()=>setDirect(true)}>직접 입력</button></div>
      {direct?<label className="field">직접 입력 주제<input className="in" maxLength={120} value={topic} onChange={e=>setTopic(e.target.value)}
        placeholder="예: 고양이가 점프하다 착지에 실패한 순간"/></label>:<label className="field"><span className="fl">주제 유형</span><select className="in" disabled={busy} value={category}
        onChange={e=>setCategory(e.target.value as FamousCategory)}>
        {Object.entries(categories).map(([value,name])=><option key={value} value={value}>{name}</option>)}
      </select></label>}
      <div className="compact-row wrap">{platforms.map(site=><label className="compact-row" key={site}>
        <input type="checkbox" checked={sites.includes(site)} disabled={busy}
          onChange={e=>setSites(old=>e.target.checked?[...old,site]:old.filter(x=>x!==site))}/>{label(site)}
      </label>)}</div>
      <small>선택한 플랫폼의 후보에서 원본을 받고 실제 세로 영상을 우선합니다. 원본이 부족하면 Commons에서도 찾습니다.</small>
      {tools&&(!tools.downloader||!tools.javascript)&&<small role="status">
        자동 원본 받기 준비 필요 · {!tools.downloader?'yt-dlp 실행 파일 없음':'YouTube용 Node 실행 파일 없음'}
      </small>}
      <div className="compact-row wrap">
        <label className="compact-row"><input type="checkbox" checked={chooseSources} disabled={busy}
          onChange={e=>setSourceMode(e.target.checked?'manual':'auto')}/>원본 영상 직접 선택</label>
        <label className="compact-row"><input type="checkbox" checked={clearCaptionsOnly} disabled={busy}
          onChange={e=>setSourceMode(e.target.checked?'clearCaptions':'auto')}/>무자막영상</label>
      </div>
      <small>{chooseSources?'원본을 모은 뒤 제작물 보관함에서 자막을 확인하고 영상 4개를 선택하세요.':
        clearCaptionsOnly?'원본 전체에서 화면에 박힌 자막을 확인합니다. 미감지 영상 4개가 모이면 자동 블러 없이 제작합니다.':
        '편집 가능한 영상 4개가 모이면 자동으로 편집을 시작합니다.'}</small>
      <div className="compact-row wrap" role="group" aria-label="영상 검색 언어">
        <span>영상 검색 언어</span>
        {allSearchLanguages.map(lang=><label className="compact-row" key={lang}>
          <input type="checkbox" checked={searchLanguages.includes(lang)} disabled={busy}
            onChange={event=>setSearchLanguages(old=>event.target.checked?[...old,lang]:old.filter(value=>value!==lang))}/>{searchLanguageLabels[lang]}
        </label>)}
      </div>
      {!searchLanguages.length&&<small role="status">영상 검색 언어를 한 개 이상 선택하세요.</small>}
      {direct&&<small>직접 입력한 주제를 다른 언어로 검색하려면 설정에서 AI를 연결하세요.</small>}
      <label className="compact-row"><input type="checkbox" disabled={!aiAvailable||busy} checked={useAI&&aiAvailable}
        onChange={e=>setUseAI(e.target.checked)}/>AI에 하이라이트 장면을 보내 1위와 이름표 고르기</label>
      <RankOptionsFields value={rankOptions} change={setRankOptions} disabled={busy} blurLocked={clearCaptionsOnly}/>
      {library&&<MusicFields options={music||library.options} tracks={library.tracks} change={setMusic} preview={{readTrack,category}}/>}
      <div className="compact-row wrap tts-controls">
        <label>TTS <select className="in" aria-label="TTS 방식" value={ttsProvider} disabled={busy} onChange={event=>{
          setVoices([]);setVoiceError('');setTtsProvider(event.target.value as TtsProvider);
        }}>
          <option value="none">사용 안 함</option><option value="local">로컬</option><option value="typecast">타입캐스트</option>
        </select></label>
        {ttsProvider==='local'&&<small className="muted">Windows 한국어 음성</small>}
        {ttsProvider==='typecast'&&selectedVoice&&<label>목소리 <select className="in" aria-label="타입캐스트 목소리"
          value={selectedVoice.id} disabled={busy} onChange={event=>setVoiceId(event.target.value)}>
          {voices.map(voice=><option key={voice.id} value={voice.id}>{voice.name}</option>)}
        </select></label>}
        {ttsProvider==='typecast'&&!selectedVoice&&<small role={voiceError?'alert':'status'}>{voiceError||'타입캐스트 음성을 불러오는 중입니다.'}</small>}
        {ttsProvider!=='none'&&ttsPreviewId&&<AudioPreview key={ttsPreviewId} ids={[ttsPreviewId]} readTrack={readTtsPreview} label="TTS" disabled={busy}/>}
      </div>
      {ttsProvider==='typecast'&&selectedVoice&&<small className="muted">미리 듣기를 누르면 예시 문장을 합성하며 타입캐스트 크레딧을 사용합니다.</small>}
      <label>게시 문구 언어 <select className="in" value={language} onChange={e=>setLanguage(e.target.value)}>
        {Object.entries(languageLabels).map(([id,label])=><option value={id} key={id}>{label}</option>)}</select></label>
      <div className="compact-row"><button className="btn primary" disabled={busy||!searchLanguages.length||direct&&!topic.trim()||ttsProvider==='typecast'&&!selectedVoice}
        onClick={()=>start({sites:platforms.filter(site=>sites.includes(site)),searchLanguages:allSearchLanguages.filter(lang=>searchLanguages.includes(lang)),useAI:useAI&&aiAvailable,ttsProvider,typecastVoiceId:selectedVoice?.id||'',category,rankOptions,topic:direct?topic.trim():'',count,music,language,chooseSources,clearCaptionsOnly})}>{chooseSources?'원본 찾기 시작':'자동생성 시작'}</button>
        <select className="in" aria-label="제작 편수" value={count} onChange={e=>setCount(+e.target.value)}>
          {[1,2,3].map(number=><option key={number} value={number}>{number}편</option>)}</select></div>
    </div>
  </section>;
}

export function FamousProgress({project,record,state,failed,busy,render,openSources,chooseSources,retry,retrySources}:{project:FamousProject;record:FamousRecord;
  state:string;failed:boolean;busy:boolean;render:()=>void;openSources:()=>void;chooseSources:()=>void;retry:(site:string)=>void;retrySources:()=>void}){
  const eligible=eligibleVideos(project,record);
  const ready=eligible.length;
  const readyLabel=record.clearCaptionsOnly?'자막 미감지':'편집 가능';
  const selectingSources=record.chooseSources&&['sources','error','cancelled'].includes(state);
  const downloads=Object.entries(record.downloads||{});
  const topic=record.topicSelection;
  const topicMessage=topic?.method==='youtube'
    ? `최근 ${topic.windowDays}일 유튜브 검색 표본 · 주제 ${topic.compared}개 비교 · 선정 주제 영상 ${topic.samples}개의 일평균 조회수 중앙값 사용`
    : topic&&topicLabels[topic.method];
  return <>
    <div className="compact-row wrap"><span className="tag n">{project.render?'MP4 준비':failed?'합성 실패':statusNames[state]||state}</span>
      <span>{record.batchCount&&record.batchCount>1?record.batchIndex+'/'+record.batchCount+' · ':''}{record.topic?'직접 입력':categories[record.category||"animal"]} · 검색 후보 {project.items.filter(i=>!i.local_path).length}개 · {readyLabel} {record.chooseSources?ready:Math.min(ready,4)+'/4'}개 · 세로 {eligible.filter(i=>i.metadata?.orientation==='portrait').length}개</span></div>
    <div className="compact-row wrap">{project.board?.sources.map(site=>{
      const canRetry=site.mode==='browser'&&['network','failed','closed','empty','login_timeout','interrupted'].includes(site.state);
      return <span title={site.error||site.query} key={site.platform} className="compact-row">
        {label(site.platform)} {site.state==='ok'?site.count+'개':sourceStateLabel[site.state]||site.state}
        {canRetry&&<button className="btn xs" disabled={busy} onClick={()=>retry(site.platform)}>다시 검색</button>}
      </span>;
    })}</div>
    {!project.render&&state!=='selecting'&&<div className="compact-row wrap">
      <button className="btn sm" onClick={openSources}>후보·원본 파일 연결</button>
      {['sources','cancelled'].includes(state)&&<button className="btn sm" disabled={busy} onClick={retrySources}>추가 원본 찾기</button>}
      {selectingSources&&<button className="btn sm primary" disabled={busy||!ready} onClick={chooseSources}>원본 영상 선택</button>}
      {!record.chooseSources&&state==='sources'&&ready<4&&record.autoContinue&&<small>{record.clearCaptionsOnly?'자막 미감지 ':''}영상 {4-ready}개가 더 필요합니다. 채워지면 편집을 시작합니다.</small>}
      {((!record.chooseSources&&((state==='sources'&&(!record.autoContinue||ready>=4))||['error','cancelled'].includes(state)))||(state==='render'&&failed))&&
        <button className="btn sm primary" disabled={busy||ready<4} onClick={render}>TOP 4 영상 만들기</button>}
    </div>}
    {[topicMessage,record.searchMessage,record.message,record.rankMessage,record.voiceMessage].filter(Boolean).map(message=><small key={message}>{message}</small>)}
    {downloads.length>0&&<details>
      <summary>원본 받기 {downloads.length}건 · {downloads.filter(([,result])=>result.state==='done').length}개 확보</summary>
      <ul>{downloads.map(([sourceId,result])=>{
        const source=project.items.find(item=>item.id===sourceId);
        const status=result.state==='done'?`파일 확보${result.orientation?' · '+directions[result.orientation]:''}`:result.reason||'받는 중';
        return <li key={sourceId}>{source?.title||'원본 영상'} · {status}</li>;
      })}</ul>
    </details>}
    {record.ranked&&<details><summary>사용한 장면과 순서</summary><ol>
      {record.ranked.map(clip=><li key={clip.sourceId}>{clip.caption} · 원본 {clip.in.toFixed(1)}~{(clip.in+clip.duration).toFixed(1)}초
        {clip.timelineAt!=null&&<> · 완성본 {clip.timelineAt.toFixed(1)}초</>}{clip.evidence&&<> · {clip.evidence}</>}</li>)}
    </ol></details>}
  </>;
}
