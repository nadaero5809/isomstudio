import React,{useEffect,useState} from 'react';
import type {Api} from './StudioSettings';

const API='/api/insights/itemscout';
const SITE='https://itemscout.io/keyword';
const periods={daily:'일간 트렌드',weekly:'주간 트렌드'} as const;
type Trend={date:string;rows:{rank:number;keyword:string;category:string;searches:string;products:string;competition:string}[]};
type Trends=Record<keyof typeof periods,Trend>;

export function ItemscoutSearch({request,useTopic,open}:{request:Api;useTopic:(value:string)=>void;open:(url:string)=>void}){
  const [period,setPeriod]=useState<keyof typeof periods>('daily');
  const [data,setData]=useState<Trends>();
  const [loading,setLoading]=useState(true);
  const [trendError,setTrendError]=useState('');
  const [refresh,setRefresh]=useState(0);
  const [keyword,setKeyword]=useState('');
  const [searching,setSearching]=useState(false);
  const [searchNotice,setSearchNotice]=useState('');
  const [searchError,setSearchError]=useState('');

  useEffect(()=>{
    let active=true;
    void request<Trends>(API+'/trends').then(value=>{if(active)setData(value);})
      .catch(reason=>{if(active)setTrendError(reason instanceof Error?reason.message:String(reason));})
      .finally(()=>{if(active)setLoading(false);});
    return ()=>{active=false;};
  },[request,refresh]);

  async function search(event:React.FormEvent){
    event.preventDefault();
    const value=keyword.trim();
    if(searching||!value)return;
    setSearching(true);setSearchError('');setSearchNotice('');
    try{
      const result=await request<{state:'login'|'opened'}>(API+'/search',{keyword:value});
      setSearchNotice(result.state==='login'
        ? `열린 아이템스카우트 창에서 로그인하면 ‘${value}’ 검색을 이어갈 수 있습니다.`
        : `열린 아이템스카우트 창에서 ‘${value}’ 검색 결과를 확인할 수 있습니다.`);
    }catch(reason){setSearchError(reason instanceof Error?reason.message:String(reason));}
    finally{setSearching(false);}
  }

  const trend=data?.[period];
  return <section className="panel" aria-label="아이템스카우트 인기 검색어">
    <div className="panel-b stack">
      <form className="compact-row wrap" onSubmit={event=>void search(event)}>
        <label className="field">키워드 검색 <input className="in" aria-label="아이템스카우트 키워드" placeholder="검색할 상품 또는 키워드"
          maxLength={100} value={keyword} disabled={searching} onChange={event=>setKeyword(event.target.value)}/></label>
        <button type="submit" className="btn sm primary" disabled={!keyword.trim()||searching}>{searching?'검색 창 여는 중…':'아이템스카우트 검색'}</button>
      </form>
      {searchNotice&&<p role="status">{searchNotice}</p>}
      {searchError&&<p role="alert" className="seller-result bad">{searchError}</p>}
      <div className="compact-row wrap" role="group" aria-label="트렌드 기간">
        {(Object.keys(periods) as (keyof typeof periods)[]).map(value=><button type="button" key={value}
          className={'btn sm '+(period===value?'primary':'')} aria-pressed={period===value} onClick={()=>setPeriod(value)}>{periods[value]}</button>)}
        <span className="spacer"/>
        <button type="button" className="btn sm" disabled={loading} onClick={()=>{setLoading(true);setTrendError('');setRefresh(value=>value+1);}}>새로고침</button>
        <button type="button" className="btn sm ghost" onClick={()=>open(SITE)}>원본 ↗</button>
      </div>
      {loading&&<p role="status">아이템스카우트 트렌드를 불러오는 중입니다.</p>}
      {trendError&&<p role="alert" className="seller-result bad">{trendError}</p>}
      {trend&&<>
        <p className="muted">아이템스카우트 · {trend.date} 기준</p>
        <div className="itemscout-table-wrap"><table className="itemscout-table" aria-label={periods[period]+' 순위'}>
          <thead><tr>{['순위','키워드','대표 카테고리','검색수','상품수','경쟁강도','제작'].map(label=><th key={label} scope="col">{label}</th>)}</tr></thead>
          <tbody>{trend.rows.map(row=><tr key={row.rank}>
            <td>{row.rank}</td><th scope="row">{row.keyword}</th><td>{row.category||'—'}</td>
            <td>{row.searches||'—'}</td><td>{row.products||'—'}</td><td>{row.competition||'—'}</td>
            <td><button type="button" className="btn xs" aria-label={row.keyword+' 쇼츠 주제로 사용'} onClick={()=>useTopic(row.keyword)}>쇼츠 주제로 사용</button></td>
          </tr>)}</tbody>
        </table></div>
      </>}
    </div>
  </section>;
}
