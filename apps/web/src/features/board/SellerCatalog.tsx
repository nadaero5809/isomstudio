import React, {useEffect, useRef, useState} from 'react';
import {AffiliateSearchCheck} from './AffiliateSearchCheck';

type Reference = {title:string; brand:string; model:string; gtin:string};
type Match = Reference & {platform:string; productUrl:string; reason:string; videoCount:number; imageUrl?:string|null};
type Catalog = {
  revision:string|null;
  reference:Reference;
  rowCount:number;
  query:string|null;
  searchMode?:'image';
  totalMatches:number;
  warnings:{line:number; message:string}[];
  matches:Match[];
  searchLinks:{platform:string; url:string}[];
  live?:Catalog;
};
type Affiliate = {configured:boolean; credentialSource:'none'|'session'|'environment'};
type ImageAccess = {configured:boolean; session:boolean};
type Collection = {registered:number; scans:number; errors:{line:number; error:string}[]};
type Props = {
  projectId:string;
  api:<T>(path:string, body?:unknown)=>Promise<T>;
  onCollected:()=>Promise<unknown>;
  openExternal:(url:string)=>void;
};
const endpoint = '/api/collect/seller/catalog';
const affiliateEndpoint = '/api/collect/seller/affiliate';
const imageSignatureEndpoint = affiliateEndpoint + '/image-signature';
const imageLimit = 1024 * 1024;
const fields = [
  ['title', '기준 상품명', '상품명 또는 검색 키워드'],
  ['brand', '브랜드', '선택'],
  ['model', '모델명', '예: MX-200'],
  ['gtin', 'GTIN / 바코드', '8·12·13·14자리'],
] as const;

