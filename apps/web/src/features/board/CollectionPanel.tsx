import React,{useState} from 'react';
import {BoardSession,Queries,sourcePlatforms,sourceStateLabel} from './collection';
export function CollectionPanel({title,board,sourceChoice,setSourceChoice,busy,onSearch,openExternal}:{
title:string;board?:BoardSession|null;sourceChoice:string[];setSourceChoice:(values:string[])=>void;busy:boolean;onSearch:(queries:Queries,sources:string[],force:boolean)=>void;openExternal:(url:string)=>void}){
 const[q,setQ]=useState<Queries>(board?.queries||{ko:title==='새 편'?'':title.replace(' · 샘플',''),zh:'',en:''});
 const selected=sourceChoice.filter(x=>sourcePlatforms.includes(x));
 return <div className="card collection-card">
  <div className="card-title"><div><h2>🔎 비슷한 제품·영상 찾기</h2><p>검색어와 플랫폼을 조합합니다. 공식 API는 실제 결과를 가져오고, 나머지는 검색 페이지에서 직접 고릅니다.</p></div><span className="tag">수집 엔진 v0.2</span></div>
  <div className="query-fields">{([['ko','한국어','제품명'],['zh','중국어','중국어 제품명 (선택)'],['en','영어','영문 제품명 (선택)']] as const).map(([k,l,ph])=><label key={k}>{l}<input placeholder={ph} value={q[k]} onChange={e=>setQ(a=>({...a,[k]:e.target.value}))}/></label>)}</div>
  <div className="source-grid">{sourcePlatforms.map(s=>{const state=board?.sources.find(x=>x.platform===s);const active=selected.includes(s);return <div key={s} className={'source-option '+(active?'included':'')}>
   <button className="source-pick" onClick={()=>setSourceChoice(active?selected.filter(x=>x!==s):[...selected,s])}><strong>{active?'✓ ':'＋ '}{s}</strong><small>{state?sourceStateLabel[state.state]||state.state:s==='유튜브'?'공식 API 옵션':'직접 검색'}</small></button>
   {state&&<div className="source-outcome"><span>{state.state==='ok'?state.count+'건':state.query}</span><button title={state.error||'검색 페이지 열기'} onClick={()=>openExternal(state.searchUrl)}>열기 ↗</button></div>}
  </div>})}</div>
  {board?.sources.filter(x=>x.error).map(x=><div className="notice error source-error" key={x.platform}>{x.platform} · {x.error}</div>)}
  <div className="row"><span className="muted">{selected.length}개 플랫폼 · 중국어/영어 미입력 시 한국어 사용</span><button disabled={busy||!selected.length||!Object.values(q).some(v=>v.trim())} onClick={()=>onSearch(q,selected,true)}>다시 검색</button><button className="primary" disabled={busy||!selected.length||!Object.values(q).some(v=>v.trim())} onClick={()=>onSearch(q,selected,false)}>검색 시작 →</button></div>
  {board&&<p className="muted">세션 저장됨 · 자동 검색 성공 {board.sources.filter(x=>x.state==='ok').length}곳 · 직접 검색 {board.sources.filter(x=>['manual','not_configured'].includes(x.state)).length}곳. 검색 링크의 건수는 실제 후보가 등록된 경우에만 표시됩니다.</p>}
 </div>
}
