import React,{useEffect,useState} from 'react';

type Api=<T>(path:string,body?:unknown)=>Promise<T>;
export type PublicationValues={language:string;line1:string;line2:string;title:string;description:string};
export type SEO={title:string;description:string;disclosure:string;coverText?:string[];language?:string;updatedAt?:string;metadataSource?:string;manual?:boolean};
export type Schedule={state:string;publishAt:string;error?:string;videoId?:string;channel?:{id:string;title:string}};
export type PublicationProject={id:string;title:string;sample:number;product_url:string;seo?:SEO|null;
  production?:{schedule?:Schedule}|null;render?:{path:string}|null};
export const scheduleLabel:Record<string,string>={draft:'예약 초안',uploading:'업로드 중',scheduled:'YouTube 예약 접수',check:'YouTube Studio 확인 필요',failed:'업로드 실패'};
export const languageLabels:Record<string,string>={ko:'한국어',en:'English',ja:'日本語',zh:'简体中文'};
export const emptyPublication=(language:string):PublicationValues=>({language,line1:'',line2:'',title:'',description:''});
function initial(project:PublicationProject):PublicationValues{
  const seo=project.seo;
  return {language:seo?.language||'ko',line1:seo?.coverText?.[0]||'',line2:seo?.coverText?.[1]||'',title:seo?.title||project.title,description:seo?.description||''};
}

export function PublicationFields({value,change}:{value:PublicationValues;change:(value:PublicationValues)=>void}){
  return <div className="stack">
    <label>언어 <select className="in" value={value.language} onChange={e=>change({...value,language:e.target.value})}>
      {Object.entries(languageLabels).map(([id,label])=><option key={id} value={id}>{label}</option>)}</select></label>
    {([['line1','썸네일 첫째 줄',45],['line2','썸네일 둘째 줄 (강조)',45],['title','올릴 제목',120]] as const).map(([key,label,max])=>
      <label key={key}>{label}<input className="in" maxLength={max} value={value[key]} onChange={e=>change({...value,[key]:e.target.value})}/></label>)}
    <label>설명<textarea className="in" rows={4} maxLength={5000} value={value.description} onChange={e=>change({...value,description:e.target.value})}/></label>
  </div>;
}

export function PublicationEditor({project,request,refresh,provider,slot,cover}:{project:PublicationProject;request:Api;
  refresh:()=>Promise<unknown>;provider:string;slot:number;cover?:()=>Promise<Blob>}){
  const [value,setValue]=useState(()=>initial(project)),[dirty,setDirty]=useState(false),[message,setMessage]=useState(''),[busy,setBusy]=useState(false);
  const [art,setArt]=useState('');
  useEffect(()=>{if(!dirty)setValue(initial(project));},[project.seo?.updatedAt,project.id,dirty]);
  useEffect(()=>()=>{if(art)URL.revokeObjectURL(art)},[art]);
  useEffect(()=>setArt(''),[project.seo?.updatedAt,project.render?.path]);
  async function run(callback:()=>Promise<unknown>){
    setBusy(true);setMessage('');
    try{await callback()}catch(error){setMessage(error instanceof Error?error.message:String(error))}
    finally{setBusy(false)}
  }
  return <details className="publication-editor"><summary>썸네일 문구 · 올릴 제목 · 설명</summary>
    <PublicationFields value={value} change={data=>{setDirty(true);setValue(data)}}/>
    <div className="compact-row wrap">
      <button className="btn xs" disabled={busy||!value.title.trim()} onClick={()=>run(async()=>{
        await request('/api/projects/'+project.id+'/publication',value);await refresh();setDirty(false);setMessage('게시 문구를 저장했습니다.');
      })}>저장</button>
      <button className="btn xs" disabled={busy||dirty||!!project.seo?.manual} onClick={()=>run(async()=>{
        await request('/api/production/metadata',{projectId:project.id,provider,slot,language:value.language});await refresh();setMessage('게시 문구를 준비했습니다.');
      })}>문구 다시 생성</button>
      <button className="btn xs" disabled={busy} onClick={()=>run(async()=>{
        await navigator.clipboard.writeText([value.title,value.description,project.product_url&&project.seo?.disclosure,project.product_url].filter(Boolean).join('\n\n'));
        setMessage('게시 문구를 복사했습니다.');
      })}>문구 복사</button>
      {cover&&<button className="btn xs" disabled={busy} onClick={()=>run(async()=>setArt(URL.createObjectURL(await cover())))}>커버 확인</button>}
    </div>
    {art&&<><img className="publication-cover" alt="두 줄 게시용 썸네일" src={art}/><a className="btn xs" href={art} download={project.id+'-cover.jpg'}>커버 저장</a></>}
    {project.seo?.metadataSource==='basic'&&<small>기본 문구</small>}
    {message&&<small role="status">{message}</small>}
  </details>;
}

