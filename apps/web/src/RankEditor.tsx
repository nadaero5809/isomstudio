import React, {useEffect,useRef,useState} from 'react';
import './rank-editor.css';

export type RankOptions={position:'upper'|'middle'|'lower';blur:'auto'|'off'};
type Position={x:number;y:number};
type Mask={id:string;x:number;y:number;w:number;h:number;start:number;end:number;origin?:'auto'|'manual';review?:string};
type Blur={mode:'auto'|'manual'|'off';strength:'light'|'medium'|'strong';status:string;excluded:string[]};
type Clip={id:string;rank:number;caption:string;start:number;end:number;fit:string;override:boolean;
 position:Position&{width:number};filters:Mask[];blur:Blur};
type View={revision:string;layout:Position&{width:number;gap:number};clips:Clip[];hasLatest:boolean;
 versions:{id:string;createdAt:string}[]};
type Draft={position?:Position|null;scope:'all'|'clip';blur:Blur&{manual:Mask[]}};
type Api=<T>(path:string,body?:unknown,signal?:AbortSignal)=>Promise<T>;
type Drag={kind:'rank'|'new'|'move'|'size';start:Position;origin:Position;mask?:Mask;id?:string};
const positions={upper:.32,middle:.5,lower:.7};
const scanLabels:Record<string,string>={pending:'미검사',unavailable:'자동 감지 도구 없음',failed:'감지 실패',off:'미검사'};
const limit=(n:number,lo:number,hi:number)=>Math.max(lo,Math.min(n,hi));
const safeRank=(p:Position)=>({x:limit(p.x,.035,.55),y:limit(p.y,.24,.78)});

export function loadRankOptions():RankOptions{
  try{
    const data=JSON.parse(localStorage.getItem('isom.rankOptions')||'{}');
    return {position:Object.hasOwn(positions,data.position)?data.position:'middle',blur:data.blur==='off'?'off':'auto'};
  }catch{return {position:'middle',blur:'auto'};}
}

export function RankOptionsFields({value,change,disabled,blurLocked=false}:{value:RankOptions;change:(value:RankOptions)=>void;
  disabled:boolean;blurLocked?:boolean}){
  return <div className="compact-row wrap">
    <label>순위 자막 위치 <select className="in" value={value.position} disabled={disabled}
      onChange={e=>change({...value,position:e.target.value as RankOptions['position']})}>
      <option value="upper">왼쪽 위</option><option value="middle">왼쪽 가운데</option><option value="lower">왼쪽 아래</option>
    </select></label>
    <label>원본 자막 <select className="in" aria-label="원본 자막 처리" value={blurLocked?'off':value.blur} disabled={disabled||blurLocked}
      onChange={e=>change({...value,blur:e.target.value as RankOptions['blur']})}>
      <option value="auto">자동 블러</option><option value="off">끄기</option>
    </select></label>
    <button className="btn xs" disabled={disabled} onClick={e=>{
      localStorage.setItem('isom.rankOptions',JSON.stringify(value));
      e.currentTarget.textContent='기본값 저장됨';
    }}>기본값 저장</button>
  </div>;
}

