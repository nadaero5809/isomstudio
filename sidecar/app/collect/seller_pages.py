"""Public seller-page metadata adapters; never executes scripts, signs requests or uses login sessions."""
from __future__ import annotations
import hashlib, html, ipaddress, json, re, socket, threading, time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, urljoin, parse_qs
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler
from urllib.error import HTTPError, URLError
from urllib.robotparser import RobotFileParser
from .providers import ProviderError, seconds

PAGE_HOSTS={
    "타오바오":("item.taobao.com","detail.tmall.com","www.taobao.com"),
    "1688":("detail.1688.com","www.1688.com"),
    "알리":("www.aliexpress.com","aliexpress.com","ko.aliexpress.com","m.aliexpress.com","www.aliexpress.us","aliexpress.us"),
    "아마존":("www.amazon.com","amazon.com","www.amazon.co.jp","amazon.co.jp","www.amazon.de","www.amazon.co.uk","www.amazon.ca"),
}
MEDIA_DOMAINS={
    "타오바오":("alicdn.com","taobaocdn.com","cloud.video.taobao.com","video.taobao.com"),
    "1688":("alicdn.com","1688.com","cloud.video.taobao.com"),
    "알리":("alicdn.com","aliexpress-media.com","aliexpress.com"),
    "아마존":("media-amazon.com","ssl-images-amazon.com","amazon.com","amazon.co.jp","amazon.de","amazon.co.uk","amazon.ca"),
}
PAGE_LIMIT=4*1024*1024
MEDIA_LIMIT=200*1024*1024
UA="IsomStudio/0.4"
VIDEO_EXT={".mp4",".mov",".webm"}
IMAGE_EXT={".jpg",".jpeg",".png",".webp"}
def trusted_suffix(host,domains):return any(host==d or host.endswith("."+d) for d in domains)
def parsed_url(value):
    if not isinstance(value,str) or not value or len(value)>4096 or any(ord(x)<32 or x.isspace() for x in value) or "\\" in value:raise ValueError("올바른 HTTPS 링크를 입력하세요.")
    try:
        p=urlsplit(value);host=(p.hostname or "").lower()
        if p.scheme!="https" or not host or p.username or p.password or p.port not in (None,443) or not re.fullmatch(r"[a-z0-9.-]+",host):raise ValueError()
        return p,host
    except ValueError:raise ValueError("올바른 HTTPS 링크를 입력하세요.") from None
def product_url(value):
    p,host=parsed_url(value)
    platform=next((k for k,hosts in PAGE_HOSTS.items() if host in hosts),None)
    if not platform:raise ValueError("타오바오·1688·알리·아마존의 상품 상세 주소가 필요합니다. 단축 링크는 공식 페이지에서 연 뒤 상세 주소를 사용하세요.")
    if platform=="타오바오":
        ids=parse_qs(p.query).get("id",[])
        if p.path!="/item.htm" or len(ids)!=1 or not re.fullmatch(r"\d{5,24}",ids[0]):raise ValueError("타오바오 상품 상세 주소(item.htm?id=...)를 입력하세요.")
        host="detail.tmall.com" if host=="detail.tmall.com" else "item.taobao.com"
        return platform,"https://"+host+"/item.htm?id="+ids[0],ids[0]
    if platform=="1688":
        m=re.fullmatch(r"/offer/(\d{5,24})\.html/?",p.path)
        if not m:raise ValueError("1688 상품 상세 주소(offer/상품번호.html)를 입력하세요.")
        return platform,"https://detail.1688.com/offer/"+m[1]+".html",m[1]
    if platform=="알리":
        m=re.fullmatch(r"/item/(\d{5,24})\.html/?",p.path)
        if not m:raise ValueError("알리 상품 상세 주소(item/상품번호.html)를 입력하세요.")
        return platform,"https://"+host+"/item/"+m[1]+".html",m[1]
    m=re.search(r"/(?:dp|gp/product)/([A-Za-z0-9]{10})(?:/|$)",p.path)
    if not m:raise ValueError("아마존 상품 상세 주소(dp/ASIN)를 입력하세요.")
    return platform,"https://"+host+"/dp/"+m[1].upper(),m[1].upper()
