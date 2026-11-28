import React,{useEffect,useRef,useState} from 'react';
import {readyVideoCount,type FamousProject} from './Famous';
import type {ProductionRecord} from './Production';
import {activeSearchStates,sourceStateLabel} from './features/board/collection';

type Job={id:string;kind:string;status:string;progress:number;created_at:string;updated_at:string};
type ActivityProject=FamousProject & {
  project_no:number;title:string;updated_at:string;production?:ProductionRecord;jobs:Job[];
};
type Entry={at:string;message:string;detail?:string;level?:'notice'|'error'};

const activeJobs=['running','queued'];
const attentionStates=['login','restricted'];
const failedSearch=['network','login_timeout','closed','failed','error','blocked','not_configured','interrupted'];
const methodLabels={api:'공식 API',public:'공개 페이지',browser:'전용 브라우저',manual:'수동 검색'};
const jobLabels:Record<string,string>={queued:'대기',running:'진행 중',done:'완료',failed:'실패',blocked:'제한됨',interrupted:'중단'};
const stages:Record<string,string>={
  selecting:'주제 후보 비교 중',collecting:'검색 및 원본 확보 중',sources:'원본 확인 필요',
  analyzing:'하이라이트·순위 편집 중',preparing:'편집 준비 중',error:'편집 실패',cancelled:'제작 취소',
};
const clock=new Intl.DateTimeFormat('ko-KR',{hour:'2-digit',minute:'2-digit',second:'2-digit',hourCycle:'h23'});
const platformName=(name:string)=>name==='인스타'?'인스타그램':name;
const jobName=(kind:string)=>kind==='render.final'?'MP4 합성':kind.includes('download')?'원본 다운로드':'소재 확인';

function describe(project:ActivityProject){
  const {production,board,jobs,render}=project;
  const work=jobs.filter(job=>!job.kind.startsWith('collect.search:'));
  const renderJob=work.find(job=>job.id===production?.jobId)||work.find(job=>job.kind==='render.final');
  const active=work.find(job=>activeJobs.includes(job.status));
  const sources=board?.sources||[];
  const finished=sources.filter(source=>!activeSearchStates.includes(source.state)).length;
  const searching=finished<sources.length;
  const ready=Math.min(4,readyVideoCount(project.items.filter(item=>!production?.themeRejected?.includes(item.id)&&!production?.clipRejected?.includes(item.id))));
  const isFamous=production?.mode==='famous';
  const title=isFamous?'바이럴 쇼츠 자동생성':production?'쇼츠 자동 제작':board?'플랫폼 검색':'영상 작업';
  let percent=sources.length?Math.round(100*finished/sources.length):0;
  let status=searching?`플랫폼 검색 ${finished}/${sources.length}`:'검색 처리 완료';
  const renderPercent=Math.min(100,Math.round(100*(renderJob?.progress||0)));
  if(production){
    percent=production.activityPercent??(production.state==='render'?80:15);
    status=stages[production.state]||'편집 준비 중';
    if(production.state==='sources'){
      percent=20+ready*5;
      status=ready<4?`편집용 원본 ${ready}/4개 · 추가 파일 필요`:'편집용 원본 준비';
    }
  }
  if(active){
    status=jobName(active.kind)+' '+jobLabels[active.status];
    if(active.kind==='render.final'){
      percent=production?Math.min(99,80+Math.round(renderPercent/5)):renderPercent;
      if(active.progress>=.25&&active.progress<.96)status+=` · 인코딩 ${Math.round((active.progress-.25)/.69*100)}%`;
      if(active.progress>=.96)status='MP4 파일 확인 중';
    }else if(!production){percent=Math.round(100*active.progress);}
  }else if(renderJob&&['failed','interrupted'].includes(renderJob.status)){
    status='MP4 합성 '+jobLabels[renderJob.status];
    percent=production?80:0;
  }else if(render){
    status='MP4 준비 완료';
    percent=100;
  }else if(!board&&!production&&work.length){
    status=jobName(work[0].kind)+' '+(jobLabels[work[0].status]||work[0].status);
    percent=Math.round(100*work[0].progress);
  }
  if(production?.schedule?.state==='uploading')status='YouTube 영상 업로드 중';
  if(production?.schedule?.state==='scheduled')status='YouTube 예약 접수 완료';
  if(production?.schedule?.state==='check')status='YouTube Studio 확인 필요';
  if(production?.schedule?.state==='failed')status='YouTube 업로드 실패';
  if(searching&&production)status+=` · 플랫폼 검색 ${finished}/${sources.length}`;

  const entries:Entry[]=[...(production?.activity||[])];
  if(board){
    for(const source of sources){
      const name=platformName(source.platform);
      entries.push({at:board.created_at,message:`${name} 검색어 · ${source.query}`,detail:methodLabels[source.mode]});
      const events=source.activity||[{at:board.updated_at,state:source.state,count:source.count,detail:source.error}];
      for(const event of events){
        const label=sourceStateLabel[event.state]||event.state;
        const count=event.state==='ok'? ` · 후보 ${event.count??0}개 저장` : '';
        const observed=event.observed!=null?` · 화면에서 ${event.observed}개 발견`:'';
        const level=failedSearch.includes(event.state)?'error':attentionStates.includes(event.state)?'notice':undefined;
        entries.push({at:event.at,message:`${name} · ${label}${observed}${count}`,detail:event.detail||undefined,level});
      }
    }
  }
  for(const job of work){
    if(job.id!==production?.jobId||!production.activity?.length)entries.push({at:job.created_at,message:jobName(job.kind)+' 요청'});
    if(!activeJobs.includes(job.status))entries.push({at:job.updated_at,message:jobName(job.kind)+' '+(jobLabels[job.status]||job.status),level:job.status==='done'?undefined:'error'});
  }
  if(!entries.length&&production)entries.push({at:project.updated_at,message:production.message||status});
  entries.sort((a,b)=>a.at.localeCompare(b.at));
  const recentActivity=entries.at(-1)?.at||project.updated_at;
  const awaiting=sources.filter(source=>attentionStates.includes(source.state)).map(source=>platformName(source.platform));
  return {id:project.id,projectNo:project.project_no,projectTitle:project.title,title,status,percent,entries:entries.slice(-100),
    live:searching||!!active||['preparing','selecting','collecting','analyzing'].includes(production?.state||'')||production?.schedule?.state==='uploading',
    newest:active?.updated_at&&active.updated_at>recentActivity?active.updated_at:recentActivity,awaiting,
    task:production?project.id:`${project.id}|${board?.id||''}|${work[0]?.id||''}`};
}