export function SellerCatalog({projectId, api, onCollected, openExternal}:Props) {
  const [mode, setMode] = useState<'catalog'|'live'>('catalog');
  const [local, setLocal] = useState<Catalog|null>(null);
  const [live, setLive] = useState<Catalog|null>(null);
  const [affiliate, setAffiliate] = useState<Affiliate|null>(null);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [searchMode, setSearchMode] = useState<'keyword'|'image'>('keyword');
  const [imageFile, setImageFile] = useState<File|null>(null);
  const [imageAccess, setImageAccess] = useState<ImageAccess|null>(null);
  const [imageSettings, setImageSettings] = useState(false);
  const catalog = mode === 'catalog' ? local : (live?.searchMode ?? 'keyword') === searchMode ? live : null;
  const [reference, setReference] = useState<Reference>({title:'', brand:'', model:'', gtin:''});
  const [file, setFile] = useState<File|null>(null);
  const [selected, setSelected] = useState<string[]>([]);
  const [busy, setBusy] = useState('');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const input = useRef<HTMLInputElement>(null);
  const imageInput = useRef<HTMLInputElement>(null);

  useEffect(() => {
    let active = true;
    api<Catalog>(endpoint + '/' + projectId).then(result => {
      if (active) {
        setLocal(result);
        setLive(result.live ?? null);
        setSearchMode(result.live?.searchMode ?? 'keyword');
        if (!result.live?.searchMode) setQuery(result.live?.query ?? '');
        setReference(result.reference);
      }
    }).catch(e => { if (active) setError(String(e.message || e)); });
    return () => { active = false; };
  }, [api, projectId]);

  useEffect(() => {
    if (mode !== 'live' || searchMode !== 'image') return;
    let active = true;
    void api<ImageAccess>(imageSignatureEndpoint).then(result => { if (active) setImageAccess(result); })
      .catch(e => { if (active) setError(String(e.message || e)); });
    return () => { active = false; };
  }, [api, mode, searchMode]);

  function changeMode(next:'catalog'|'live') {
    if (next === mode) return;
    setMode(next);
    setSelected([]);
    setMessage('');
    setError('');
    const prior = next === 'live' ? live : local;
    if (prior) setReference(prior.reference);
    if (next === 'live') void api<Affiliate>(affiliateEndpoint).then(setAffiliate).catch(e => setError(String(e.message || e)));
  }

  async function run(label:string, operation:()=>Promise<void>) {
    setBusy(label);
    setError('');
    setMessage('');
    try {
      await operation();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy('');
    }
  }

  function findMatches() {
    void run('상품 후보 비교 중', async () => {
      const body:{projectId:string; reference:Reference; catalog?:string} = {projectId, reference};
      if (file) {
        if (file.size > 384 * 1024) throw Error('카탈로그는 최대 384KB입니다.');
        const bytes = await file.arrayBuffer();
        try {
          body.catalog = new TextDecoder('utf-8', {fatal:true}).decode(bytes);
        } catch {
          body.catalog = new TextDecoder('euc-kr', {fatal:true}).decode(bytes);
        }
      }
      const result = await api<Catalog>(endpoint, body);
      setLocal(result);
      setReference(result.reference);
      setSelected([]);
      setFile(null);
      if (input.current) input.current.value = '';
    });
  }

  function findLiveMatches() {
    void run('알리 공식 API 검색 중', async () => {
      const result = await api<Catalog>(endpoint + '/live', {projectId, reference, query});
      setLive(result);
      setReference(result.reference);
      setQuery(result.query ?? '');
      setSelected([]);
      setMessage(`알리 공식 API 검색 완료 · 후보 ${result.totalMatches}개`);
    });
  }

  function findImageMatches() {
    if (!imageFile) return;
    void run('알리 공식 API 이미지 검색 중', async () => {
      if (imageFile.size > imageLimit) throw Error('상품 이미지는 최대 1MB입니다.');
      const reader = new FileReader();
      const image = await new Promise<string>((resolve, reject) => {
        reader.onload = () => resolve(String(reader.result).split(',', 2)[1] ?? '');
        reader.onerror = () => reject(Error('이미지 파일을 읽을 수 없습니다.'));
        reader.readAsDataURL(imageFile);
      });
      const result = await api<Catalog>(endpoint + '/live', {projectId, reference, image});
      setLive(result);
      setReference(result.reference);
      setSelected([]);
      setImageFile(null);
      if (imageInput.current) imageInput.current.value = '';
      setMessage(`알리 이미지 검색 완료 · 후보 ${result.totalMatches}개`);
    });
  }

  function selectSearchMode(next:'keyword'|'image') {
    if (next === searchMode) return;
    setSearchMode(next);
    setSelected([]);
    setMessage('');
    setError('');
  }

  function configureImage(event:React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const fields = new FormData(form);
    form.reset();
    void run('이미지 검색 서명 설정 중', async () => {
      setImageAccess(await api<ImageAccess>(imageSignatureEndpoint, {appSignature:fields.get('appSignature')}));
      setImageSettings(false);
    });
  }

  function configureAffiliate(event:React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    const body = {appKey:values.get('appKey'), appSecret:values.get('appSecret'), trackingId:values.get('trackingId')};
    form.reset();
    void run('알리 API 키 설정 중', async () => {
      setAffiliate(await api<Affiliate>(affiliateEndpoint, body));
      setSettingsOpen(false);
      setMessage('키가 현재 실행에 설정됐습니다. 상품 검색으로 API 권한을 확인하세요.');
    });
  }

  function collectMatches() {
    void run('영상 후보 등록 중', async () => {
      const result = await api<Collection>(endpoint + '/collect', {
        projectId, revision:catalog?.revision, urls:selected,
      });
      setMessage(`직접 영상 후보 ${result.registered}개 등록 · 상품 페이지 ${result.scans}개 검사 접수`);
      if (result.errors.length) setError(result.errors.map(x => x.error).join(' · '));
      setSelected([]);
      await onCollected();
    });
  }

  const stale = fields.some(([key]) => reference[key] !== catalog?.reference[key])
    || (mode === 'live' ? (searchMode === 'image' ? !!imageFile : query.trim() !== (live?.query ?? '')) : !!file);
  const hasReference = !!(reference.title.trim() || reference.model.trim() || reference.gtin.trim());
  const matches = catalog?.matches ?? [];

  return <div className="seller-catalog stack">
    <div className="compact-row wrap" aria-label="상품 검색 방식">
      <button className={'chip ' + (mode === 'catalog' ? 'on' : '')} aria-pressed={mode === 'catalog'} disabled={!!busy} onClick={() => changeMode('catalog')}>카탈로그 파일</button>
      <button className={'chip ' + (mode === 'live' ? 'on' : '')} aria-pressed={mode === 'live'} disabled={!!busy} onClick={() => changeMode('live')}>알리 공식 API</button>
    </div>
    <div className="query-row catalog-reference">
      {fields.map(([key, label, placeholder]) => <label className="stack" key={key}>
        <span className="fl">{label}</span>
        <input className="in" value={reference[key]} placeholder={placeholder}
          maxLength={key === 'title' ? 160 : 80} disabled={!local || !!busy}
          onChange={e => setReference(old => ({...old, [key]:e.target.value}))}/>
      </label>)}
    </div>
    {mode === 'catalog' ? <>
    <div className="compact-row wrap">
      <input ref={input} hidden type="file" accept=".csv,.tsv,text/csv,text/tab-separated-values"
        onChange={e => setFile(e.target.files?.[0] ?? null)}/>
      <button className="btn sm" disabled={!catalog || !!busy} onClick={() => input.current?.click()}>카탈로그 파일 선택</button>
      <span className="tiny muted">{file?.name || (catalog?.rowCount ? `저장된 상품 ${catalog.rowCount}행` : 'CSV·TSV 최대 500행')}</span>
      <div className="spacer"/>
      <button className="btn sm primary" disabled={!catalog || !!busy || !hasReference} onClick={findMatches}>상품 후보 비교</button>
    </div>
    <p className="mini-note">필수 열 <code>productUrl,title</code> · 선택 열 <code>brand,model,gtin,mediaUrl</code> · GTIN은 앞자리 0을 포함해 텍스트로 저장하세요.</p>
    {!!catalog?.searchLinks.length && <div className="compact-row wrap">
      <span className="tiny muted">쇼핑몰에서 직접 검색</span>
      {catalog.searchLinks.map(({platform, url}) => <button className="chip" key={platform} disabled={stale} onClick={() => openExternal(url)}>{platform} ↗</button>)}
    </div>}
    {!!catalog?.warnings.length && <details className="seller-result">
      <summary>카탈로그 확인 사항 {catalog.warnings.length}건</summary>
      <ul>{catalog.warnings.map((warning, index) => <li key={index}>{warning.line}행 · {warning.message}</li>)}</ul>
    </details>}
    </> : <>
      <div className="compact-row wrap">
        <span className={'tag ' + (affiliate?.configured ? 'g' : 'o')}>
          {affiliate ? (affiliate.configured ? 'API 키 설정됨' : 'API 키 미설정') : 'API 설정 확인 중'}
        </span>
        <button className="btn xs" aria-expanded={settingsOpen} disabled={!!busy} onClick={() => setSettingsOpen(!settingsOpen)}>알리 API 키 설정</button>
        {affiliate?.credentialSource === 'session' && <button className="btn xs ghost" disabled={!!busy}
          onClick={() => void run('알리 API 키 지우는 중', async () => {
            setAffiliate(await api<Affiliate>(affiliateEndpoint, {clear:true}));
            setMessage('현재 실행에 입력한 키를 지웠습니다.');
          })}>입력한 키 지우기</button>}
      </div>
      {settingsOpen && <form className="stack" onSubmit={configureAffiliate} autoComplete="off">
        <div className="query-row affiliate-keys">
          <label className="stack"><span className="fl">App Key</span><input className="in" name="appKey" maxLength={160} required disabled={!!busy}/></label>
          <label className="stack"><span className="fl">App Secret</span><input className="in" name="appSecret" type="password" autoComplete="new-password" maxLength={160} required disabled={!!busy}/></label>
          <label className="stack"><span className="fl">Tracking ID</span><input className="in" name="trackingId" maxLength={160} required disabled={!!busy}/></label>
        </div>
        <div className="compact-row wrap">
          <span className="mini-note">상품 검색 권한이 있는 AliExpress Portals 키를 입력하세요. 앱 서버를 종료하면 입력한 키가 지워집니다.</span>
          <div className="spacer"/>
          <button className="btn sm" type="submit" disabled={!!busy}>현재 실행에 키 적용</button>
        </div>
      </form>}
      <div className="compact-row wrap" aria-label="알리 검색 방식">
        <button className="chip" aria-pressed={searchMode === 'keyword'} disabled={!!busy} onClick={() => selectSearchMode('keyword')}>키워드 검색</button>
        <button className="chip" aria-pressed={searchMode === 'image'} disabled={!!busy} onClick={() => selectSearchMode('image')}>이미지 검색</button>
      </div>
      {searchMode === 'keyword' ? <>
      <label className="stack"><span className="fl">알리 검색어</span>
        <input className="in" value={query} onChange={e => setQuery(e.target.value)} maxLength={120} disabled={!!busy}
          placeholder="영문 상품명 또는 모델명 · 비우면 기준 상품 정보 사용"/>
      </label>
      <div className="compact-row wrap">
        <span className="tiny muted">검색어를 알리 공식 API에 보내 한국 배송 상품 후보를 조회합니다.</span>
        <div className="spacer"/>
        <button className="btn sm primary" onClick={findLiveMatches}
          disabled={!affiliate?.configured || !hasReference || !!busy}>알리 상품 검색</button>
      </div>
      </> : <>
        <div className="compact-row wrap">
          <span className={'tag ' + (imageAccess?.configured ? 'g' : 'o')}>{imageAccess?.configured ? '이미지 서명 설정됨' : '이미지 서명 미설정'}</span>
          <button className="btn xs" aria-expanded={imageSettings} disabled={!!busy}
            onClick={() => setImageSettings(!imageSettings)}>이미지 서명 설정</button>
          {imageAccess?.session && <button className="btn xs ghost" disabled={!!busy}
            onClick={() => void run('이미지 검색 서명 지우는 중', async () => {
              setImageAccess(await api<ImageAccess>(imageSignatureEndpoint, {clear:true}));
            })}>입력한 이미지 서명 지우기</button>}
        </div>
        {imageSettings && <form className="compact-row wrap" autoComplete="off" onSubmit={configureImage}>
          <label className="stack"><span className="fl">이미지 API app_signature</span><input className="in" name="appSignature" type="password" autoComplete="new-password" maxLength={320} required disabled={!!busy}/></label>
          <button className="btn xs" type="submit" disabled={!!busy}>현재 실행에 이미지 서명 적용</button>
        </form>}
        <label className="stack"><span className="fl">검색할 상품 사진</span>
          <input ref={imageInput} className="in" type="file" accept="image/jpeg,image/png,image/webp" disabled={!!busy}
            onChange={e => setImageFile(e.target.files?.[0] ?? null)}/>
        </label>
        <div className="compact-row wrap">
          <span className="tiny muted">{imageFile?.name || 'JPG·PNG·WebP 최대 1MB'} · 검색 버튼을 누르면 변환한 사진을 알리 공식 API에 보냅니다.</span>
          <div className="spacer"/>
          <button className="btn sm primary" disabled={!affiliate?.configured || !imageAccess?.configured || !hasReference || !imageFile || !!busy}
            onClick={findImageMatches}>알리 이미지로 검색</button>
        </div>
      </>}
      <AffiliateSearchCheck projectId={projectId} revision={live?.revision ?? null} api={api}/>
    </>}
    {catalog?.revision && <div className="compact-row wrap">
      <b>{catalog.totalMatches ? `상품 후보 ${catalog.totalMatches}개` : mode === 'live' ? '알리 검색 결과가 없습니다' : catalog.rowCount ? '일치하는 상품 후보가 없습니다' : '카탈로그 파일을 선택하면 상품을 비교할 수 있습니다'}</b>
      {catalog.totalMatches > matches.length && <span className="tiny muted">상위 {matches.length}개 표시</span>}
      {stale && <span className="tiny muted">변경한 내용으로 다시 비교하세요</span>}
    </div>}
    {!!matches.length && <>
      <div className="catalog-results">
        {matches.map(match => <article className="catalog-candidate" key={match.productUrl}>
          <label className="catalog-choice">
            <input type="checkbox" checked={selected.includes(match.productUrl)}
              disabled={stale || !!busy || (selected.length >= 12 && !selected.includes(match.productUrl))}
              onChange={e => setSelected(old => e.target.checked ? [...old, match.productUrl] : old.filter(url => url !== match.productUrl))}/>
            {match.imageUrl && <img className="catalog-thumbnail" src={match.imageUrl} alt="" loading="lazy" referrerPolicy="no-referrer"/>}
            <span><b>{match.title}</b><small>{match.platform} · {mode === 'live' ? '제휴 API' : [match.brand, match.model].filter(Boolean).join(' ') || '브랜드·모델 정보 없음'}</small></span>
          </label>
          <span className={'tag ' + (match.reason === '상품명 유사' || mode === 'live' ? 'o' : 'g')}>{match.reason}</span>
          <span className="tiny muted">{match.videoCount ? `영상 주소 ${match.videoCount}개` : '상세 페이지 검사'}</span>
          <button className="btn xs ghost" onClick={() => openExternal(match.productUrl)}>상품 ↗</button>
        </article>)}
      </div>
      <div className="compact-row wrap">
        <span className="tiny muted">옵션과 구성품을 확인한 뒤 선택하세요 · 최대 12개</span>
        <div className="spacer"/>
        <button className="btn sm primary" disabled={!selected.length || stale || !!busy} onClick={collectMatches}>선택 상품 영상 수집 {selected.length}개</button>
      </div>
    </>}
    {(busy || message || error) && <div className={'seller-result ' + (error ? 'bad' : '')} role="status">{error || busy || message}</div>}
  </div>;
}