def media_url(raw,base,platform,extensions=VIDEO_EXT):
    if not isinstance(raw,str) or not raw.strip():return None
    try:
        value=urljoin(base,html.unescape(raw.strip()));p,host=parsed_url(value)
    except ValueError:return None
    # Signed or session-bearing references are not copied or transformed.
    if p.query or p.fragment or not trusted_suffix(host,MEDIA_DOMAINS.get(platform,())):return None
    if Path(p.path).suffix.lower() not in extensions:return None
    if any(seg in (".","..") for seg in p.path.split("/")):return None
    return urlunsplit(("https",host,p.path,"",""))
def small_text(x,limit=160):
    return " ".join(html.unescape(x).split())[:limit] if isinstance(x,str) else ""
class ProductParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta={};self.videos=[];self.ld=[];self.depth=0;self.video_poster=None;self.script=False;self.parts=[];self.title_on=False;self.title=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=="meta":
            key=(a.get("property") or a.get("name") or "").lower()
            if key.startswith("og:") or key in ("twitter:title","twitter:player:stream"):
                val=a.get("content")
                if val:self.meta.setdefault(key,[]).append(val)
        elif tag=="video":
            self.depth+=1;self.video_poster=a.get("poster")
            if a.get("src"):self.videos.append((a["src"],self.video_poster,"html-video",None,None))
        elif tag=="source" and self.depth>0 and a.get("src"):
            self.videos.append((a["src"],self.video_poster,"html-video",None,None))
        elif tag=="script" and (a.get("type") or "").lower().split(";")[0].strip()=="application/ld+json":
            self.script=True;self.parts=[]
        elif tag=="title":self.title_on=True
    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
        if tag in ("video","script","title"):self.handle_endtag(tag)
    def handle_endtag(self,tag):
        if tag=="video":self.depth=max(0,self.depth-1);self.video_poster=None
        elif tag=="script" and self.script:
            self.script=False
            try:self.ld.append(json.loads("".join(self.parts)))
            except (ValueError,RecursionError):pass
            self.parts=[]
        elif tag=="title":self.title_on=False
    def handle_data(self,data):
        if self.script:self.parts.append(data)
        if self.title_on:self.title.append(data)
def nodes(root):
    todo=[root];count=0
    while todo and count<20000:
        x=todo.pop();count+=1
        if isinstance(x,dict):
            yield x;todo.extend(x.values())
        elif isinstance(x,list):todo.extend(x)
def types(x):
    t=x.get("@type",[])
    return [t] if isinstance(t,str) else t if isinstance(t,list) else []
def text_value(x):
    if isinstance(x,str):return x
    if isinstance(x,list):return next((v for v in x if isinstance(v,str)),"")
    return ""