export function ActivityPanel({projects,openSettings}:{projects:ActivityProject[];openSettings?:(platform:string)=>void}){
  const [showLog,setShowLog]=useState(true);
  const [selectedId,setSelectedId]=useState('');
  const [now,setNow]=useState(Date.now);
  const [copyStatus,setCopyStatus]=useState('');
  const seen=useRef<Set<string>|null>(null);
  const log=useRef<HTMLOListElement>(null);
  const follow=useRef(true);
  const tasks=projects.filter(project=>project.production||project.board||project.jobs.length)
    .map(describe).sort((a,b)=>Number(b.live)-Number(a.live)||b.newest.localeCompare(a.newest));
  const task=tasks.find(task=>task.id===selectedId)||tasks[0];
  useEffect(()=>{
    if(!tasks.length)return;
    const latest=tasks.find(task=>seen.current?!seen.current.has(task.task):task.live);
    seen.current=new Set(tasks.map(task=>task.task));
    if(latest){
      setSelectedId(latest.id);
      follow.current=true;
    }
  },[projects]);
  const latestEntry=task?.entries.at(-1);
  useEffect(()=>{
    if(!task?.live)return;
    setNow(Date.now());
    const timer=window.setInterval(()=>setNow(Date.now()),1000);
    return ()=>window.clearInterval(timer);
  },[task?.id,task?.live]);
  useEffect(()=>{
    if(log.current&&follow.current)log.current.scrollTop=log.current.scrollHeight;
  },[showLog,task?.id,latestEntry?.at,latestEntry?.message]);
  if(!task)return <section className="activity-panel" aria-label="작업 진행 상태"><b>작업 로그</b><small className="muted">대기 중</small></section>;
  const elapsed=Math.floor(Math.max(0,now-Date.parse(task.newest))/1000);
  const record=projects.find(project=>project.id===task.id)?.production;
  const batch=record?.batchId?projects.filter(project=>project.production?.batchId===record.batchId):[];

  return <section className="activity-panel" aria-label="작업 진행 상태">
    <header>
      <span aria-hidden="true" className={'activity-dot '+(task.live?'active':'')}/>
      <b>{task.title}</b>
      <span className="activity-percent" title="전체 제작 단계 진행률">{task.percent}%</span>
      <button className="btn xs ghost" aria-label={showLog?'진행 기록 숨기기':'진행 기록 보기'} aria-expanded={showLog}
        onClick={()=>setShowLog(value=>!value)}>≡</button>
    </header>
    <select className="activity-project" aria-label="진행 상태를 확인할 작업" value={task.id}
      onChange={event=>{follow.current=true;setSelectedId(event.target.value)}}>
      {tasks.map(entry=><option key={entry.id} value={entry.id}>편 {entry.projectNo} · {entry.projectTitle}</option>)}
    </select>
    <div className="activity-status" aria-live="polite">{task.status}</div>
    {batch.length>1&&<small>{record?.batchIndex}/{record?.batchCount}편 · {batch.filter(p=>p.production?.state==='queued').length}편 대기</small>}
    {showLog&&<button type="button" className="btn xs ghost" onClick={async()=>{
      try {
        await navigator.clipboard.writeText(task.entries.map(entry=>`[${clock.format(new Date(entry.at))}] ${entry.message}${entry.detail?' · '+entry.detail:''}`).join('\n'));
        setCopyStatus('진행 기록을 복사했습니다');
      } catch {
        setCopyStatus('복사할 수 없습니다. 기록을 선택해서 복사하세요');
      }
    }}>진행 기록 복사</button>}
    {copyStatus&&<small role="status">{copyStatus}</small>}
    {task.live&&elapsed>=5&&<small className="activity-wait">최근 갱신 {elapsed}초 전</small>}
    {!!task.awaiting.length&&<div className="activity-attention">{task.awaiting.map(name=><button key={name}
      className="btn xs ghost" onClick={()=>openSettings?.(name==='인스타그램'?'인스타':name)}>{name} 로그인 확인 →</button>)}</div>}
    <progress max={100} value={task.percent} aria-label="전체 진행률"/>
    {showLog&&<ol ref={log} className="activity-log" aria-label="시간별 진행 기록" tabIndex={0}
      onScroll={event=>{const list=event.currentTarget;follow.current=list.scrollHeight-list.clientHeight-list.scrollTop<12}}>
      {task.entries.map((entry,index)=><li key={entry.at+'-'+index} className={entry.level||undefined}>
        <time dateTime={entry.at}>{clock.format(new Date(entry.at))}</time>
        <div><span>{entry.message}</span>{entry.detail&&<small>{entry.detail}</small>}</div>
      </li>)}
    </ol>}
  </section>;
}
