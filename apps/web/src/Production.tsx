import React, {useEffect,useRef,useState} from 'react';
import {PublicationEditor,scheduleLabel,type SEO} from './Publication';
import {FamousStart,FamousProgress,type FamousRecord,type FamousProject} from './Famous';
import {FamousSourcePicker} from './FamousSourcePicker';

export type ProductionRecord={
  sourceProjectId?:string; mode:'ai'|'local'|'famous'; state:string; jobId?:string; theme?:FamousRecord['theme'];
  category?:FamousRecord["category"];autoContinue?:boolean;chooseSources?:boolean;message?:string;searchMessage?:string;rankMessage?:string;voiceMessage?:string;ranked?:FamousRecord['ranked'];
  clearCaptionsOnly?:boolean;captionChecks?:FamousRecord['captionChecks'];
  ttsProvider?:'none'|'local'|'typecast';
  topicSelection?:FamousRecord['topicSelection'];
  batchId?:string;batchIndex?:number;batchCount?:number;topic?:string;
  downloads?:FamousRecord['downloads'];
  themeRejected?:FamousRecord['themeRejected'];
  clipRejected?:FamousRecord['clipRejected'];
  activity?:{at:string;message:string}[];
  activityPercent?:number;
  schedule?:{state:string;publishAt:string;error?:string;videoId?:string;channel?:{id:string;title:string}};
};
type ProjectEntry=FamousProject & {project_no:number;title:string;sample:number;product_url:string;production?:ProductionRecord;
  basket?:string[];seo?:SEO;
  jobs:{id:string;status:string;error?:string}[]};
type Account={id:string;title:string};
type Props={projects:ProjectEntry[];request:<T>(path:string,body?:unknown)=>Promise<T>;
  famous?:boolean; openSources?:(id:string)=>void; openRank?:(id:string)=>void; refresh:()=>Promise<unknown>;open:(id:string)=>void;play:(id:string)=>Promise<void>;cover:(id:string)=>Promise<Blob>;select:(id:string,schedule?:boolean)=>void;selectedId?:string;
  previewSource:(projectId:string,sourceId:string)=>Promise<string>;
  readTrack:(id:string)=>Promise<Blob>;
  readTtsPreview:(id:string)=>Promise<Blob>;
  initialTopic?:string;
  aiAvailable:boolean; provider:string;slot:number};
