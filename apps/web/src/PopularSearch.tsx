import React, {useEffect,useState} from 'react';
import type {Api} from './StudioSettings';
import {ItemscoutSearch} from './ItemscoutSearch';

const API='/api/insights/naver';
type Catalog={categories:Record<string,string>;periods:Record<string,string>;defaultCategory:string};
type Ranking={date:string;source:'naver'|'paste';notice?:string;rows:{rank:number;keyword:string}[]};

export function PopularSearch({request,useTopic,open}:{request:Api;useTopic:(keyword:string)=>void;open:(url:string)=>void}){
  const [source,setSource]=useState<'naver'|'itemscout'>('naver');
  const [catalog,setCatalog]=useState<Catalog>();
  const [category,setCategory]=useState('');
  const [period,setPeriod]=useState('date');
  const [ranking,setRanking]=useState<Ranking|null>(null);
  const [loading,setLoading]=useState(false);
  const [readError,setReadError]=useState('');

  useEffect(()=>{
    let active=true;
    void request<Catalog>(API).then(data=>{
      if(active){setCatalog(data);setCategory(data.defaultCategory);}
    }).catch(reason=>{
      if(active)setReadError(String(reason instanceof Error?reason.message:reason));
    });
    return ()=>{active=false;};
  },[request]);

  function clearRanking(){
    setRanking(null);
    setReadError('');
  }

  async function searchRanking(event:React.FormEvent){
    event.preventDefault();
    if(!category||loading)return;
    clearRanking();
    setLoading(true);
    try{
      setRanking(await request<Ranking>(API+'/rank/'+category+'/'+period));
    }catch(reason){setReadError(String(reason instanceof Error?reason.message:reason));}
    finally{setLoading(false);}
  }

  return <div className="screen on">
    <div className="work-head">
      <div><div className="t">인기 검색어</div></div>
    </div>
    <div className="body-pad stack">
      <div className="compact-row wrap" role="group" aria-label="인기 검색어 출처">
        <button type="button" className={'btn sm '+(source==='naver'?'primary':'')} aria-pressed={source==='naver'} onClick={()=>setSource('naver')}>네이버 데이터랩</button>
        <button type="button" className={'btn sm '+(source==='itemscout'?'primary':'')} aria-pressed={source==='itemscout'} onClick={()=>setSource('itemscout')}>아이템스카우트</button>
      </div>
      {source==='itemscout'&&<ItemscoutSearch request={request} useTopic={useTopic} open={open}/>}
      <div hidden={source!=='naver'}><section className="panel" aria-label="분야별 인기 검색어">
        <div className="panel-b stack">
          {catalog&&<form className="compact-row wrap" onSubmit={event=>void searchRanking(event)}>
            <label>분야 <select className="in" aria-label="쇼핑 분야" value={category} disabled={loading}
              onChange={event=>{setCategory(event.target.value);clearRanking();}}>
              {Object.entries(catalog.categories).map(([id,label])=><option value={id} key={id}>{label}</option>)}
            </select></label>
            <label>기간 <select className="in" aria-label="집계 기간" value={period} disabled={loading}
              onChange={event=>{setPeriod(event.target.value);clearRanking();}}>
              {Object.entries(catalog.periods).map(([id,label])=><option value={id} key={id}>{label}</option>)}
            </select></label>
            <button type="submit" className="btn sm primary" disabled={loading||!category}>검색</button>
          </form>}
          {loading&&<p role="status">네이버 데이터랩 순위를 불러오는 중입니다.</p>}
          {catalog&&!loading&&!ranking&&!readError&&<p className="muted">분야와 기간을 선택한 뒤 검색을 누르세요.</p>}
          {readError&&<p role="alert" className="seller-result bad">{readError}</p>}
          {ranking&&<>
            <p className="muted">{ranking.source==='naver'?'네이버 데이터랩':'이전에 저장한 순위'} · {ranking.date||'집계 날짜 미포함'}</p>
            {ranking.notice&&<p role="status">최신 순위 조회 실패 · {ranking.notice}</p>}
            <ol className="publish-list" aria-label="검색어 순위">
              {ranking.rows.map(({rank,keyword})=><li className="publish-row" key={rank}>
                <span className="mono" aria-label={rank+'위'}>{rank}</span>
                <strong>{keyword}</strong><span className="spacer"/>
                <button type="button" className="btn sm" aria-label={keyword+' 쇼츠 주제로 사용'} onClick={()=>useTopic(keyword)}>쇼츠 주제로 사용</button>
              </li>)}
            </ol>
          </>}
        </div>
      </section></div>
    </div>
  </div>;
}