def parse_product(page_html,source,origin="public-page"):
    platform,source,product_id=product_url(source)
    if not isinstance(page_html,str) or len(page_html.encode("utf-8"))>PAGE_LIMIT:raise ValueError("HTML 최대 4MB")
    parser=ProductParser();parser.feed(page_html);parser.close()
    title=small_text(text_value(parser.meta.get("og:title")) or "".join(parser.title))
    # Restrict extraction to explicit, public media metadata, not arbitrary script strings.
    candidates=list(parser.videos)
    for key in ("og:video","og:video:url","og:video:secure_url","twitter:player:stream"):
        for u in parser.meta.get(key,[]):candidates.append((u,text_value(parser.meta.get("og:image")),"open-graph",None,None))
    for root in parser.ld:
        for n in nodes(root):
            t=types(n)
            if "Product" in t and not title:title=small_text(n.get("name"))
            if "VideoObject" in t:
                links=n.get("contentUrl")
                if isinstance(links,str):links=[links]
                if isinstance(links,list):
                    for u in links[:20]:candidates.append((u,text_value(n.get("thumbnailUrl")),"json-ld",n.get("name"),seconds(n.get("duration"))))
    # Detect visible login/rate-limit pages by title, not incidental page JavaScript.
    if re.search(r"captcha|robot check|access denied|sign in|log in|登录|安全验证|访问受限|접근 제한|로그인",title,re.I):
        raise ProviderError("blocked","상품 페이지에 로그인 또는 확인이 필요합니다. 자동 수집을 중단했습니다.")
    result=[];seen={};unavailable=0
    for raw,poster,evidence,name,duration in candidates:
        u=media_url(raw,source,platform)
        if not u:
            unavailable+=1;continue
        if u in seen:
            old=seen[u]
            if duration is not None:old["metadata"]["duration"]=duration
            if evidence=="json-ld":
                old["metadata"]["evidence"]=evidence
                if small_text(name):old["title"]=small_text(name)
            continue
        ident=hashlib.sha256((source+"\n"+u).encode()).hexdigest()
        n=small_text(name) or (title or platform+" 상품")+" · 영상 "+str(len(result)+1)
        result.append({"title":n[:160],"sourceUrl":source,"externalId":"seller_"+ident[:32],
            "platform":platform,"metadata":{"source":"seller-page-metadata","sellerVideo":True,"sellerVerified":False,"productId":product_id,"productTitle":title,"productUrl":source,"mediaUrl":u,"evidence":evidence,"captureMode":origin,"duration":duration,"license":None,"downloadable":True,"thumbnail":None}})
        seen[u]=result[-1]
        if len(result)>=20:break
    return {"platform":platform,"productUrl":source,"productId":product_id,"title":title,"candidates":result,"unavailableReferences":unavailable}
