import React, {useEffect, useRef, useState} from 'react';
import {sourceStateLabel, type BoardSession, type SourceItem} from './collection';

type Props = {
  projectId:string; number:number; title:string; note?:string; board?:BoardSession|null; items:SourceItem[];
  api:<T>(path:string, body?:unknown)=>Promise<T>; refresh:()=>Promise<unknown>;
  open:(url:string)=>void;
  manualOnly?:boolean;
};

export function SearchWorkspace({projectId,number,title,note,board,items,api,refresh,open,manualOnly=false}:Props) {
  const target = useRef<HTMLElement>(null);
  const [channel] = useState(()=>crypto.randomUUID());
  const [notice,setNotice] = useState('');
  const [links,setLinks] = useState('');
  const [importing,setImporting] = useState(false);
  const searchSites = board?.sources ?? [];
  useEffect(()=>{
    const node=target.current;
    if (!node) return;
    async function receive(event:Event) {
      let data;
      try { data=JSON.parse((event as CustomEvent).detail); } catch { return; }
      if (!data || data.channel!==channel || typeof data.id!=='string' || data.id.length>64 ||
        typeof data.text!=='string' || data.text.length>24000) return;
      let answer;
      try {
        const result=await api<{count:number}>('/api/collect/public/import',{projectId,platform:'auto',text:data.text});
        answer={ok:true,count:result.count};
        setNotice(`브라우저에서 가져온 후보 ${result.count}개를 이 편에서 확인할 수 있습니다.`);
        await refresh();
      } catch(error) {
        if (!answer) answer={ok:false,message:error instanceof Error?error.message:'가져오기 실패'};
      }
      node?.dispatchEvent(new CustomEvent('isom-import-reply',{detail:JSON.stringify({id:data.id,...answer})}));
    }
    node.addEventListener('isom-import',receive);
    return ()=>node.removeEventListener('isom-import',receive);
  },[projectId,channel,api,refresh]);
  return <section className="discovery" ref={target} data-isom-board={channel} data-episode={number} aria-label="제품 검색 작업대">
    {!manualOnly&&<><div className="discovery-head"><div><span className="fl">기준 제품</span><h2>{title}</h2></div>
    <div className="discovery-count"><strong>{items.filter(x=>x.origin==='auto'||x.origin==='seller'||x.metadata?.source==='browser-search-import').length}</strong> 검색 후보 <i/> <strong>{items.filter(x=>x.local_path).length}</strong> 편집 가능</div></div>
    {note&&<p>{note}</p>}
    {!!searchSites.length && <div className="discovery-sites">{searchSites.map(site=>
      <button className="discovery-site" key={site.platform} title={site.error||site.label} onClick={()=>open(site.searchUrl)}>
        <strong>{site.platform} ↗</strong><span>{site.query}</span>
        <small>{site.state==='ok'?`자동 검색 ${site.count}건`:sourceStateLabel[site.state]||site.state}</small>
      </button>)}</div>}</>}
    <details><summary>검색 결과 직접 가져오기</summary>
      {!window.isom&&<p>확장 프로그램을 사용하려면 이 탭에서 ‘이 편에 연결’을 누르세요.</p>}
      <textarea className="in" aria-label="가져올 상품·영상 링크" value={links} onChange={event=>setLinks(event.target.value)} rows={2}/>
      <button className="btn sm" disabled={!links.trim()||importing} onClick={async()=>{
        setImporting(true);
        try{
          const result=await api<{count:number}>('/api/collect/public/import',{projectId,platform:'auto',text:links});
          setNotice('후보 '+result.count+'개를 가져왔습니다.');
          setLinks('');
          await refresh();
        }catch(error){setNotice(error instanceof Error?error.message:'가져오기 실패');}
        finally{setImporting(false);}
      }}>후보 가져오기</button>
    </details>
    {notice && <div role="status">{notice}</div>}
  </section>;
}
