"""Search user-visible pages in the app's dedicated browser profile."""
import json
import os
import queue
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from pathlib import Path
from urllib.parse import urlsplit

from .public_search import normalize_link
from .providers import PLATFORMS as SITES, PUBLIC_SEARCH_PLATFORMS, ProviderError
from .reference_page import COUPANG_HOSTS, detail_url, product_reference
from .seller_pages import parsed_url
import re

STATES={"network":"사이트에 연결하지 못했습니다. 이 PC의 네트워크 접근 상태를 확인하세요.",
        "waiting":"브라우저에서 검색 화면이 준비되기를 기다립니다.",
        "login":"로그인 화면이 확인됐습니다. 검색 브라우저에서 로그인한 후 검색 결과로 돌아오세요.",
        "restricted":"로그인 또는 확인 화면이 표시됩니다. 검색 브라우저에서 직접 확인하세요.",
        "opening":"플랫폼 검색 페이지 이동 요청","reading":"화면에 표시되는 결과를 확인 중입니다.",
        "login_timeout":"로그인 또는 검색 화면 복귀를 기다리다 시간이 지났습니다.",
        "closed":"검색 탭이 닫혔습니다.","empty":"대기 시간 안에 검색 결과 링크를 찾지 못했습니다.",
        "failed":"검색 브라우저를 열거나 결과를 읽지 못했습니다. Google Chrome 설치 상태를 확인하세요.",
        "interrupted":"검색을 종료했습니다."}
RUNTIME_ERRORS={
    "node_missing":"검색용 Node 실행 파일을 찾지 못했습니다. 포터블 실행본 또는 Node 설치를 확인하세요.",
    "node_start":"검색용 Node를 실행하지 못했습니다. 실행 파일과 권한을 확인하세요.",
    "playwright_missing":"검색용 Playwright를 불러오지 못했습니다. 포터블 구성 또는 의존성 설치를 확인하세요.",
    "chrome_missing":"Google Chrome 실행 파일을 찾지 못했습니다. Chrome을 설치한 뒤 다시 시도하세요.",
    "profile_busy":"검색 전용 프로필이 사용 중입니다. 다른 Isom Studio 검색 창을 닫고 재시도하세요.",
    "browser_start":"검색용 Google Chrome을 시작하지 못했습니다. 설정에서 검색 브라우저를 확인하세요.",
    "browser_timeout":"검색 브라우저 점검 시간이 초과됐습니다.",
    "worker_failed":"검색 워커가 응답을 보내지 못했습니다. 설정에서 검색 브라우저를 점검하세요.",
    "reference_redirect":"원본 링크가 지원되는 상세 페이지로 이동하지 않았습니다.",
    "reference_network":"원본 페이지에 연결하지 못했습니다.",
    "reference_login":"열린 브라우저에서 로그인 또는 접근 확인을 완료해 주세요.",
    "reference_title":"원본 화면에서 상품명을 확인하지 못했습니다.",
    "reference_closed":"원본 탭이 닫혔습니다.",
    "datalab_unavailable":"네이버 데이터랩에서 선택한 분야와 기간의 순위를 읽지 못했습니다.",
    "itemscout_unavailable":"아이템스카우트 공개 트렌드를 읽지 못했습니다.",
    "itemscout_search_failed":"아이템스카우트 검색을 완료하지 못했습니다. 열린 검색 창을 확인하세요.",
    "login_open_failed":"플랫폼 페이지를 열지 못했습니다. 검색 브라우저에서 페이지를 확인하거나 다시 시도하세요.",
    "chrome_open_failed":"Google Chrome을 열지 못했습니다. Chrome을 실행할 수 있는지 확인하세요.",
    "download_closed":"원본 탭이 닫혔습니다. 다시 시도하거나 내 파일을 연결하세요.",
    "download_format":"지원되는 영상 형식이 아닙니다.",
    "download_timeout":"원본 사이트의 다운로드 동작을 확인하지 못했습니다. 파일을 직접 연결할 수 있습니다.",
    "download_failed":"원본 영상을 저장하지 못했습니다. 열린 사이트 또는 파일 형식을 확인하세요.",
}


class BrowserFailure(ValueError):
    def __init__(self,code):
        self.code=code if code in RUNTIME_ERRORS else "worker_failed"
        super().__init__(RUNTIME_ERRORS[self.code])