function localInput(hours:number){
  const date=new Date(Date.now()+hours*3600000);
  return new Date(date.getTime()-date.getTimezoneOffset()*60000).toISOString().slice(0,16);
}

export function PublicationSchedule({project,request,refresh}:{project:PublicationProject;request:Api;refresh:()=>Promise<unknown>}){
  const schedule=project.production?.schedule;
  const [start,setStart]=useState(()=>localInput(1)),[end,setEnd]=useState(()=>localInput(3));
  const [account,setAccount]=useState<{id:string;title:string}|null>(null);
  const [approved,setApproved]=useState(''),[kids,setKids]=useState('');
  const [busy,setBusy]=useState(false),[message,setMessage]=useState('');
  const editable=!schedule||['draft','failed'].includes(schedule.state);
  const signature=JSON.stringify([project.id,account?.id,schedule?.publishAt,project.render?.path,project.seo?.updatedAt]);
  async function run(callback:()=>Promise<unknown>){
    setBusy(true);setMessage('');
    try{await callback();await refresh()}catch(error){setMessage(error instanceof Error?error.message:String(error))}
    finally{setBusy(false)}
  }
  return <section className="publication-schedule settings-extra stack" aria-label="YouTube 게시 예약">
    <h3>YouTube 게시 예약</h3>
    {schedule&&<p>{scheduleLabel[schedule.state]} · {new Date(schedule.publishAt).toLocaleString('ko-KR',{timeZoneName:'short'})}{schedule.channel&&' · '+schedule.channel.title}
      {schedule.videoId&&<a href={'https://www.youtube.com/watch?v='+schedule.videoId} target="_blank" rel="noreferrer"> YouTube 영상 ↗</a>}</p>}
    {schedule?.error&&<small>{schedule.error}</small>}
    {editable&&<>
      <p>{project.seo?.title||project.title}</p>
      {project.seo&&<details><summary>보낼 게시 문구</summary><p>{project.seo.description}</p>{project.product_url&&<p>{project.seo.disclosure}{'\n'}{project.product_url}</p>}</details>}
      <button className="btn xs" disabled={busy} onClick={()=>run(async()=>{setApproved('');setAccount(null);setAccount(await request('/api/production/youtube'))})}>YouTube 채널 확인</button>
      {account&&<b>{account.title}</b>}
      <label>시작 <input type="datetime-local" aria-label="예약 시작" className="in" value={start} onChange={e=>setStart(e.target.value)}/></label>
      <label>끝 <input type="datetime-local" aria-label="예약 끝" className="in" value={end} onChange={e=>setEnd(e.target.value)}/></label>
      <small>{Intl.DateTimeFormat().resolvedOptions().timeZone}</small>
      <button className="btn xs" disabled={busy||!start||!end} onClick={()=>run(async()=>{
        setApproved('');await request('/api/production/reserve',{projectId:project.id,start:new Date(start).toISOString(),end:new Date(end).toISOString()});
      })}>무작위 시간 정하기</button>
      {schedule&&account&&project.seo&&!project.sample&&<>
        <label><input type="checkbox" checked={approved===signature} onChange={e=>{setApproved(e.target.checked?signature:'');setKids('')}}/> {account.title} 채널과 영상 사용 권한을 확인했습니다</label>
        {approved===signature&&<><select aria-label="아동용 여부" className="in" value={kids} onChange={e=>setKids(e.target.value)}>
          <option value="">아동용 여부 선택</option><option value="no">아동용 아님</option><option value="yes">아동용</option></select>
          <button className="btn primary" disabled={!kids||busy} onClick={()=>run(()=>request('/api/production/upload',{
            projectId:project.id,publishAt:schedule.publishAt,channelId:account.id,renderPath:project.render?.path,
            seoRevision:project.seo?.updatedAt,confirmed:true,madeForKids:kids==='yes'}))}>YouTube 업로드 및 예약</button></>}
      </>}
    </>}
    {message&&<small role="alert">{message}</small>}
  </section>;
}
