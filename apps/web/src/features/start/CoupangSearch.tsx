import React, {useState} from 'react';

export type CoupangSelection = {revision:string; url:string};
type Status = {configured:boolean; credentialSource:'none'|'session'|'environment'};
type Search = {revision:string; query:string; products:{title:string; brand:string; productId:string; url:string}[]};
const endpoint = '/api/start/coupang';

export function CoupangSearch({projectId, initialQuery, api, onSelect, openExternal, disabled}:{
  projectId:string;
  initialQuery:string;
  api:<T>(path:string, body?:unknown)=>Promise<T>;
  onSelect:(selection:CoupangSelection)=>Promise<void>;
  openExternal:(url:string)=>void;
  disabled:boolean;
}) {
  const [open, setOpen] = useState(false);
  const [status, setStatus] = useState<Status|null>(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [query, setQuery] = useState(initialQuery);
  const [result, setResult] = useState<Search|null>(null);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');

  async function run(label:string, task:()=>Promise<void>) {
    setBusy(label);
    setError('');
    try { await task(); }
    catch (e) { setError(e instanceof Error ? e.message : String(e)); }
    finally { setBusy(''); }
  }

  function configure(event:React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);
    form.reset();
    void run('키 설정 중', async () => {
      setStatus(await api<Status>(endpoint, {accessKey:fields.get('accessKey'), secretKey:fields.get('secretKey')}));
      setSettingsOpen(false);
    });
  }

  const locked = disabled || !!busy;
  return <section className="panel coupang-search">
    <div className="panel-h">
      <span className="h">쿠팡 상품 검색</span>
      <button className="btn xs" aria-expanded={open} disabled={locked} onClick={() => {
        setOpen(!open);
        if (!open) void run('API 설정 확인 중', async () => setStatus(await api<Status>(endpoint)));
      }}>{open ? '접기' : '쿠팡 파트너스 열기'}</button>
    </div>
    {open && <div className="panel-b stack">
      <div className="compact-row wrap">
        <span className={'tag ' + (status?.configured ? 'g' : 'o')}>{status?.configured ? '쿠팡 키 설정됨' : status ? '쿠팡 키 미설정' : '쿠팡 키 상태 확인'}</span>
        <button className="btn xs" aria-expanded={settingsOpen} disabled={locked} onClick={() => setSettingsOpen(!settingsOpen)}>쿠팡 API 키 설정</button>
        {status?.credentialSource === 'session' && <button className="btn xs ghost" disabled={locked}
          onClick={() => void run('키 지우는 중', async () => setStatus(await api<Status>(endpoint,{clear:true})))}>입력한 쿠팡 키 지우기</button>}
      </div>
      {settingsOpen && <form className="stack" autoComplete="off" onSubmit={configure}>
        <div className="query-row coupang-keys">
          <label className="stack"><span className="fl">쿠팡 Access Key</span><input className="in" name="accessKey" required maxLength={160} disabled={locked}/></label>
          <label className="stack"><span className="fl">쿠팡 Secret Key</span><input className="in" name="secretKey" type="password" autoComplete="new-password" required maxLength={160} disabled={locked}/></label>
        </div>
        <div className="compact-row wrap">
          <span className="tiny muted">상품 검색 권한이 있는 쿠팡 파트너스 키를 입력하세요. 앱 서버 종료 시 지워집니다.</span>
          <div className="spacer"/>
          <button className="btn sm" type="submit" disabled={locked}>현재 실행에 쿠팡 키 적용</button>
        </div>
      </form>}
      <form className="stack" onSubmit={event => {
        event.preventDefault();
        void run('쿠팡 상품 검색 중', async () => {
          setResult(await api<Search>(endpoint + '/search', {projectId, query}));
        });
      }}>
        <label className="stack"><span className="fl">쿠팡 상품명</span><input className="in" value={query} maxLength={120}
          onChange={event => setQuery(event.target.value)} placeholder="예: 무선 미니 청소기" disabled={locked}/></label>
        <div className="compact-row wrap">
          <span className="tiny muted">검색어를 쿠팡 파트너스 API로 보냅니다.</span>
          <div className="spacer"/>
          <button className="btn sm primary" type="submit" disabled={locked || !status?.configured || !query.trim()}>쿠팡에서 검색</button>
        </div>
      </form>
      {result && <>
        <div className="compact-row wrap"><b>{result.products.length ? `쿠팡 상품 후보 ${result.products.length}개` : '쿠팡 상품 검색 결과가 없습니다'}</b><span className="tiny muted">{result.query}</span></div>
        <div className="catalog-results">
          {result.products.map(product => <article className="catalog-candidate" key={product.url}>
            <div className="catalog-choice"><span><b>{product.title}</b><small>{product.brand || '브랜드 정보 없음'} · 상품 ID {product.productId}</small></span></div>
            <button className="btn xs ghost" onClick={() => openExternal(product.url)}>상품 ↗</button>
            <button className="btn xs primary" disabled={locked} onClick={() => void run('기준 상품 저장 중',
              () => onSelect({revision:result.revision, url:product.url}))}>기준 상품으로 선택</button>
          </article>)}
        </div>
      </>}
      {(busy || error) && <div className={'seller-result ' + (error ? 'bad' : '')} role="status">{error || busy}</div>}
    </div>}
  </section>;
}