def thumbnail(platform,row,ident):
    if platform=="유튜브":return f"https://i.ytimg.com/vi/{ident}/mqdefault.jpg"
    hosts={"타오바오":("alicdn.com",),"샤오홍슈":("xhscdn.com",),"더우인":("douyinpic.com","byteimg.com"),
           "틱톡":("tiktokcdn.com","tiktokcdn-us.com"),"인스타":("cdninstagram.com","fbcdn.net")}
    try:
        raw=row.get("thumbnail","")
        url=urlsplit(raw)
        if (len(raw)<2048 and url.scheme=="https" and url.hostname and not url.username and not url.password
            and not url.port and not url.query and not url.fragment
            and any(url.hostname==h or url.hostname.endswith("."+h) for h in hosts.get(platform,()))):
            return raw
    except (TypeError,ValueError):pass
    return None


class BrowserSearch:
    def __init__(self,root,data,collector):
        self.root,self.data,self.collector=root,data,collector
        self.worker=root/"tools/browser-search.mjs"
        self.lock=threading.RLock()
        self.active=None
        self.session_lock=threading.RLock()
        self.session=None
        self.startup=None
        self.responses={}

    @property
    def shared(self):
        return self.worker==self.root/"tools/browser-search.mjs"

    def _read_session(self,worker,startup):
        try:
            for raw in worker.stdout:
                try:event=json.loads(raw)
                except ValueError:continue
                with self.session_lock:
                    if "id" not in event:
                        if not startup["signal"].is_set():
                            startup["error"]=event.get("error") or (None if event.get("ready") is True else "worker_failed")
                            startup["signal"].set()
                        continue
                    inbox=self.responses.get(event["id"])
                if inbox:inbox.put(event)
        finally:
            with self.session_lock:
                if not startup["signal"].is_set():
                    startup["error"]="worker_failed"
                    startup["signal"].set()
                if self.session is worker:
                    self.session=None
                    for inbox in self.responses.values():inbox.put({"error":"worker_failed","done":True})
            worker.stdout.close()
            if not worker.stdin.closed:worker.stdin.close()
            worker.wait()

    def _messages(self,payload,timeout=200,command_id=None):
        key=command_id or uuid.uuid4().hex
        inbox=queue.Queue()
        with self.session_lock:
            if not self.session or self.session.poll() is not None:
                profile=Path(tempfile.mkdtemp(prefix="isom-browser-session-"))
                try:self.session=self._launch({"shared":True},profile)
                except Exception:
                    profile.rmdir()
                    raise
                self.startup={"signal":threading.Event(),"error":None}
                threading.Thread(target=self._read_session,args=(self.session,self.startup),daemon=True).start()
            worker,startup=self.session,self.startup
        if not startup["signal"].wait(25):
            with self.session_lock:
                if self.session is worker:
                    self.session=None
                    worker.stdin.close()
            raise BrowserFailure("browser_timeout")
        if startup["error"]:raise BrowserFailure(startup["error"])
        with self.session_lock:
            if self.session is not worker:raise BrowserFailure("worker_failed")
            self.responses[key]=inbox
            try:
                worker.stdin.write((json.dumps({"id":key,**payload})+"\n").encode())
                worker.stdin.flush()
            except OSError:
                self.responses.pop(key,None)
                raise BrowserFailure("worker_failed") from None
        try:
            until=time.monotonic()+timeout
            while True:
                try:event=inbox.get(timeout=max(.01,until-time.monotonic()))
                except queue.Empty:raise BrowserFailure("browser_timeout") from None
                if event.get("error"):raise BrowserFailure(event["error"])
                yield event
                if event.get("done"):return
        finally:
            with self.session_lock:self.responses.pop(key,None)

    def platforms(self):
        with self.session_lock:
            session=self.session
        states=next(self._messages({"action":"platforms"},25))["states"] if session else {name:"signed_out" for name in SITES}
        return {**states,"유튜브":"external"}

    def platform_action(self,name,action):
        if name not in SITES or action not in ("login","logout","check"):
            raise ValueError("지원하는 플랫폼과 연결 동작을 선택하세요.")
        if name=="유튜브":
            if action=="logout":raise ValueError("유튜브 계정은 Chrome의 프로필 메뉴에서 로그아웃하세요.")
            self._open_youtube_chrome(action)
            return {"state":"external"}
        with self.lock:
            if action=="logout" and self.active:
                raise ValueError("검색이 끝난 뒤 플랫폼에서 로그아웃하세요.")
        return next(self._messages({"action":action,"platform":name},25))

    def _open_youtube_chrome(self,action):
        url="https://www.youtube.com/signin?next=%2F" if action=="login" else "https://www.youtube.com/"
        override=os.environ.get("ISOM_BROWSER_EXE")
        folders=(os.environ.get(key) for key in ("PROGRAMFILES","PROGRAMFILES(X86)","LOCALAPPDATA"))
        candidates=[Path(override)] if override else []
        candidates.extend(Path(folder)/"Google/Chrome/Application/chrome.exe" for folder in folders if folder)
        chrome=next((file for file in candidates if file.name.lower()=="chrome.exe" and file.is_file()),None)
        if chrome is None:raise BrowserFailure("chrome_missing")
        try:
            # Open Chrome with its normal profile and let the user complete Google's sign-in.
            subprocess.Popen([str(chrome.resolve()),"--new-window",url],cwd=self.root,
                             stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        except OSError:raise BrowserFailure("chrome_open_failed") from None

    def start(self,pid,body,*,query_language=None):
        sources=body.get("sources")
        if not isinstance(sources,list) or not sources or any(p not in SITES for p in sources):
            raise ValueError("검색할 사이트를 선택하세요.")
        with self.lock:
            if self.active:
                raise ValueError("검색 브라우저가 사용 중입니다. 진행 중인 검색을 마치거나 종료하세요.")
            session=self.collector.start(pid,{**body,"browser":True,"force":True},query_language=query_language)
            browser_sites=[row for row in session["sources"] if row["mode"]=="browser"]
            if browser_sites:self._begin(session,browser_sites)
            return session

    def _begin(self,session,sites):
        self.active={"sid":session["id"],"pid":session["project_id"],"process":None,"stop":False,"retry":[],"command":uuid.uuid4().hex,"finished":threading.Event()}
        threading.Thread(target=self._run,args=(session,sites),daemon=True).start()

    def retry(self,pid,sid,name):
        with self.lock:
            session=self.collector.latest(pid)
            if not session or session["id"]!=sid:
                raise ValueError("현재 편의 최근 검색 결과에서 다시 시도하세요.")
            row=next((r for r in session["sources"] if r["platform"]==name and r["mode"]=="browser"),None)
            if not row or name not in SITES or row["state"] not in ("network","closed","failed","interrupted","empty","login_timeout"):
                raise ValueError("검색이 중단됐거나 결과가 없는 사이트를 선택하세요.")
            if self.active and (self.active["sid"]!=sid or self.active["stop"]):
                raise ValueError("사용 중인 검색 브라우저가 닫힌 뒤 다시 시도하세요.")
            self.collector.save_status(sid,name,"retry_queued" if self.active else "queued",error=None)
            if self.active:
                self.active["retry"].append(row)
            else:
                self._begin(session,[row])
            return self.collector.get(sid)

    def stop(self,pid,sid):
        with self.lock:
            if self.active and (self.active["pid"],self.active["sid"])==(pid,sid):
                self.active["stop"]=True
                process=self.active["process"]
                if self.shared and self.session:
                    target=self.active["command"]
                    threading.Thread(target=self._stop_tabs,args=(target,),daemon=True).start()
                if process and not process.stdin.closed:
                    process.stdin.close()
        return {"ok":True}

    def _stop_tabs(self,target):
        try:next(self._messages({"action":"stop","target":target},25))
        except BrowserFailure:pass

    def wait_for_close(self,pid,sid,timeout):
        with self.lock:
            active=self.active
            if not active or (active["pid"],active["sid"])!=(pid,sid):return True
        return active["finished"].wait(timeout)

    def _node(self):
        override=os.environ.get("ISOM_NODE")
        if override:
            node=shutil.which(override) or (override if Path(override).is_file() else None)
            if not node:raise BrowserFailure("node_missing")
            return node
        embedded=self.root/"sidecar/vendor/browser/node.exe"
        primary=Path(os.environ.get("USERPROFILE") or Path.home())/".cache/codex-runtimes/codex-primary-runtime/dependencies/node/bin/node.exe"
        node=(str(embedded) if embedded.is_file() else shutil.which("node")) or (str(primary) if primary.is_file() else None)
        if not node:raise BrowserFailure("node_missing")
        return node

    def _launch(self,request,profile=None):
        exe=self._node()
        profile=profile or self.data/"search-browser"
        env={k:v for k,v in os.environ.items() if k.upper() in {
            "USERPROFILE","LOCALAPPDATA","APPDATA","PROGRAMFILES","PROGRAMFILES(X86)","SYSTEMROOT",
            "WINDIR","TEMP","TMP","PATH","COMSPEC","SYSTEMDRIVE","ISOM_BROWSER_EXE","ISOM_PLAYWRIGHT_DIR","HOME"}}
        try:
            return subprocess.Popen([exe,str(self.worker),json.dumps({"profile":str(profile),**request})],
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,env=env,
                creationflags=subprocess.CREATE_NO_WINDOW if os.name=="nt" else 0)
        except OSError:
            raise BrowserFailure("node_start") from None

    def _isolated_request(self,args,timeout):
        with tempfile.TemporaryDirectory(prefix="isom-browser-check-") as folder:
            with self._launch(args,Path(folder)) as worker:
                try:out,_=worker.communicate(timeout=timeout)
                except subprocess.TimeoutExpired:
                    worker.kill();worker.communicate()
                    raise BrowserFailure("browser_timeout") from None
                result=json.loads(out) if out else {}
                if result.get("error"):raise BrowserFailure(result["error"])
                return result

    def diagnose(self):
        try:
            result=self._isolated_request({"diagnose":True},17)
            if result.get("ready") is not True:raise BrowserFailure("worker_failed")
            return {"ready":True,"code":"ready","message":"Node · Playwright · Google Chrome · 테스트 페이지 정상"}
        except BrowserFailure as exc:
            return {"ready":False,"code":exc.code,"message":str(exc)}
        except (OSError,ValueError):
            return {"ready":False,"code":"worker_failed","message":RUNTIME_ERRORS["worker_failed"]}

    def datalab_rank(self,category,period):
        return self._isolated_request({"datalab":{"category":category,"period":period}},40)

    def itemscout_trends(self):
        return self._isolated_request({"itemscoutTrends":True},38)

    def itemscout_search(self,keyword):
        if not isinstance(keyword,str) or not 0<len(keyword.strip())<=100 or any(ord(char)<32 for char in keyword):
            raise ValueError("아이템스카우트에 검색할 키워드를 100자 이내로 입력하세요.")
        return next(self._messages({"action":"itemscout-search","keyword":keyword.strip()},45))

    def reference(self,value):
        parsed,host=parsed_url(value)
        shortened=(host=="link.coupang.com" and re.fullmatch(r"/a/[A-Za-z0-9]+/?",parsed.path))
        supported=shortened or any(normalize_link(name,value,allow_short=True) for name in SITES)
        if not supported:
            href,kind=detail_url(value)
            if urlsplit(href).hostname!="www.coupang.com":raise ValueError("상품명을 입력하세요.")
        result=self._interactive({"reference":value},80)
        title=result.get("title")
        if not isinstance(title,str) or not title.strip():raise ValueError("원본 화면에서 제품명을 확인하지 못했습니다.")
        address,kind=detail_url(result.get("url") or value)
        _,final_host=parsed_url(address)
        if (shortened or host in COUPANG_HOSTS) and (final_host not in COUPANG_HOSTS or kind!="product"):
            raise BrowserFailure("reference_redirect")
        return product_reference(address,kind,result,"browser")

    def download(self,pid,item,target):
        if self.shared:
            link=normalize_link(item["platform"],item["url"])
            if not link:raise ValueError("지원하는 사이트의 상세 영상 링크를 선택하세요.")
            result=self._interactive({"download":link[0],"target":str(target)},140)
            ext=result.get("ext")
            if ext not in (".mp4",".mov",".webm",".mkv"):raise ValueError("원본 파일을 받지 못했습니다.")
            return target.with_suffix(ext)
        with self.lock:
            running=self.active
            if running and running["pid"]==pid:
                self.stop(pid,running["sid"])
        if running and running["pid"]==pid:
            deadline=time.monotonic()+12
            while time.monotonic()<deadline:
                with self.lock:
                    if self.active is not running:break
                time.sleep(.1)
        link=normalize_link(item["platform"],item["url"])
        if not link:raise ValueError("지원하는 사이트의 상세 영상 링크를 선택하세요.")
        result=self._interactive({"download":link[0],"target":str(target)},140)
        ext=result.get("ext")
        if ext not in (".mp4",".mov",".webm",".mkv"):
            raise ValueError("원본 파일을 받지 못했습니다. 사이트의 다운로드 기능을 사용하거나 보유 파일을 연결하세요.")
        return target.with_suffix(ext)

    def _interactive(self,args,timeout):
        if self.shared:return next(self._messages(args,timeout))
        with self.lock:
            if self.active:raise ValueError("실행 중인 브라우저 검색을 종료한 뒤 다시 시도하세요.")
            self.active={"sid":None,"pid":None,"stop":False,"process":None}
        try:
            with self._launch(args) as worker:
                try:out,_=worker.communicate(timeout=timeout)
                except subprocess.TimeoutExpired:
                    worker.kill();worker.communicate();raise ValueError("원본 확인 시간이 지났습니다.")
            result=json.loads(out) if out else {}
            if result.get("error"):raise BrowserFailure(result["error"])
            if worker.returncode and not result:raise BrowserFailure("worker_failed")
            return result
        finally:
            with self.lock:self.active=None

    def _run(self,session,requested):
        sid,pid=session["id"],session["project_id"]
        sites=[{k:row[k] for k in ("platform","query","searchUrl")} for row in requested]
        pending={s["platform"]:s["query"] for s in sites}
        process=None
        error=None
        try:
            with self.lock:
                if self.active["stop"]:return
                for name in pending:
                    self.collector.save_status(sid,name,"browser_starting",detail="전용 검색 브라우저 실행 요청")
                if self.shared:
                    events=self._messages({"sites":sites},205,self.active["command"])
                else:
                    process=self._launch({"sites":sites})
                    self.active["process"]=process
                    events=(json.loads(raw) for raw in process.stdout)
            for event in events:
                if event.get("error") and not event.get("platform"):
                    raise BrowserFailure(event["error"])
                name,state=event.get("platform"),event.get("state")
                if name not in pending:continue
                if self.active["stop"]:continue
                if state=="ok":
                    rows=[]
                    for row in event.get("rows",[])[:30]:
                        link=normalize_link(name,row.get("url"))
                        if link:
                            raw=row.get("shortFormUrl")
                            short_form=normalize_link(name,raw) if isinstance(raw,str) else None
                            rows.append({"url":link[0],"external_id":link[1],"short":False,"thumbnail":thumbnail(name,row,link[1]),
                                         "shortFormUrl":raw if short_form and short_form[0]==link[0] else None,
                                         "title":" ".join(str(row.get("title") or link[2]).split())[:160]})
                    ids=self.collector.save_public_items(pid,name,rows,"browser-search",pending[name],sid)
                    observed=len(event.get("rows",[])[:30])
                    self.collector.save_status(sid,name,"ok" if ids else "empty",len(set(ids)),observed=observed,
                                               detail="플랫폼 링크 검증 및 중복 제외")
                    pending.pop(name)
                elif state in STATES:
                    terminal=state in ("closed","empty","failed","network","login_timeout")
                    observed=event.get("observed")
                    if type(observed) is not int or not 0<=observed<=30:observed=None
                    self.collector.save_status(sid,name,state,error=STATES[state] if terminal else None,
                                               detail=STATES[state],observed=observed)
                    if terminal:pending.pop(name)
            if process:process.wait(timeout=10)
        except BrowserFailure as exc:
            error=f"{exc} ({exc.code})"
        except (OSError,ValueError,subprocess.SubprocessError):
            pass
        finally:
            if process:
                if not process.stdin.closed:process.stdin.close()
                if process.poll() is None:
                    try:process.wait(timeout=8)
                    except subprocess.TimeoutExpired:process.kill();process.wait()
                process.stdout.close()
            with self.lock:
                fallback=bool(error and self.shared and not self.active["stop"])
            if fallback:
                for name,query in list(pending.items()):
                    if name not in PUBLIC_SEARCH_PLATFORMS:continue
                    try:
                        rows=self.collector.public.search(name,query)
                        ids=self.collector.save_public_items(pid,name,rows,"public-search",query,sid)
                        if ids:
                            self.collector.save_status(sid,name,"ok",len(set(ids)),detail="브라우저 오류 후 공개 검색 결과 저장")
                            pending.pop(name)
                    except (OSError,ValueError,ProviderError):pass
            with self.lock:
                stopped=self.active["stop"]
                retries=self.active["retry"]
                state="interrupted" if stopped else "failed"
                try:
                    for name in pending:self.collector.save_status(sid,name,state,error=error if error and not stopped else STATES[state])
                    if stopped:
                        for row in retries:self.collector.save_status(sid,row["platform"],state,error=STATES[state])
                finally:
                    self.active["finished"].set()
                    self.active=None
                if retries and not stopped:self._begin(session,retries)
