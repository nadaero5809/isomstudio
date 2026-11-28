import React, {useRef, useState} from 'react';
import {sourceStateLabel, type BoardSession} from './collection';

const platforms = ['더우인', '샤오홍슈', '타오바오'] as const;
type Platform = typeof platforms[number];
const importPlatforms = [...platforms, '틱톡', '인스타', '유튜브'] as const;
type ImportPlatform = typeof importPlatforms[number];
type Imported = {count:number; itemIds:string[]; shortLinks:number; platforms:Record<string,number>};
const maxHtml = 2 * 1024 * 1024;
const containsLink = /https?:\/\/|www\.|\b(?:link\.)?coupang\.com\//i;
const socialSearch = [
  {name:'틱톡', url:(q:string) => 'https://www.tiktok.com/search?q=' + encodeURIComponent(q)},
  {name:'인스타', url:() => 'https://www.instagram.com/explore/'},
  {name:'유튜브', url:(q:string) => 'https://www.youtube.com/results?search_query=' + encodeURIComponent(q)},
];

function coupangProductLink(text:string) {
  if (text.length > 4096 || /\s/.test(text)) return '';
  try {
    const url = new URL(/^https:\/\//i.test(text) ? text : 'https://' + text);
    if (url.username || url.password || url.port) return '';
    if (url.hostname === 'link.coupang.com' && /^\/a\/[A-Za-z0-9]+\/?$/.test(url.pathname)) return url.href;
    if (['www.coupang.com', 'coupang.com', 'm.coupang.com'].includes(url.hostname)
      && /^\/vp\/products\/\d+\/?$/.test(url.pathname)) return url.href;
  } catch { /* A keyword is not a product URL. */ }
  return '';
}

function readCoupangShare(text:string) {
  const lines = text.trim().split(/\r?\n/).map(line=>line.trim()).filter(Boolean);
  const last = lines.pop() ?? '';
  const parts = last.split('\t');
  const url = coupangProductLink(parts[parts.length - 1].trim());
  const title = (parts.length === 2 ? parts[0] : lines[lines.length - 1])?.trim();
  if (!url || !title || containsLink.test(title) || /^쿠팡을 추천합니다[!.]?$/i.test(title)) return null;
  return {url, title:title.slice(0,180)};
}

function browserLink(platform:Platform, query:string) {
  const keyword = encodeURIComponent(query.trim());
  switch (platform) {
    case '더우인': return 'https://www.douyin.com/search/' + keyword;
    case '샤오홍슈': return 'https://www.xiaohongshu.com/search_result?keyword=' + keyword;
    case '타오바오': return 'https://s.taobao.com/search?q=' + keyword;
  }
}

export function PublicSearchPanel({projectId, suggestedQuery, board, api, onRefresh, openExternal}:{
  projectId:string;
  suggestedQuery:string;
  board?:BoardSession|null;
  api:<T>(path:string, body?:unknown)=>Promise<T>;
  onRefresh:()=>Promise<unknown>;
  openExternal:(url:string)=>void;
}) {
  const [query, setQuery] = useState('');
  const [copiedProductUrl, setCopiedProductUrl] = useState('');
  const [platform, setPlatform] = useState<ImportPlatform|'auto'>('auto');
  const [expanded, setExpanded] = useState(false);
  const [clipboardHtml, setClipboardHtml] = useState('');
  const [text, setText] = useState('');
  const [file, setFile] = useState<File|null>(null);
  const [busy, setBusy] = useState('');
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const fileInput = useRef<HTMLInputElement>(null);
  const draft = query.trim() || suggestedQuery.trim();
  const hasLink = containsLink.test(draft);
  const productUrl = hasLink ? coupangProductLink(draft) : '';
  const keyword = hasLink ? '' : draft.replace(/\s+/g, ' ').slice(0,180);
  const sessionRunning = !!board?.sources.some(row => ['queued', 'running'].includes(row.state));

  async function run(label:string, operation:()=>Promise<void>) {
    setBusy(label);
    setError('');
    setMessage('');
    try {
      await operation();
      await onRefresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy('');
    }
  }

  function search(force:boolean) {
    void run('공개 검색 요청 중', async () => {
      await api('/api/collect/search', {projectId, queries:{zh:keyword}, sources:platforms, force});
    });
  }

  function importResults() {
    void run('브라우저 검색 결과 가져오는 중', async () => {
      if (file && file.size > maxHtml) throw new Error('HTML 파일은 최대 2MB입니다.');
      const html = file ? await file.text() : clipboardHtml;
      const result = await api<Imported>('/api/collect/public/import', {projectId, platform, html, text});
      const sites = Object.entries(result.platforms).map(([name, count]) => `${name} ${count}개`).join(' · ');
      const summary = platform === 'auto' ? `후보 ${result.count}개를 보드에 반영했습니다. ${sites}` : `${platform} 후보 ${result.count}개를 보드에 반영했습니다.`;
      setMessage(summary + (result.shortLinks ? ` 공유 링크 ${result.shortLinks}개는 브라우저에서 원본을 확인하세요.` : ''));
      setText('');
      setClipboardHtml('');
      setFile(null);
      if (fileInput.current) fileInput.current.value = '';
    });
  }

  return <section className="panel public-search-panel" aria-label="API 키 없이 검색">
    <div className="panel-h"><span className="h">API 키 없이 검색</span><span className="r">더우인 · 샤오홍슈 · 타오바오</span></div>
    <div className="panel-b stack">
      <div className="compact-row wrap">
        <input className="in public-search-keyword" aria-label="공개 웹 검색어" value={query} maxLength={4096}
          placeholder={(containsLink.test(suggestedQuery) ? '' : suggestedQuery) || '상품명 · 중국어 검색어 · 모델명'} disabled={!!busy}
          onChange={event => { setQuery(event.target.value); setCopiedProductUrl(''); }}
          onPaste={event => {
            const product = readCoupangShare(event.clipboardData.getData('text/plain'));
            if (!product) return;
            event.preventDefault();
            setQuery(product.title);
            setCopiedProductUrl(product.url);
            setError('');
            setMessage('');
          }}/>
        <button className="btn sm primary" disabled={!keyword || sessionRunning || !!busy} onClick={() => search(false)}>3개 사이트 검색</button>
        <button className="btn xs" disabled={!keyword || sessionRunning || !!busy} onClick={() => search(true)}>다시 요청</button>
      </div>
      {hasLink && <div className="seller-result" role="status">
        <div className="compact-row wrap">
          <b>상품 링크가 입력됐습니다. 해외 검색에는 상품명이 필요합니다.</b>
          {productUrl && <button className="btn xs" onClick={() => openExternal(productUrl)}>쿠팡 상품 열기 ↗</button>}
        </div>
        <span>{productUrl ? '쿠팡 상세 페이지에서 상품명을 복사하거나, 확장 프로그램에서 상품명을 복사해 이 입력칸에 붙여넣으세요.' : '링크를 지우고 상품명이나 모델명을 입력하세요.'}</span>
      </div>}
      {copiedProductUrl && <div className="compact-row wrap">
        <span className="tiny muted">복사한 쿠팡 상품명을 검색어에 넣었습니다.</span>
        <button className="btn xs ghost" onClick={() => openExternal(copiedProductUrl)}>원본 상품 ↗</button>
      </div>}
      <div className="public-search-sources">
        {platforms.map(name => {
          const state = board?.sources.find(row => row.platform === name && row.mode === 'public' && row.query === keyword);
          return <article className="public-search-source" key={name}>
            <div className="compact-row"><b>{name}</b><div className="spacer"/>
              <button className="btn xs" disabled={!keyword} onClick={() => openExternal(browserLink(name, keyword))}>{name} 열기 ↗</button>
            </div>
            <span className="tiny muted">{state ? (state.state === 'ok' ? `후보 ${state.count}개` : sourceStateLabel[state.state] || state.state) : '검색 대기 전'}</span>
            {state?.error && <span className="tiny muted">{state.error}</span>}
          </article>;
        })}
      </div>
      <div className="compact-row wrap">
        <span className="tiny muted">확장 프로그램으로 틱톡·인스타·유튜브와 위 3개 사이트의 후보 링크를 복사할 수 있습니다.</span>
        <div className="spacer"/>
        <button className="btn sm" aria-expanded={expanded} onClick={() => setExpanded(!expanded)}>브라우저 결과 가져오기</button>
      </div>
      {expanded && <div className="stack">
        <div className="compact-row wrap">
          <span className="tiny muted">브라우저에서 검색하고 확장 프로그램으로 보이는 후보를 복사하세요.</span>
          {socialSearch.map(site => <button key={site.name} className="btn xs"
            onClick={() => openExternal(site.url(keyword))}>{site.name} 열기 ↗</button>)}
        </div>
        <div className="compact-row wrap">
          <label className="fl" htmlFor="public-search-platform">가져올 사이트</label>
          <select id="public-search-platform" className="in mini-select" value={platform} disabled={!!busy}
            onChange={event => setPlatform(event.target.value as ImportPlatform|'auto')}>
            <option value="auto">자동 분류</option>
            {importPlatforms.map(name => <option key={name}>{name}</option>)}
          </select>
          <label className="tiny muted">또는 저장한 HTML <input ref={fileInput} type="file" accept=".html,.htm,text/html"
            disabled={!!busy} onChange={event => setFile(event.target.files?.[0] ?? null)}/></label>
        </div>
        <textarea className="in" aria-label="복사한 검색 결과 또는 공유 링크" rows={4} value={text} disabled={!!busy}
          placeholder="확장 프로그램이 복사한 목록, 검색 결과 영역 또는 공유 링크를 붙여넣으세요."
          onChange={event => setText(event.target.value)}
          onPaste={event => {
            const html = event.clipboardData.getData('text/html');
            if (html) setClipboardHtml(old => old.length + html.length <= maxHtml ? old + html : html);
          }}/>
        {clipboardHtml && <span className="tiny muted">복사된 상세 링크도 함께 가져옵니다. <button className="btn xs ghost" onClick={() => setClipboardHtml('')}>복사 HTML 지우기</button></span>}
        <div className="compact-row align-right"><button className="btn sm primary" onClick={importResults}
          disabled={!!busy || !(text.trim() || file || clipboardHtml)}>후보 보드에 반영</button></div>
      </div>}
      {(busy || message || error) && <div className={'seller-result ' + (error ? 'bad' : '')} role="status">{error || busy || message}</div>}
    </div>
  </section>;
}
