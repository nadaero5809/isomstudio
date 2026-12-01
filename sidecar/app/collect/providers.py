"""Official API adapters and user-opened search links. §4, §12."""
import os, re, json, html, threading
from urllib.parse import urlsplit, urlunsplit, urlencode, parse_qsl, quote
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError

PLATFORMS=("더우인","샤오홍슈","타오바오","틱톡","유튜브","인스타")
ZH={"샤오홍슈","타오바오","더우인","1688","빌리빌리"}
PUBLIC_SEARCH_PLATFORMS = ("더우인", "샤오홍슈", "타오바오")
YOUTUBE_CONFIGURED_KEY=""
YOUTUBE_SAVED=False
YOUTUBE_LOCK=threading.RLock()

def youtube_key():
    with YOUTUBE_LOCK:
        return YOUTUBE_CONFIGURED_KEY or os.environ.get("ISOM_YOUTUBE_API_KEY","").strip()

def youtube_key_status():
    with YOUTUBE_LOCK:
        key=youtube_key()
        return {"configured":bool(key),"masked":"••••"+key[-4:] if key else "",
                "source":"saved" if YOUTUBE_SAVED else "session" if YOUTUBE_CONFIGURED_KEY else "environment" if key else None}

def set_youtube_key(key,store=None):
    global YOUTUBE_CONFIGURED_KEY,YOUTUBE_SAVED
    with YOUTUBE_LOCK:
        if store:
            store.save("youtube",key)
        YOUTUBE_CONFIGURED_KEY=key
        YOUTUBE_SAVED=bool(key and store and store.available)
        return youtube_key_status()

def restore_youtube_key(store):
    global YOUTUBE_CONFIGURED_KEY,YOUTUBE_SAVED
    with YOUTUBE_LOCK:
        key=store.load("youtube")
        if key and not YOUTUBE_CONFIGURED_KEY:
            YOUTUBE_CONFIGURED_KEY=key
            YOUTUBE_SAVED=True

def clean_query(value):
    return " ".join(str(value or "").split())[:180]
def queries(value):
    if isinstance(value,str): value={"ko":value}
    if not isinstance(value,dict): raise ValueError("검색어를 입력하세요")
    if any(re.search(r"https?://|www\.|\b(?:link\.)?coupang\.com/",str(value.get(key) or ""),re.I)
           for key in ("ko","zh","en")):
        raise ValueError("상품 링크 대신 상품명, 중국어 검색어 또는 모델명을 입력하세요.")
    result={k:clean_query(value.get(k)) for k in ("ko","zh","en")}
    if not any(result.values()):raise ValueError("제품명 또는 검색어를 입력하세요")
    return result
def search_link(platform,query):
    q=quote(query,safe="")
    links={
        "샤오홍슈":"https://www.xiaohongshu.com/search_result?keyword="+q,
        "타오바오":"https://s.taobao.com/search?q="+q,
        "더우인":"https://www.douyin.com/search/"+q,
        "알리":"https://www.aliexpress.com/wholesale?SearchText="+q,
        "빌리빌리":"https://search.bilibili.com/all?keyword="+q,
        "틱톡":"https://www.tiktok.com/search?q="+q,
        "인스타":"https://www.instagram.com/explore/search/keyword/?q="+q,
        "유튜브":"https://www.youtube.com/results?search_query="+q,
        "1688":"https://s.1688.com/selloffer/offer_search.htm?keywords="+q,
        "아마존":"https://www.amazon.com/s?k="+q,
    }
    if platform not in links:raise ValueError("지원되지 않는 플랫폼")
    return links[platform]
def capabilities():
    youtube_ready = bool(youtube_key())
    rows = []
    for platform in PLATFORMS:
        if platform in PUBLIC_SEARCH_PLATFORMS:
            mode, status, label = "public", "ready", "공개 웹 · API 키 불필요"
        elif platform == "유튜브" and youtube_ready:
            mode, status, label = "api", "ready", "공식 API"
        elif platform == "유튜브":
            mode, status, label = "manual", "not_configured", "API 키 미설정 · 직접 검색"
        else:
            mode, status, label = "manual", "manual", "직접 검색 / 출처 담기"
        rows.append({"platform": platform, "mode": mode, "status": status, "label": label})
    return rows