export function Production({projects,request,refresh,open,play,cover,select,selectedId,aiAvailable,provider,slot,famous=false,openSources,openRank,previewSource,readTrack,readTtsPreview,initialTopic}:Props){
  const [source,setSource]=useState(''),[ai,setAI]=useState(false);
  const [busy,setBusy]=useState(''),[error,setError]=useState('');
  const running=useRef(false);
  const [tools,setTools]=useState<{downloader:boolean;javascript:boolean}|null>(null);
  const [pickerId,setPickerId]=useState('');
  useEffect(()=>{
    if(!famous)return;
    let active=true;
    void request<{downloader:boolean;javascript:boolean}>('/api/collect/video/status').then(result=>{
      if(active)setTools(result);
    }).catch(()=>{});
    return ()=>{active=false;};
  },[famous,request]);
  const candidates=projects.filter(p=>!p.production&&p.items.some(i=>i.local_path&&(!p.basket?.length||p.basket.includes(i.id))));
  const chosen=candidates.find(p=>p.id===source)??candidates.find(p=>!p.sample)??candidates[0];
  const library=projects.filter(p=>p.production&&(p.production.mode==='famous')===famous);
  const pickerProject=library.find(p=>p.id===pickerId);
  async function run(label:string,execute:()=>Promise<unknown>){
    if(running.current)return;
    running.current=true;
    setBusy(label);setError('');
    try{await execute();await refresh();}catch(e){setError(e instanceof Error?e.message:String(e));}
    finally{running.current=false;setBusy('');}
  }
  return <div className="screen on production-screen">
    <div className="work-head"><div><div className="t">{famous?'바이럴 쇼츠 자동생성':'쇼츠 자동 제작'}</div><div className="s">{famous?'주제 선정부터 원본 찾기와 순위 편집까지 진행합니다.':'편집 가능한 소재로 쇼츠를 만듭니다.'}</div></div></div>
    <div className="body-pad stack">
      {famous?<FamousStart tools={tools} request={request} readTrack={readTrack} readTtsPreview={readTtsPreview} initialTopic={initialTopic} aiAvailable={aiAvailable} busy={!!busy}
        start={options=>{const requestId=crypto.randomUUID();
          void run('바이럴 쇼츠 시작 중',()=>request('/api/production/famous/start',{...options,provider,slot,requestId}));}}/>:
      <section className="panel"><div className="panel-h"><span className="h">지금 만들기</span></div>
        <div className="panel-b stack">
          <label className="field"><span className="fl">소재를 가져올 편</span><select className="in" value={chosen?.id||''} onChange={e=>setSource(e.target.value)}>
            {!chosen&&<option value="">편집 가능한 소재가 있는 편이 없습니다</option>}
            {candidates.map(p=><option key={p.id} value={p.id}>편 {p.project_no} · {p.title}</option>)}
          </select></label>
          <label className="compact-row"><input type="checkbox" disabled={!aiAvailable} checked={ai&&aiAvailable} onChange={e=>setAI(e.target.checked)}/>대표 장면을 AI에 보내 주제·순서·자막 정하기</label>
          <button className="btn primary" disabled={!chosen||!!busy} onClick={()=>void run('쇼츠 만드는 중',()=>request('/api/production/create',{projectId:chosen.id,useAI:ai&&aiAvailable,provider,slot}))}>지금 1편 만들기</button>
        </div>
      </section>}
      {busy&&<p role="status">{busy}</p>}{error&&<p className="seller-result bad" role="alert">{error}</p>}
      <section className="panel"><div className="panel-h"><span className="h">제작물 보관함</span></div>
        <div className="panel-b stack">{!library.length&&<p className="muted">제작하면 이곳에 쇼츠가 표시됩니다.</p>}
          {library.map(p=>{
            const record=p.production!,schedule=record.schedule;
            const job=p.jobs.find(j=>j.id===record.jobId);
            return <article key={p.id} className={"production-row stack"+(selectedId===p.id?" selected-result":"")}>
              <div className="compact-row wrap"><strong>{record.state==='selecting'?'주제 선정 중':p.seo?.title||p.title}</strong>{!famous&&<span className="tag n">{p.render?'MP4 준비':job?.status==='failed'||record.state==='error'?'제작 실패':'제작 중'}</span>}
                {(!famous||p.render)&&<button className="btn xs" onClick={()=>open(p.id)}>편 열기</button>}
                {famous&&record.ranked?.length===4&&<button className="btn xs" onClick={()=>openRank?.(p.id)}>자막·블러 수정</button>}
                {famous&&(['queued','selecting','collecting','analyzing'].includes(record.state)||['queued','running'].includes(job?.status||''))&&
                  <button className="btn xs" disabled={!!busy} onClick={()=>void run('취소 요청',()=>request('/api/production/famous/cancel',{projectId:p.id}))}>제작 취소</button>}
                {p.render&&<><button className="btn xs" onClick={()=>select(p.id)}>영상 미리보기</button>
                  <button className="btn xs" onClick={()=>select(p.id,true)}>게시 예약</button>
                  <button className="btn xs" disabled={!!busy} onClick={()=>void run('MP4 여는 중',()=>play(p.id))}>MP4 받기</button></>}</div>
              {p.render&&<PublicationEditor project={p} request={request} cover={()=>cover(p.id)} refresh={refresh} provider={provider} slot={slot}/>}
              {famous&&record.theme&&<FamousProgress project={p} record={{...record,theme:record.theme}}
                state={record.state} failed={['failed','interrupted'].includes(job?.status||'')} busy={!!busy} openSources={()=>openSources?.(p.id)}
                chooseSources={()=>setPickerId(p.id)}
                render={()=>void run('TOP 4 편집 시작',()=>request('/api/production/famous/render',{projectId:p.id}))}
                retrySources={()=>void run('추가 원본 찾기',()=>request('/api/production/famous/retry-sources',{projectId:p.id}))}
                retry={platform=>void run('사이트 다시 검색',()=>{
                  const sessionId=p.board?.id;
                  return request('/api/collect/browser/retry',{projectId:p.id,sessionId,platform});
                })}/>}
              {job?.status==='failed'&&<small>{job.error}</small>}
              {schedule&&<small>{scheduleLabel[schedule.state]} · {new Date(schedule.publishAt).toLocaleString('ko-KR')}</small>}
            </article>;
          })}
        </div>
      </section>
    </div>
    {pickerProject&&<FamousSourcePicker key={pickerProject.id} projectId={pickerProject.id} request={request}
      previewSource={previewSource} close={()=>setPickerId('')} submit={async sourceIds=>{
        await request('/api/production/famous/render',{projectId:pickerProject.id,sourceIds});
        void refresh().catch(()=>{});
      }}/>}
  </div>;
}