export function RankEditor({projectId,request,readVideo,refresh,renderPath}:{projectId:string;request:Api;
 readVideo:(id:string)=>Promise<Blob>;refresh:()=>Promise<unknown>;renderPath?:string}){
  const route='/api/projects/'+projectId;
  const [view,setView]=useState<View>(),[clipId,setClipId]=useState(''),[draft,setDraft]=useState<Draft>();
  const [time,setTime]=useState(0),[original,setOriginal]=useState(false),[frame,setFrame]=useState('');
  const [dirty,setDirty]=useState(false),[dragging,setDragging]=useState(false),[busy,setBusy]=useState('');
  const [message,setMessage]=useState(''),[error,setError]=useState(''),[frameError,setFrameError]=useState('');
  const [currentMask,setCurrentMask]=useState(''),[video,setVideo]=useState('');
  const [sourceRatio,setSourceRatio]=useState<number>();
  const [thumbs,setThumbs]=useState<Record<string,string>>({});
  const drag=useRef<Drag|null>(null);
  const initialRequest=useRef(request);
  const clip=view?.clips.find(item=>item.id===clipId);
  const auto=clip?.filters.filter(box=>box.origin==='auto')||[];
  const selected=draft?.blur.manual.find(box=>box.id===currentMask);

  function useClip(value:Clip,keepTime=false){
    setClipId(value.id);setDraft({scope:'clip',blur:{...value.blur,manual:value.filters.filter(m=>m.origin==='manual')}});
    if(!keepTime){setTime(value.start);setFrame('');setSourceRatio(undefined);}
    setCurrentMask('');setDirty(false);
  }
  useEffect(()=>{
    let valid=true;
    void initialRequest.current<View>(route+'/rank-edit').then(data=>{
      if(valid){setView(data);if(data.clips[0])useClip(data.clips[0]);}
    }).catch(e=>{if(valid)setError(e.message);});
    return ()=>{valid=false;};
  },[route]);
  useEffect(()=>{
    if(!view||Object.keys(thumbs).length)return;
    const controller=new AbortController();
    void (async()=>{
      const loaded:Record<string,string>={};
      for(const row of view.clips){
        try{
          const result=await initialRequest.current<{image:string}>(route+'/rank-frame',
            {revision:view.revision,clipId:row.id,time:(row.start+row.end)/2,original:true,thumbnail:true},controller.signal);
          loaded[row.id]=result.image;
        }catch{if(controller.signal.aborted)return;}
      }
      if(!controller.signal.aborted)setThumbs(loaded);
    })();
    return ()=>controller.abort();
  },[route,view]);
  useEffect(()=>{
    if(!renderPath)return;
    let valid=true;
    void initialRequest.current<View>(route+'/rank-edit').then(result=>{
      if(valid)setView(old=>old&&old.revision===result.revision?result:old);
    }).catch(()=>{});
    return ()=>{valid=false;};
  },[route,renderPath]);
  useEffect(()=>{
    if(!draft||!clipId||!view||dragging)return;
    const controller=new AbortController();
    const timer=window.setTimeout(async()=>{
      try{
        const result=await request<{clipId:string;time:number;image:string}>(route+'/rank-frame',
          {revision:view.revision,clipId,time,original,...draft},controller.signal);
        if(!controller.signal.aborted&&result.clipId===clipId&&Math.abs(result.time-time)<.00001){
          setFrame(result.image);setFrameError('');
        }
      }catch(e){if(!controller.signal.aborted)setFrameError(e instanceof Error?e.message:String(e));}
    },180);
    return ()=>{clearTimeout(timer);controller.abort();};
  },[route,request,draft,clipId,time,original,view,dragging]);
  useEffect(()=>()=>{if(video)URL.revokeObjectURL(video)},[video]);

  const update=(fn:(current:Draft)=>Draft)=>{setDraft(old=>old?fn(old):old);setDirty(true);setMessage('');};
  const updateMask=(value:Mask)=>update(old=>({...old,blur:{...old.blur,manual:old.blur.manual.map(m=>m.id===value.id?value:m)}}));
  const loc=draft?.position||(draft?.position===null?view?.layout:clip?.position);
  const target=9/16;
  const visible=clip?.fit==='cover'&&sourceRatio?
    {x:Math.max(0,(1-target/sourceRatio)/2),y:Math.max(0,(1-sourceRatio/target)/2)}:null;
  function pointer(event:React.PointerEvent<HTMLDivElement>):Position{
    const rect=event.currentTarget.getBoundingClientRect();
    return {x:limit((event.clientX-rect.left)/rect.width,0,1),y:limit((event.clientY-rect.top)/rect.height,0,1)};
  }
  function begin(event:React.PointerEvent<HTMLDivElement>){
    if(!draft||!clip||event.button!==0||busy)return;
    const target=event.target as HTMLElement;
    const start=pointer(event);
    const mask=draft.blur.manual.find(m=>m.id===target.closest<HTMLElement>('[data-mask]')?.dataset.mask);
    if(!original){
      if(!loc||!target.closest('.rank-position-handle'))return;
      drag.current={kind:'rank',start,origin:loc};
    }else if(mask){
      setCurrentMask(mask.id);
      drag.current={kind:target.closest('.rank-mask-handle')?'size':'move',start,origin:mask,mask};
    }else if(!target.closest('button')&&draft.blur.manual.length<12){
      const id='box-'+crypto.randomUUID();
      const created={id,...start,w:0,h:0,start:Math.min(time,clip.end-.04),end:clip.end};
      drag.current={kind:'new',start,origin:start,id};
      setCurrentMask(id);
      update(old=>({...old,blur:{...old.blur,mode:old.blur.mode==='off'?'manual':old.blur.mode,manual:[...old.blur.manual,created]}}));
    }else return;
    event.currentTarget.setPointerCapture(event.pointerId);
    setDragging(true);
    event.preventDefault();
  }
  function move(event:React.PointerEvent<HTMLDivElement>){
    const state=drag.current;
    if(!state||!draft)return;
    const point=pointer(event),dx=point.x-state.start.x,dy=point.y-state.start.y;
    if(state.kind==='rank'){
      update(old=>({...old,position:safeRank({x:state.origin.x+dx,y:state.origin.y+dy})}));
    }else if(state.kind==='new'){
      const m=draft.blur.manual.find(box=>box.id===state.id);
      if(m)updateMask({...m,x:Math.min(point.x,state.start.x),y:Math.min(point.y,state.start.y),w:Math.abs(dx),h:Math.abs(dy)});
    }else if(state.mask){
      const m=state.mask;
      if(state.kind==='move')updateMask({...m,x:limit(m.x+dx,0,1-m.w),y:limit(m.y+dy,0,1-m.h)});
      else updateMask({...m,w:limit(m.w+dx,.01,1-m.x),h:limit(m.h+dy,.01,1-m.y)});
    }
  }
  function end(){
    const state=drag.current;
    if(state?.kind==='new')update(old=>({...old,blur:{...old.blur,manual:old.blur.manual.filter(
      m=>m.id!==state.id||m.w>=.01&&m.h>=.01)}}));
    drag.current=null;setDragging(false);
  }
  async function save(render=false){
    if(!view||!draft||!clip)return;
    setBusy(render?'새 MP4 만들기 요청 중':'저장 중');setError('');
    try{
      const result=await request<View>(route+'/rank-edit',{revision:view.revision,clipId,...draft,render});
      setView(result);useClip(result.clips.find(m=>m.id===clipId)!,true);
      setMessage(render?'새 MP4 버전을 만드는 중입니다. 진행창에서 확인할 수 있습니다.':'자막·블러 설정을 저장했습니다.');
      await refresh();
    }catch(e){setError(e instanceof Error?e.message:String(e));}
    finally{setBusy('');}
  }
  async function detect(){
    if(!view)return;
    setBusy('선택한 컷의 원본 자막 검사 중');setError('');
    try{
      const result=await request<View>(route+'/rank-scan',{revision:view.revision,clipId});
      setView(result);useClip(result.clips.find(m=>m.id===clipId)!,true);
      setOriginal(true);await refresh();
    }catch(e){setError(e instanceof Error?e.message:String(e));}
    finally{setBusy('');}
  }
  async function versions(id?:string){
    setError('');
    try{
      if(id)setVideo(URL.createObjectURL(await readVideo(id)));
      else if(view){
        const result=await request<View>(route+'/rank-edit');
        if(result.revision===view.revision)setView(result);
      }
    }catch(e){setError(e instanceof Error?e.message:String(e));}
  }

  if(!clip||!draft||!view||!loc)return <section className="panel rank-editor"><div className="panel-b" role={error?'alert':'status'}>{error||'컷과 편집 정보를 불러오는 중…'}</div></section>;
  return <section className="panel rank-editor">
    <div className="panel-h"><b>순위 자막 · 원본 자막 블러</b></div>
    <div className="panel-b stack">
      <div className="compact-row wrap" aria-label="순위 컷 선택">{view.clips.map(row=><button key={row.id} className={'btn sm rank-cut '+(row.id===clipId?'primary':'')}
        aria-pressed={row.id===clipId} disabled={!!busy||dirty} onClick={()=>useClip(row)}>
        {thumbs[row.id]&&<img src={thumbs[row.id]} alt=""/>}
        <span>{row.rank}위 · {row.start.toFixed(1)}–{row.end.toFixed(1)}초</span>
      </button>)}</div>
      <div className="rank-editor-grid">
        <div className="stack">
          <div className="compact-row wrap">
            <button className="btn xs" aria-pressed={!original} onClick={()=>{setOriginal(false);setFrame('');}}>결과 보기</button>
            <button className="btn xs" aria-pressed={original} onClick={()=>{setOriginal(true);setFrame('');}}>원본 · 블러 영역</button>
          </div>
          <div className="rank-canvas">
            {frame?<div className="rank-edit-stage" onPointerDown={begin} onPointerMove={move} onPointerUp={end} onPointerCancel={end}>
              <img src={frame} alt={original?'원본 영상 프레임':'자막과 블러를 합성한 미리보기'} draggable={false}
                onLoad={e=>{if(original)setSourceRatio(e.currentTarget.naturalWidth/e.currentTarget.naturalHeight);}}/>
              {original&&visible&&<div className="rank-visible-source" aria-label="최종 영상에 표시되는 원본 영역"
                style={{inset:`${visible.y*100}% ${visible.x*100}%`}}/>}
              {!original&&<div className="rank-position-handle" role="img" aria-label="순위 자막 위치 조절 영역"
                style={{left:(loc.x*100)+'%',top:(loc.y*100)+'%',width:(view.layout.width*100)+'%'}}/>}
              {original&&[...auto,...draft.blur.manual].map(m=>
                <div key={m.id} className={'rank-mask '+(m.origin==='auto'?'automatic':'manual')+
                  (currentMask===m.id?' selected':'')+((time<m.start||time>=m.end||draft.blur.mode==='off'||
                    (m.origin==='auto'&&(draft.blur.mode!=='auto'||draft.blur.excluded.includes(m.id))))?' inactive':'')}
                  data-mask={m.id} style={{left:m.x*100+'%',top:m.y*100+'%',width:m.w*100+'%',height:m.h*100+'%'}}>
                  {m.origin!=='auto'&&<i className="rank-mask-handle"/>}
                </div>)}
            </div>:<p>미리보기 프레임을 불러오는 중…</p>}
          </div>
          {frameError&&<small role="alert">{frameError}</small>}
          <label>원본 시점 {time.toFixed(2)}초 <input aria-label="원본 시점" type="range" min={clip.start} max={clip.end} step=".01"
            value={time} onChange={e=>setTime(+e.target.value)}/></label>
        </div>
        <div className="stack">
          <strong>{clip.caption}</strong>
          <label>순위 자막 적용 범위 <select className="in" value={draft.scope}
            onChange={e=>{const scope=e.target.value as Draft['scope'];setDraft({...draft,scope});}}>
            <option value="clip">이 컷만</option><option value="all">전체 컷</option>
          </select></label>
          <div className="compact-row wrap">{Object.entries(positions).map(([name,y],i)=><button
            className="btn xs" key={name} onClick={()=>{if(original)setFrame('');setOriginal(false);update(old=>({...old,position:{x:.06,y}}));}}>
            {['왼쪽 위','왼쪽 가운데','왼쪽 아래'][i]}
          </button>)}<button className="btn xs" onClick={()=>update(old=>({...old,position:null}))}>위치 초기화</button></div>
          <label>좌우 위치 <input aria-label="순위 자막 좌우 위치" type="range" min=".035" max=".55" step=".005" value={loc.x}
            onChange={e=>update(old=>({...old,position:{x:+e.target.value,y:loc.y}}))}/></label>
          <label>상하 위치 <input aria-label="순위 자막 상하 위치" type="range" min=".24" max=".78" step=".005" value={loc.y}
            onChange={e=>update(old=>({...old,position:{x:loc.x,y:+e.target.value}}))}/></label>
          <div className="hr"/>
          <div className="compact-row wrap"><label>원본 자막 처리 <select className="in" value={draft.blur.mode}
            onChange={e=>{const mode=e.target.value as Blur['mode'];update(old=>({...old,blur:{...old.blur,mode}}));}}>
            <option value="auto">자동 + 수동</option><option value="manual">수동만</option><option value="off">끄기</option>
          </select></label>
          <label>블러 강도 <select className="in" value={draft.blur.strength}
            onChange={e=>{const strength=e.target.value as Blur['strength'];update(old=>({...old,blur:{...old.blur,strength}}));}}>
            <option value="light">약</option><option value="medium">보통</option><option value="strong">강</option>
          </select></label></div>
          <div className="compact-row wrap"><small>{scanLabels[draft.blur.status]||'자동 감지 '+auto.length+'개'}</small>
            <button className="btn xs" disabled={!!busy||dirty} onClick={detect}>이 컷 자막 감지</button>
            <button className="btn xs" onClick={()=>{if(!original)setFrame('');setOriginal(true);}}>원본 위에 직접 그리기</button>
          </div>
          {auto.length>0&&<details><summary>자동 감지 영역 {auto.length}개</summary>{auto.map((m,i)=><label key={m.id} className="compact-row">
            <input type="checkbox" checked={!draft.blur.excluded.includes(m.id)} onChange={e=>{
              const checked=e.target.checked;
              update(old=>({...old,blur:{...old.blur,excluded:checked?old.blur.excluded.filter(x=>x!==m.id):[...old.blur.excluded,m.id]}}));
            }}/>영역 {i+1} · {m.start.toFixed(2)}–{m.end.toFixed(2)}초{m.review&&<small>검토 · {m.review}</small>}
          </label>)}</details>}
          {draft.blur.manual.length>0&&<label>수동 박스 <select className="in" value={currentMask} onChange={e=>setCurrentMask(e.target.value)}>
            <option value="">박스를 선택하세요</option>{draft.blur.manual.map((m,i)=><option key={m.id} value={m.id}>박스 {i+1}</option>)}
          </select></label>}
          {selected&&<div className="compact-row wrap">
            <label>블러 시작(원본 초) <input className="in" type="number" min={clip.start} max={selected.end-.04} step=".01" value={selected.start}
              onChange={e=>updateMask({...selected,start:limit(+e.target.value,clip.start,selected.end-.04)})}/></label>
            <label>블러 끝(원본 초) <input className="in" type="number" min={selected.start+.04} max={clip.end} step=".01" value={selected.end}
              onChange={e=>updateMask({...selected,end:limit(+e.target.value,selected.start+.04,clip.end)})}/></label>
            <button className="btn xs" onClick={()=>{update(old=>({...old,blur:{...old.blur,manual:old.blur.manual.filter(m=>m.id!==currentMask)}}));setCurrentMask('');}}>박스 삭제</button>
          </div>}
        </div>
      </div>
      {error&&<small role="alert">{error}</small>}
      {(message||busy)&&<small role="status">{busy||message}</small>}
      <div className="compact-row wrap">
        {dirty&&<small>저장하거나 되돌리면 다른 컷을 선택할 수 있습니다.</small>}
        <button className="btn xs" disabled={!dirty||!!busy} onClick={()=>useClip(clip,true)}>편집 되돌리기</button>
        <button className="btn sm" disabled={!dirty||!!busy} onClick={()=>void save()}>이 컷 설정 저장</button>
        <button className="btn sm primary" disabled={!!busy} onClick={()=>void save(true)}>새 버전 만들기</button>
      </div>
      <details onToggle={e=>{if(e.currentTarget.open)void versions();}}>
        <summary>완성본 버전</summary>{!view.versions.length&&<p>완성된 영상이 없습니다.</p>}
        {view.versions.map((v,i)=><button key={v.id} className="btn xs" onClick={()=>void versions(v.id)}>
          {i===0?'최근 완성본':'이전 완성본'} · {new Date(v.createdAt).toLocaleString('ko-KR')}
        </button>)}
        {video&&<><button className="btn xs" onClick={()=>setVideo('')}>영상 닫기</button>
          <video className="famous-video-preview" src={video} controls playsInline aria-label="완성본 버전 미리보기"/></>}
      </details>
    </div>
  </section>;
}