def plan(value,selected,*,query_language=None):
    q=queries(value)
    if query_language is not None and (query_language not in q or not q[query_language]):
        raise ValueError("선택한 언어의 검색어가 없습니다.")
    if not isinstance(selected,list) or not selected or len(selected)>len(PLATFORMS) or any(x not in PLATFORMS for x in selected) or len(set(selected))!=len(selected):raise ValueError("검색 플랫폼을 선택하세요")
    caps={x["platform"]:x for x in capabilities()}
    rows=[]
    for p in selected:
        keyword=q[query_language] if query_language else (
            (q["zh"] if p in ZH else q["en"] if p=="틱톡" else q["ko"]) or q["ko"] or q["en"] or q["zh"])
        cap=caps[p];rows.append({**cap,"query":keyword,"searchUrl":search_link(p,keyword),"count":0,"state":"queued" if cap["mode"] in ("api","public") else cap["status"],"error":None})
    return q,rows
def canonical_url(url):
    if not url:return ""
    u=urlsplit(url);host=(u.hostname or "").lower();path=u.path.rstrip("/") or "/";pairs=parse_qsl(u.query,keep_blank_values=True);params=dict(pairs)
    def domain(d):return host==d or host.endswith("."+d)
    if host in ("www.douyin.com","douyin.com"):
        m=re.fullmatch(r"/(video|note)/(\d{5,24})",path)
        if m:return "https://www.douyin.com/"+m[1]+"/"+m[2]
    if host in ("www.xiaohongshu.com","xiaohongshu.com"):
        m=re.fullmatch(r"/(?:explore|discovery/item|search_result)/([a-fA-F0-9]{24})",path)
        if m:return "https://www.xiaohongshu.com/explore/"+m[1].lower()
    if domain("youtube.com") or domain("youtu.be"):
        ident=(path.split("/")[1] if domain("youtu.be") and len(path.split("/"))>1 else (path.split("/")[2] if len(path.split("/"))>2 and path.split("/")[1] in ("shorts","embed","live") else params.get("v","")))
        if re.fullmatch("[A-Za-z0-9_-]{11}",ident or ""):return "https://www.youtube.com/watch?v="+ident
    if domain("taobao.com") or domain("tmall.com"):
        if re.fullmatch(r"\d+",params.get("id","")):return "https://item.taobao.com/item.htm?id="+params["id"]
    if domain("1688.com"):
        m=re.search(r"/offer/(\d+)",path)
        if m:return "https://detail.1688.com/offer/"+m[1]+".html"
    if domain("aliexpress.com") or domain("aliexpress.us"):
        m=re.search(r"/item/(\d+)",path)
        if m:return "https://www.aliexpress.com/item/"+m[1]+".html"
    if domain("amazon.com") or domain("amazon.co.jp"):
        m=re.search(r"/(?:dp|gp/product)/([A-Za-z0-9]{10})(?:/|$)",path)
        if m:return "https://"+host+"/dp/"+m[1].upper()
    if domain("coupang.com"):
        m=re.search(r"/vp/products/(\d+)",path)
        if m:
            keep=[(k,v) for k,v in pairs if k in ("itemId","vendorItemId")]
            return "https://www.coupang.com/vp/products/"+m[1]+("?" + urlencode(sorted(keep)) if keep else "")
    if domain("tiktok.com"):
        m=re.search(r"/@[^/]+/video/(\d+)",path)
        if m:return "https://www.tiktok.com/"+path.lstrip("/")
    ignore={"fbclid","gclid","spm","scm","ref","ref_","si","share_id","share_token"}
    kept=[(k,v) for k,v in pairs if not k.lower().startswith("utm_") and k.lower() not in ignore]
    return urlunsplit((u.scheme.lower(),u.netloc.lower(),path,urlencode(sorted(kept)),""))
