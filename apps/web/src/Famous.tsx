import React,{useState} from 'react';
import {sourceStateLabel,type BoardSession} from './features/board/collection';
import {loadRankOptions,RankOptionsFields,type RankOptions} from './RankEditor';
import {MusicFields,useMusicLibrary,type Api,type MusicOptions} from './StudioSettings';
import {languageLabels} from './Publication';

export type FamousCategory="animal"|"funny"|"viral";
export type FamousRecord={
  downloads?:Record<string,{state:string;reason?:string;orientation?:string}>;
  themeRejected?:string[];
  clipRejected?:string[];
  category?:FamousCategory;autoContinue?:boolean;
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
export function readyVideoCount(items:FamousProject["items"]){
  return new Set(items.filter(item=>item.local_path&&item.kind==='video')
    .map(item=>item.sha256||item.local_path)).size;
}
type Props={
  aiAvailable:boolean;busy:boolean;
  tools:{downloader:boolean;javascript:boolean}|null;
  request:Api;
  start:(options:{sites:string[];useAI:boolean;narrate:boolean;category:FamousCategory;rankOptions:RankOptions;topic:string;count:number;music?:MusicOptions;language:string})=>void;
};
const platforms=['유튜브','틱톡','인스타','샤오홍슈'];
export const categories:Record<FamousCategory,string>={animal:'동물',funny:'웃긴 순간',viral:'바이럴 스타일'};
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

export function FamousStart({aiAvailable,busy,tools,start,request}:Props){
  const [sites,setSites]=useState(platforms.slice(0,3)),[useAI,setUseAI]=useState(true);
  const [narrate,setNarrate]=useState(false),[category,setCategory]=useState<FamousCategory>("animal");
  const [rankOptions,setRankOptions]=useState(loadRankOptions);
  const [direct,setDirect]=useState(false),[topic,setTopic]=useState(''),[count,setCount]=useState(1),[language,setLanguage]=useState('ko');
  const [music,setMusic]=useState<MusicOptions>();
  const library=useMusicLibrary(request);
  return <section className="panel">
    <div className="panel-h"><span className="h">TOP 4 만들기</span></div>
    <div className="panel-b stack">
      <p>유튜브를 선택하고 검색 키를 연결하면 최근 영상의 조회수를 비교해 주제를 고릅니다. 편집할 수 있는 영상 4개가 모이면 TOP 4를 만듭니다.</p>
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
      <label className="compact-row"><input type="checkbox" disabled={!aiAvailable||busy} checked={useAI&&aiAvailable}
        onChange={e=>setUseAI(e.target.checked)}/>AI에 하이라이트 장면을 보내 1위와 이름표 고르기</label>
      <label className="compact-row"><input type="checkbox" checked={narrate} disabled={busy}
        onChange={e=>setNarrate(e.target.checked)}/>한국어 순위 내레이션 추가</label>
      <RankOptionsFields value={rankOptions} change={setRankOptions} disabled={busy}/>
      {library&&<MusicFields options={music||library.options} tracks={library.tracks} change={setMusic}/>}
      <label>게시 문구 언어 <select className="in" value={language} onChange={e=>setLanguage(e.target.value)}>
        {Object.entries(languageLabels).map(([id,label])=><option value={id} key={id}>{label}</option>)}</select></label>
      <div className="compact-row"><button className="btn primary" disabled={busy||direct&&!topic.trim()}
        onClick={()=>start({sites,useAI:useAI&&aiAvailable,narrate,category,rankOptions,topic:direct?topic.trim():'',count,music,language})}>자동생성 시작</button>
        <select className="in" aria-label="제작 편수" value={count} onChange={e=>setCount(+e.target.value)}>
          {[1,2,3].map(number=><option key={number} value={number}>{number}편</option>)}</select></div>
    </div>
  </section>;
}

export function FamousProgress({project,record,state,failed,busy,render,openSources,retry,retrySources}:{project:FamousProject;record:FamousRecord;
  state:string;failed:boolean;busy:boolean;render:()=>void;openSources:()=>void;retry:(site:string)=>void;retrySources:()=>void}){
  const eligible=project.items.filter(item=>!record.themeRejected?.includes(item.id)&&!record.clipRejected?.includes(item.id));
  const ready=readyVideoCount(eligible);
  const downloads=Object.entries(record.downloads||{});
  const topic=record.topicSelection;
  const topicMessage=topic?.method==='youtube'
    ? `최근 ${topic.windowDays}일 유튜브 검색 표본 · 주제 ${topic.compared}개 비교 · 선정 주제 영상 ${topic.samples}개의 일평균 조회수 중앙값 사용`
    : topic&&topicLabels[topic.method];
  return <>
    <div className="compact-row wrap"><span className="tag n">{project.render?'MP4 준비':failed?'합성 실패':statusNames[state]||state}</span>
      <span>{record.batchCount&&record.batchCount>1?record.batchIndex+'/'+record.batchCount+' · ':''}{record.topic?'직접 입력':categories[record.category||"animal"]} · 검색 후보 {project.items.filter(i=>!i.local_path).length}개 · 편집 가능 {Math.min(ready,4)}/4개 · 세로 {readyVideoCount(eligible.filter(i=>i.metadata?.orientation==='portrait'))}개</span></div>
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
      {state==='sources'&&ready<4&&record.autoContinue&&<small>영상 {4-ready}개가 더 필요합니다. 채워지면 편집을 시작합니다.</small>}
      {((state==='sources'&&(!record.autoContinue||ready>=4))||['error','cancelled'].includes(state)||failed)&&<button className="btn sm primary" disabled={busy||ready<4} onClick={render}>TOP 4 영상 만들기</button>}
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