def wildcard_disallowed(lines, url):
    groups=[];agents=[];rules=[];seen_rule=False
    for line in lines:
        line=line.split("#",1)[0].strip()
        if ":" not in line:continue
        key,val=(x.strip() for x in line.split(":",1));key=key.lower()
        if key=="user-agent":
            if seen_rule:
                groups.append((agents,rules));agents=[];rules=[];seen_rule=False
            agents.append(val.lower())
        elif key in ("allow","disallow") and agents:
            seen_rule=True
            if val:rules.append((key,val))
    if agents:groups.append((agents,rules))
    token=UA.split("/")[0].lower()
    candidates=[(max((len(a) for a in ag if a!="*" and a in token),default=0),rule) for ag,rule in groups if any(a=="*" or a in token for a in ag)]
    if not candidates:return False
    highest=max(x[0] for x in candidates)
    target=urlsplit(url);path=target.path+("?" + target.query if target.query else "")
    matches=[]
    for priority,rule in candidates:
        if priority!=highest:continue
        for kind,pattern in rule:
            end=pattern.endswith("$");raw=pattern[:-1] if end else pattern
            expr="^"+re.escape(raw).replace(r"\*",".*")+("$" if end else "")
            if re.search(expr,path):matches.append((len(raw.replace("*","")),kind=="allow"))
    return bool(matches and not max(matches)[1])
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
class PublicTransport:
    """Bounded public request; no cookies, credentials, proxy rotation or redirect chasing."""
    def __init__(self):
        self.opener=build_opener(ProxyHandler({}),NoRedirect())
        self.robots={};self.last_request={};self.lock=threading.RLock()
    def open(self,url,allowed,accept):
        p,host=parsed_url(url)
        if not allowed(host):raise ProviderError("blocked","허용된 플랫폼 주소가 아닙니다.")
        try:
            ips=socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)
            if not ips or any(not ipaddress.ip_address(x[4][0]).is_global for x in ips):
                raise ProviderError("blocked","공개 네트워크 주소만 사용할 수 있습니다.")
            with self.lock:
                delay=2.0-(time.monotonic()-self.last_request.get(host,0))
                if delay>0:time.sleep(delay)
                self.last_request[host]=time.monotonic()
            return self.opener.open(Request(url,headers={"User-Agent":UA,"Accept":accept,"Accept-Encoding":"identity"},method="GET"),timeout=12)
        except HTTPError as e:
            code=e.code;e.close()
            if code in (401,403,429) or 300<=code<400:raise ProviderError("blocked","페이지 접근 제한 또는 이동이 필요합니다 (HTTP "+str(code)+"). 자동 요청을 중단했습니다.") from None
            if code==404:raise ProviderError("not_found","페이지를 찾을 수 없습니다 (HTTP 404).") from None
            raise ProviderError("error","공개 서버 응답 오류 (HTTP "+str(code)+").") from None
        except (OSError,URLError,TimeoutError):raise ProviderError("error","공개 페이지 연결 실패 또는 시간 초과.") from None
    def check_robots(self,url,allowed):
        p,host=parsed_url(url);key="https://"+host
        with self.lock:
            cached=self.robots.get(key)
            if cached and time.monotonic()-cached[0]<3600:rp,lines=cached[1],cached[2]
            else:
                rp=RobotFileParser();rp.set_url(key+"/robots.txt")
                try:
                    with self.open(key+"/robots.txt",allowed,"text/plain") as r:
                        content=r.read(256*1024+1)
                        if len(content)>256*1024 or "text/html" in r.headers.get("Content-Type","").lower():raise ProviderError("blocked","자동 수집 허용 규칙을 확인할 수 없습니다.")
                    lines=content.decode("utf-8","replace").splitlines();rp.parse(lines)
                except ProviderError as e:
                    if e.state=="not_found":lines=[];rp.parse(lines)
                    else:raise ProviderError("blocked" if e.state=="blocked" else "error","자동 수집 허용 규칙을 확인하지 못해 요청을 중단했습니다.") from None
                self.robots[key]=(time.monotonic(),rp,lines)
            if not rp.can_fetch(UA,url) or wildcard_disallowed(lines,url):raise ProviderError("blocked","사이트의 자동 접근 규칙(robots.txt)이 이 주소의 수집을 허용하지 않습니다.")
    def fetch_page(self,url):
        platform,url,_=product_url(url);allowed=lambda h:h in PAGE_HOSTS[platform]
        self.check_robots(url,allowed)
        with self.open(url,allowed,"text/html,application/xhtml+xml") as r:
            ctype=r.headers.get("Content-Type","").lower()
            if not ("text/html" in ctype or "application/xhtml" in ctype):raise ProviderError("error","상품 HTML 응답이 아닙니다.")
            raw=r.read(PAGE_LIMIT+1)
            if len(raw)>PAGE_LIMIT:raise ProviderError("error","상품 페이지가 4MB를 넘습니다.")
            charset=r.headers.get_content_charset() or "utf-8"
            try:return raw.decode(charset,"replace")
            except LookupError:return raw.decode("utf-8","replace")
    def download(self,url,platform,dest,progress):
        if media_url(url,url,platform)!=url:raise ProviderError("blocked","공개 직접 영상 파일 주소가 아닙니다.")
        allowed=lambda h:trusted_suffix(h,MEDIA_DOMAINS[platform])
        self.check_robots(url,allowed)
        with self.open(url,allowed,"video/mp4,video/webm,video/quicktime,application/octet-stream") as r:
            mime=r.headers.get("Content-Type","").split(";")[0].strip().lower()
            if not (mime.startswith("video/") or mime=="application/octet-stream"):raise ProviderError("error","직접 영상 파일 응답이 아닙니다.")
            try:total=int(r.headers.get("Content-Length","0"))
            except ValueError:total=0
            if total<0 or total>MEDIA_LIMIT:raise ProviderError("error","영상 파일이 200MB를 넘습니다.")
            size=0;start=time.monotonic()
            with dest.open("wb") as f:
                while True:
                    if time.monotonic()-start>180:raise ProviderError("error","영상 다운로드 시간 초과")
                    chunk=r.read(256*1024)
                    if not chunk:break
                    size+=len(chunk)
                    if size>MEDIA_LIMIT:raise ProviderError("error","영상 파일이 200MB를 넘습니다.")
                    f.write(chunk);progress(size,total)
            if not size or (total and size!=total):raise ProviderError("error","영상 파일 전송이 완료되지 않았습니다.")
            return size