class ProviderError(Exception):
    def __init__(self,state,message):
        self.state=state;super().__init__(message)
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def _yt_request(endpoint,params,key):
    # Fixed Google official origin; no user-supplied network destination, no arbitrary redirect.
    if endpoint not in ("search","videos"):raise ValueError("Unknown endpoint")
    req=Request("https://www.googleapis.com/youtube/v3/"+endpoint+"?"+urlencode(params),headers={"X-Goog-Api-Key":key,"Accept":"application/json"})
    try:
        with build_opener(NoRedirect()).open(req,timeout=18) as response:
            raw=response.read(2*1024*1024+1)
            if len(raw)>2*1024*1024:raise ProviderError("error","응답 크기 제한")
            return json.loads(raw)
    except HTTPError as e:
        if e.code==400:
            try:
                details=json.loads(e.read(16384)).get("error",{}).get("details",[])
                if any(row.get("reason") in ("API_KEY_INVALID","API_KEY_EXPIRED") for row in details if isinstance(row,dict)):
                    raise ProviderError("not_configured","Google이 YouTube 검색 키를 유효하지 않거나 만료된 것으로 응답했습니다.") from None
            except (ValueError,TypeError,AttributeError,OSError):
                pass
            finally:
                e.close()
        if e.code in (401,403):
            raise ProviderError("blocked" if e.code==403 else "not_configured","YouTube API 접근 권한 또는 할당량을 확인하세요.")
        if e.code==429:raise ProviderError("blocked","YouTube API 요청 한도에 도달했습니다.")
        raise ProviderError("error","YouTube API HTTP 오류 "+str(e.code))
    except (URLError,TimeoutError,OSError,ValueError):
        raise ProviderError("error","YouTube API 연결 또는 응답 오류")
def int_or_none(v):
    try:
        x=int(v)
        return x if x>=0 else None
    except (TypeError,ValueError):return None
def seconds(duration):
    m=re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?",str(duration))
    return sum(int(x or 0)*mult for x,mult in zip(m.groups(),(3600,60,1))) if m else None
def normalize_youtube(result,detail):
    details={x.get("id"):x for x in detail.get("items",[])}
    rows=[]
    for x in result.get("items",[]):
        ident=x.get("id",{}).get("videoId")
        if not isinstance(ident,str) or not re.fullmatch("[A-Za-z0-9_-]{11}",ident):continue
        d=details.get(ident,{})
        snippet=d.get("snippet") or x.get("snippet") or {}
        stats=d.get("statistics",{})
        dur=seconds(d.get("contentDetails",{}).get("duration"))
        thumb=snippet.get("thumbnails",{}).get("medium",{}).get("url") or snippet.get("thumbnails",{}).get("default",{}).get("url")
        if not isinstance(thumb,str) or urlsplit(thumb).scheme!="https" or urlsplit(thumb).hostname not in ("i.ytimg.com","img.youtube.com"):thumb=None
        rows.append({"platform":"유튜브","url":"https://www.youtube.com/watch?v="+ident,"title":html.unescape(str(snippet.get("title") or "YouTube 영상"))[:160],
                     "external_id":ident,"metadata":{"author":snippet.get("channelTitle"),"thumbnail":thumb,"publishedAt":snippet.get("publishedAt"),"duration":dur,
                     "views":int_or_none(stats.get("viewCount")),"likes":int_or_none(stats.get("likeCount")),"comments":int_or_none(stats.get("commentCount")),
                     "sales":None,"orders":None,"license":d.get("status",{}).get("license"),"exactness":"api","isShorts":None,"source":"YouTube Data API"}})
    return rows
def youtube_search(query,limit=15,transport=None,*,published_after=None):
    key=youtube_key()
    if not key and transport is None:raise ProviderError("not_configured","YouTube Data API 키가 없습니다.")
    req=transport or _yt_request
    # Official "short" filter is <4 minutes, not a Shorts classification.
    params={"part":"snippet","q":query,"type":"video","videoDuration":"short","maxResults":max(1,min(30,int(limit))),"order":"relevance"}
    if published_after:
        params.update(publishedAfter=published_after,order="viewCount",regionCode="KR")
    result=req("search",params,key)
    ids=[x.get("id",{}).get("videoId") for x in result.get("items",[])]
    ids=[x for x in ids if isinstance(x,str) and re.fullmatch("[A-Za-z0-9_-]{11}",x)]
    detail=req("videos",{"part":"snippet,contentDetails,statistics,status","id":",".join(ids)},key) if ids else {"items":[]}
    return normalize_youtube(result,detail)
