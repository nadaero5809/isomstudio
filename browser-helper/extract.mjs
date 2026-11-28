// This function is serialized into the active tab. It has no imports or closures.
export function collectIsomLinks(checkUrl) {
  const sites = {
    'www.douyin.com': 'douyin', 'douyin.com': 'douyin',
    'www.xiaohongshu.com': 'xhs', 'xiaohongshu.com': 'xhs',
    's.taobao.com': 'taobao', 'www.taobao.com': 'taobao', 'item.taobao.com': 'taobao',
    'detail.tmall.com': 'taobao',
    'www.coupang.com': 'coupang', 'coupang.com': 'coupang', 'm.coupang.com': 'coupang',
    'www.tiktok.com': 'tiktok', 'tiktok.com': 'tiktok', 'm.tiktok.com': 'tiktok',
    'www.instagram.com': 'instagram', 'instagram.com': 'instagram', 'm.instagram.com': 'instagram',
    'www.youtube.com': 'youtube', 'youtube.com': 'youtube', 'm.youtube.com': 'youtube', 'youtu.be': 'youtube',
  };
  if (checkUrl !== undefined && checkUrl !== true) {
    try {
      const url = new URL(checkUrl);
      return url.protocol === 'https:' && !url.username && !url.password && !url.port && Object.hasOwn(sites, url.hostname);
    } catch { return false; }
  }
  const platform = Object.hasOwn(sites, location.hostname) ? sites[location.hostname] : '';
  if (location.protocol !== 'https:' || !platform) return {state:'unsupported', rows:[]};
  const title = document.title.trim();
  if (/验证码|安全验证|访问受限|captcha|verify to continue/i.test(title) || /^(登录|请登录|登录页|login|sign in)$/i.test(title)) {
    return {state:'restricted', rows:[]};
  }
  if (checkUrl === true) {
    const blockers = document.querySelectorAll('input[type="password"], [role="dialog"], [aria-modal="true"]');
    for (const node of blockers) {
      if (visible(node) && (node.matches('input[type="password"]') || /로그인|log in|sign in|登录|验证|captcha|verify/i.test(node.innerText || ''))) {
        return {state:'restricted', rows:[]};
      }
    }
  }
  if (platform === 'coupang') {
    const match = location.pathname.match(/^\/vp\/products\/(\d{1,24})\/?$/);
    if (!match) return {state:'unsupported', rows:[]};
    const name = [
      document.querySelector('meta[property="og:title"]')?.content,
      document.querySelector('h1')?.innerText,
      title,
    ].map(value => (value ?? '').replace(/\s+/g, ' ').trim().replace(/\s+(?:\||-|–)\s+쿠팡!?\s*$/i, ''))
      .find(value => value && !/^(쿠팡[!]?|coupang|access denied|접근 제한|상품 상세)$/i.test(value)
        && !/https?:\/\/|captcha|verify to continue/i.test(value));
    if (!name) return {state:'ready', rows:[]};
    const url = new URL('https://www.coupang.com/vp/products/' + match[1]);
    const currentParams = new URLSearchParams(location.search);
    for (const key of ['itemId', 'vendorItemId']) {
      const values = currentParams.getAll(key);
      if (values.length === 1 && /^\d{1,24}$/.test(values[0])) url.searchParams.set(key, values[0]);
    }
    return {state:'ready', reference:true, rows:[{url:url.href, title:name.slice(0,160)}]};
  }

  function normalize(raw) {
    let url;
    try { url = new URL(raw, location.href); } catch { return null; }
    if (url.protocol !== 'https:' || url.username || url.password || url.port) return null;
    const target = Object.hasOwn(sites, url.hostname) ? sites[url.hostname] : '';
    if (target !== platform) return null;
    const pathname = url.pathname.replace(/\/$/, '');
    if (platform === 'douyin') {
      return /^\/(video|note)\/\d{5,24}$/.test(pathname) ? 'https://www.douyin.com' + pathname : null;
    }
    if (platform === 'xhs') {
      const match = pathname.match(/^\/(?:explore|discovery\/item|search_result)\/([a-f0-9]{24})$/i);
      return match ? 'https://www.xiaohongshu.com/explore/' + match[1].toLowerCase() : null;
    }
    if (platform === 'tiktok') {
      return /^\/@[A-Za-z0-9._]{1,40}\/video\/\d{5,24}$/.test(pathname) ? 'https://www.tiktok.com' + pathname : null;
    }
    if (platform === 'instagram') {
      const match = pathname.match(/^\/(reels?|p|tv)\/([A-Za-z0-9_-]{5,32})$/);
      return match ? `https://www.instagram.com/${match[1] === 'reels' ? 'reel' : match[1]}/${match[2]}/` : null;
    }
    if (platform === 'youtube') {
      const ids = url.searchParams.getAll('v');
      const id = url.hostname === 'youtu.be' ? pathname.slice(1)
        : pathname === '/watch' && ids.length === 1 ? ids[0]
        : pathname.match(/^\/(?:shorts|live|embed)\/([A-Za-z0-9_-]{11})$/)?.[1];
      return id && /^[A-Za-z0-9_-]{11}$/.test(id) ? 'https://www.youtube.com/watch?v=' + id : null;
    }
    const ids = url.searchParams.getAll('id');
    if (pathname !== '/item.htm' || ids.length !== 1 || !/^\d{5,24}$/.test(ids[0])) return null;
    const host = url.hostname === 'detail.tmall.com' ? url.hostname : 'item.taobao.com';
    return 'https://' + host + '/item.htm?id=' + ids[0];
  }

  function visible(element) {
    if (element.closest('[hidden], [aria-hidden="true"], [inert]') || !element.getClientRects().length) return false;
    const style = getComputedStyle(element);
    return style.visibility === 'visible' && style.opacity !== '0';
  }

  const rows = new Map();
  const thumbnails = new Map();
  const shortLinks = new Map();
  const add = (url, label, raw) => {
    if (url && (platform === 'tiktok' || /\/(shorts|reels?)\//.test(new URL(raw).pathname))) {
      const link = new URL(raw);
      shortLinks.set(url, link.origin + link.pathname);
    }
    if (!url || (rows.has(url) && rows.get(url))) return;
    rows.set(url, label.replace(/\s+/g, ' ').trim().slice(0, 160));
  };
  const current = normalize(location.href);
  if (current) {
    add(current, title, location.href);
  } else {
    const anchors = document.querySelectorAll('a[href]');
    for (let index = 0; index < Math.min(anchors.length, 6000) && rows.size < 30; index++) {
      const anchor = anchors[index];
      const url = normalize(anchor.href);
      if (!url || !visible(anchor)) continue;
      const img=anchor.querySelector('img');
      add(url, anchor.innerText || anchor.getAttribute('aria-label') || img?.alt || '', anchor.href);
      if(checkUrl===true && img?.currentSrc)thumbnails.set(url,img.currentSrc);
    }
  }
  return {state:'ready', rows:[...rows].map(([url, label]) => ({url,title:label,...(thumbnails.has(url)?{thumbnail:thumbnails.get(url)}:{}),
    ...(checkUrl===true&&shortLinks.has(url)?{shortFormUrl:shortLinks.get(url)}:{})}))};
}

export function formatClipboard(rows) {
  return rows.map(row => row.title ? row.title + '\t' + row.url : row.url).join('\n');
}
