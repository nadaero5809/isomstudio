"""Isom Studio first local vertical slice; API/domain separated for ASGI migration."""
import base64, os, sys, sqlite3, json, uuid, hashlib, time, re, threading, subprocess, shutil, hmac, secrets, tempfile
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlsplit, unquote, parse_qs
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from http.cookies import SimpleCookie, CookieError
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
from collect.providers import canonical_url,capabilities
from collect.aliexpress_affiliate import AliExpressAffiliate
from collect.aliexpress_image import AliExpressImageSearch
from collect.coupang_partners import CoupangPartners
from collect.reference_page import ReferencePages
from collect.seller_pages import parsed_url
from collect.public_search import normalize_link
from collect.service import Collector
from collect import commons_video, naver_datalab, providers, video_download, youtube_publish
from core import famous, rank_edit, shorts_music, subtitle_scan, local_storage, publication
from core.credential_store import ApiKeyStore
from core.typecast_tts import Typecast
from core.shorts_schedule import random_time
from collect.browser_search import BrowserSearch
from collect.seller_catalog import SellerCatalog
from collect.seller_service import SellerCollector
from core.migrations import migrate
from core.events import BUS
from ai import text_provider, montage
from ai.video_reference import identify_from_video
ROOT=Path(__file__).resolve().parents[2]
DATA=local_storage.data_root(ROOT).resolve()
API_KEYS=ApiKeyStore()
TYPECAST=Typecast(API_KEYS)
DIST=ROOT/"apps/web/dist"
FFMPEG=os.environ.get("ISOM_FFMPEG","ffmpeg")
FFPROBE=os.environ.get("ISOM_FFPROBE","ffprobe")
TOKEN=os.environ.get("SIDECAR_TOKEN")
WEB_SESSION=secrets.token_hex(32)
WEB_ROUTE=secrets.token_hex(16)
WEB_API_PREFIX='/isom-'+WEB_ROUTE+'/api'
LOCK=threading.RLock()
DATA_WRITE_LOCK=threading.Lock()
DATA_WRITERS=0
DATA_MOVE={"state":"idle","progress":0}
DATA_MOVE_CANCEL=threading.Event()
VIDEO_REFERENCE_LOCK=threading.Lock()
REFERENCE_RUNNING=set()
RANK_FRAME_LOCK=threading.BoundedSemaphore(2)
POOL=ThreadPoolExecutor(max_workers=1)
FAMOUS_POOL=ThreadPoolExecutor(max_workers=1)
DOWNLOAD_POOL=ThreadPoolExecutor(max_workers=2)
METADATA_POOL=ThreadPoolExecutor(max_workers=1)
SOURCE_LOCKS=[threading.Lock() for _ in range(64)]
FAMOUS_CANCEL={}
STATIC_MIME={".html":"text/html; charset=utf-8",".js":"text/javascript; charset=utf-8",".css":"text/css; charset=utf-8",".json":"application/json; charset=utf-8",".svg":"image/svg+xml",".png":"image/png",".jpg":"image/jpeg",".jpeg":"image/jpeg",".webp":"image/webp",".gif":"image/gif",".mp4":"video/mp4",".mov":"video/quicktime",".webm":"video/webm",".mkv":"video/x-matroska",".wav":"audio/wav",".mp3":"audio/mpeg",".ico":"image/x-icon",".woff2":"font/woff2"}
STATES={"ST1":"원본 모으기","ST2":"전처리","ST3":"대본·음성","ST4":"자동 편집","ST5":"완성","ST6":"썸네일·제목·문구","ST7":"끝","DONE":"끝"}
def now(): return datetime.now(timezone.utc).isoformat()
def uid(prefix): return prefix+"_"+uuid.uuid4().hex[:12]
def digest(x): return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()).hexdigest()
def atomic(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+".tmp")
    with tmp.open("w",encoding="utf-8") as f:
        json.dump(data,f,ensure_ascii=False,indent=2); f.flush(); os.fsync(f.fileno())
    if path.exists(): shutil.copy2(path,path.with_suffix(path.suffix+".bak"))
    for attempt in range(8):
        try:
            os.replace(tmp,path)
            break
        except PermissionError as error:
            if os.name!="nt" or attempt==7 or error.winerror not in (5,32,33):raise
            time.sleep(.025*(attempt+1))
def read(path,default=None):
    if not path.exists(): return default
    try: return json.loads(path.read_text(encoding="utf-8"))
    except (ValueError,OSError):
        backup=path.with_suffix(path.suffix+".bak")
        if backup.exists(): return json.loads(backup.read_text(encoding="utf-8"))
        raise
@contextmanager
def db():
    c=sqlite3.connect(DATA/"app.db",timeout=20);c.row_factory=sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    try:
        yield c; c.commit()
    except: c.rollback();raise
    finally:c.close()
def init():
    DATA.mkdir(parents=True,exist_ok=True);(DATA/"projects").mkdir(exist_ok=True)
    text_provider.restore_keys(API_KEYS)
    providers.restore_youtube_key(API_KEYS)
    TYPECAST.restore()
    if (DATA/"app.db").is_file():
        with db() as old:
            if old.execute("PRAGMA user_version").fetchone()[0]<2:
                backup=DATA/"backups";backup.mkdir(exist_ok=True)
                target=sqlite3.connect(backup/("app-v1-"+datetime.now().strftime("%Y%m%d-%H%M%S")+".db"))
                try:old.backup(target)
                finally:target.close()
    with db() as c:
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript("""
        CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY,project_no INTEGER UNIQUE NOT NULL,title TEXT NOT NULL, product_url TEXT DEFAULT '',created_at TEXT,updated_at TEXT,finished_at TEXT,sample INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS source_items(id TEXT PRIMARY KEY,project_id TEXT NOT NULL REFERENCES projects(id),platform TEXT,title TEXT,url TEXT,local_path TEXT,kind TEXT,origin TEXT,created_at TEXT);
        CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,project_id TEXT,kind TEXT,status TEXT,progress REAL,payload_hash TEXT,error TEXT,created_at TEXT,updated_at TEXT,output TEXT);
        CREATE TABLE IF NOT EXISTS renders(id TEXT PRIMARY KEY,project_id TEXT,kind TEXT,timeline_hash TEXT,path TEXT,created_at TEXT);
        CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT);
        CREATE TABLE IF NOT EXISTS item_uses(source_item_id TEXT,project_id TEXT,stage TEXT,PRIMARY KEY(source_item_id,project_id));
        CREATE TABLE IF NOT EXISTS selections(project_id TEXT PRIMARY KEY,items_json TEXT);
        """)
        migrate(c)
        for row in c.execute("SELECT id,url FROM source_items WHERE url IS NOT NULL AND url<>'' AND url_norm IS NULL").fetchall():
            try: c.execute("UPDATE source_items SET url_norm=? WHERE id=?",(canonical_url(row["url"]),row["id"]))
            except ValueError:pass
        c.execute("INSERT OR IGNORE INTO products(project_id,title,source_url,queries_json,updated_at) SELECT id,title,product_url,'{}',updated_at FROM projects")
        empty=c.execute("SELECT COUNT(*) FROM projects").fetchone()[0]==0
    if empty: seed()
    text_provider.CLI_OVERRIDE=setting("codex-path","")
    threading.Thread(target=text_provider.cli_status,daemon=True).start()
    COLLECTOR.recover()
    recover_jobs()
    for pid in (p.name for p in (DATA/"projects").glob("pj_*") if re.fullmatch(r"pj_[a-f0-9]{12}",p.name)):
        record=production_record(pid)
        if record and record.get("schedule",{}).get("state")=="uploading":
            record["schedule"].update(state="check",error="업로드 중 앱이 종료됐습니다. YouTube Studio에서 결과를 확인하세요.")
            save_production(pid,record)
        if record and record.get("state")=="preparing":
            record["state"]="error"
            save_production(pid,record)
        if record and record.get("mode")=="famous" and record["state"] in ("selecting","collecting","analyzing"):
            restart=record["state"]
            if record["state"]=="selecting":
                record["topicSelection"]={"method":"interrupted"}
                with db() as c:
                    c.execute("UPDATE projects SET title=? WHERE id=?",(record["theme"]["title"]+" TOP 4",pid))
            if restart!="analyzing" and "sites" in record:
                record.update(state="collecting",message="앱을 다시 열었습니다 · 원본 확보 이어가기")
                production_activity(pid,record,record["message"],20)
                FAMOUS_POOL.submit(acquire_famous,pid)
            else:
                record.update(state="sources",message="앱을 다시 열었습니다 · 확보한 소재 확인")
                production_activity(pid,record,record["message"],20)
                continue_famous_if_ready(pid)
    FAMOUS_POOL.submit(advance_famous_batch)

def pd(pid):
    if not re.fullmatch(r"pj_[a-f0-9]{12}",pid): raise ValueError("잘못된 편 ID")
    return DATA/"projects"/pid
def project(pid):
    with db() as c: r=c.execute("SELECT * FROM projects WHERE id=?",(pid,)).fetchone()
    if not r: raise ValueError("편을 찾을 수 없습니다")
    return dict(r)
def new_project(title,url="",sample=False):
    title=str(title).strip()[:160] or "새 편"; pid=uid("pj")
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        no=c.execute("SELECT COALESCE(MAX(project_no),0)+1 FROM projects").fetchone()[0]
        c.execute("INSERT INTO projects VALUES(?,?,?,?,?,?,NULL,?)",(pid,no,title,url,now(),now(),int(sample)))
    pd(pid).mkdir(parents=True);return project(pid)
def touch(pid,reset=True):
    with db() as c:c.execute("UPDATE projects SET updated_at=?,finished_at=CASE WHEN ? THEN NULL ELSE finished_at END WHERE id=?",(now(),int(reset),pid))
def classify(url):
    h=(urlsplit(url).hostname or "").lower()
    for key,domains in {"쿠팡":["coupang.com"],"네이버":["naver.com"],"타오바오":["taobao.com","tb.cn","tmall.com"],"알리":["aliexpress.com","aliexpress.us"],"1688":["1688.com"],"아마존":["amazon.com","amazon.co.jp"],"더우인":["douyin.com"],"샤오홍슈":["xiaohongshu.com","xhslink.com"],"유튜브":["youtube.com","youtu.be"],"틱톡":["tiktok.com"],"인스타":["instagram.com"],"빌리빌리":["bilibili.com"]}.items():
        if any(h==d or h.endswith("."+d) for d in domains):return key
    return "기타 링크"
def valid_url(s):
    if len(s)>4096:raise ValueError("링크가 너무 깁니다")
    u=urlsplit(s)
    if u.scheme not in ("http","https") or not u.hostname or u.username or u.password:raise ValueError("http/https 상품 또는 영상 링크를 입력하세요")
    return s
def item_dict(row):
    d=dict(row);d["metadata"]=json.loads(d.pop("metadata_json",None) or "{}");return d
def items(pid):
    with db() as c:
        result=[item_dict(r) for r in c.execute("SELECT * FROM source_items WHERE project_id=? ORDER BY created_at,id",(pid,))]
        for row in result:
            if not (row.get("url_norm") or row.get("sha256")):row["used_by"]=[];continue
            match=c.execute("""SELECT DISTINCT p.id,p.project_no FROM source_items other JOIN item_uses iu ON iu.source_item_id=other.id JOIN projects p ON p.id=iu.project_id
              WHERE iu.project_id<>? AND ((? IS NOT NULL AND other.url_norm=?) OR (? IS NOT NULL AND other.sha256=?)) ORDER BY p.project_no""",(pid,row.get("url_norm"),row.get("url_norm"),row.get("sha256"),row.get("sha256"))).fetchall()
            row["used_by"]=[dict(r) for r in match]
        return result
def add_item(pid,title,url="",local_path=None,kind="link",platform=None,origin="pick",sid=None,metadata=None,external_id=None,sha256=None,rights_confirmed=False):
    project(pid);sid=sid or uid("src");norm=canonical_url(url) if url else None
    seller=origin=="seller"
    if seller:
        if not external_id or not re.fullmatch(r"seller_[0-9a-f]{32}",external_id):raise ValueError("판매자 영상 후보 ID 오류")
        norm="seller:"+external_id
    with LOCK,db() as c:
        old=None
        if seller:old=c.execute("SELECT * FROM source_items WHERE project_id=? AND url_norm=?",(pid,norm)).fetchone()
        elif norm:old=c.execute("SELECT * FROM source_items WHERE project_id=? AND (url_norm=? OR url=?) AND (url_norm IS NULL OR url_norm NOT LIKE 'seller:%')",(pid,norm,url)).fetchone()
        elif sha256:old=c.execute("SELECT * FROM source_items WHERE project_id=? AND sha256=? AND (url='' OR url IS NULL)",(pid,sha256)).fetchone()
        if old:
            if metadata:
                merged={**json.loads(old["metadata_json"] or "{}"),**metadata}
                c.execute("UPDATE source_items SET metadata_json=?,external_id=COALESCE(?,external_id) WHERE id=?",(json.dumps(merged,ensure_ascii=False),external_id,old["id"]))
                c.execute("INSERT OR REPLACE INTO source_item_details(source_item_id,detail_json,expires_at,updated_at) VALUES(?,?,NULL,?)",(old["id"],json.dumps(merged,ensure_ascii=False),now()))
            sid=old["id"]
        else:
            c.execute("INSERT INTO source_items(id,project_id,platform,title,url,local_path,kind,origin,created_at,url_norm,external_id,metadata_json,rights_confirmed,sha256) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(sid,pid,platform or (classify(url) if url else "내 PC"),str(title)[:160],url,local_path,kind,origin,now(),norm,external_id,json.dumps(metadata or {},ensure_ascii=False),int(rights_confirmed or origin=="fixture"),sha256))
            if metadata:c.execute("INSERT OR REPLACE INTO source_item_details(source_item_id,detail_json,expires_at,updated_at) VALUES(?,?,NULL,?)",(sid,json.dumps(metadata,ensure_ascii=False),now()))
    touch(pid,reset=False);return next(x for x in items(pid) if x["id"]==sid)
def selection(pid):return read(pd(pid)/"selection.json",{"items":[]})
def basket_ids(pid):
    draft=read(pd(pid)/"basket.json")
    return draft if isinstance(draft,list) else [item["id"] for item in selection(pid)["items"]]

def edit_basket(pid,body):
    project(pid)
    ids=body.get("ids")
    if not isinstance(ids,list) or not 1<=len(ids)<=60 or not all(isinstance(i,str) for i in ids):
        raise ValueError("장바구니 소재를 확인하세요.")
    with LOCK:
        valid={item["id"] for item in items(pid)}
        if any(i not in valid for i in ids):raise ValueError("현재 편의 후보를 선택하세요.")
        current=[i for i in basket_ids(pid) if i in valid]
        operation=body.get("operation")
        if operation=="add":
            current=list(dict.fromkeys([*current,*ids]))
        elif operation=="remove":
            current=[i for i in current if i not in ids]
        elif operation=="earlier" and len(ids)==1:
            if ids[0] in current:
                n=current.index(ids[0])
                if n>0:current[n-1],current[n]=current[n],current[n-1]
        else:raise ValueError("지원하지 않는 장바구니 작업입니다.")
        if len(current)>60:raise ValueError("장바구니에는 최대 60개까지 담을 수 있습니다.")
        atomic(pd(pid)/"basket.json",current)
        return current
def save_selection(pid,ids):
    project(pid); lookup={x["id"]:x for x in items(pid)}
    if not ids or len(ids)>60 or len(set(ids))!=len(ids) or any(x not in lookup for x in ids):raise ValueError("소재 1~60개를 중복 없이 선택하세요")
    result={"schemaVersion":"3.0","projectId":pid,"createdAt":now(),"items":[{**lookup[i],"order":n} for n,i in enumerate(ids,1)]}
    atomic(pd(pid)/"selection.json",result)
    with db() as c:
        c.execute("INSERT OR REPLACE INTO selections VALUES(?,?)",(pid,json.dumps(result["items"],ensure_ascii=False)))
        c.execute("DELETE FROM item_uses WHERE project_id=? AND stage='selected'",(pid,))
        for i in ids:c.execute("INSERT OR IGNORE INTO item_uses VALUES(?,?,'selected')",(i,pid))
    invalidate(pid);return result
def invalidate(pid):
    # Old timelines kept as backups, but canonical becomes invalid after changed upstream parameters.
    for n in ("timeline.json","seo.json"):
        f=pd(pid)/n
        if f.exists():os.replace(f,f.with_suffix(f.suffix+".bak"))
    touch(pid)
def typecast_narration(pid,text,voice):
    root=pd(pid)
    relative="voice/typecast-"+digest([text,voice["id"],voice["model"]])[:20]+".wav"
    target=root/relative
    target.parent.mkdir(exist_ok=True)
    if target.is_file():
        return {"voicePath":relative,"voiceDuration":probe(target)}
    raw=TYPECAST.synthesize(text,voice)
    with tempfile.TemporaryDirectory(prefix="typecast-",dir=target.parent) as temporary:
        stage=Path(temporary)/"narration.wav"
        stage.write_bytes(raw)
        duration=probe(stage)
        if duration<=0:raise ValueError("타입캐스트 음성 길이를 확인하지 못했습니다.")
        os.replace(stage,target)
    return {"voicePath":relative,"voiceDuration":duration}

def local_voice(folder,text):
    if os.name!="nt":raise ValueError("Windows 음성 엔진이 필요합니다")
    folder.mkdir(exist_ok=True)
    (folder/"script.txt").write_text(text,encoding="utf-8")
    cmd="Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; $v=$s.GetInstalledVoices() | Where-Object {$_.VoiceInfo.Culture.Name -eq 'ko-KR'} | Select-Object -First 1; if(-not $v){throw 'Korean voice not installed'}; $s.SelectVoice($v.VoiceInfo.Name); $s.SetOutputToWaveFile((Join-Path (Get-Location) 'narration.wav')); $s.Speak([IO.File]::ReadAllText((Join-Path (Get-Location) 'script.txt'))); $s.Dispose()"
    voice=folder/"narration.wav"
    voice.unlink(missing_ok=True)
    powershells=list(dict.fromkeys(filter(None,(shutil.which("powershell.exe"),shutil.which("pwsh.exe")))))
    for executable in powershells:
        try:
            proc=subprocess.run([executable,"-NoProfile","-NonInteractive","-Command","$ErrorActionPreference='Stop'; "+cmd],
                                cwd=folder,capture_output=True,timeout=45,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        except (OSError,subprocess.SubprocessError):
            continue
        if proc.returncode==0 and voice.is_file() and voice.stat().st_size>44:
            return voice
    raise ValueError("한국어 Windows 음성을 사용할 수 없습니다.")

def script_save(pid,d,*,prepared_voice=None):
    project(pid);lines=[x.strip() for x in str(d.get("text","")).splitlines() if x.strip()]
    if not lines or len(lines)>40 or any(len(x)>180 for x in lines):raise ValueError("대본은 한 줄 180자 이하, 1~40줄로 입력하세요")
    mode=d.get("voiceMode","none")
    if mode not in ("none","sapi","typecast"):raise ValueError("지원하지 않는 음성 모드")
    value={"text":"\n".join(lines),"lines":lines,"voiceMode":mode,"createdAt":now(),"voicePath":None}
    if mode=="sapi":
        voice=local_voice(pd(pid)/"voice",value["text"])
        value["voicePath"]="voice/narration.wav";value["voiceDuration"]=probe(voice)
    elif mode=="typecast":
        if prepared_voice is None:
            voice=(production_record(pid) or {}).get("typecastVoice")
            if not voice:raise ValueError("이 편에 연결된 타입캐스트 음성이 없습니다.")
            prepared_voice=typecast_narration(pid,value["text"],voice)
        value.update(prepared_voice)
    atomic(pd(pid)/"script.json",value);invalidate(pid);return value
def probe(path):
    proc=subprocess.run([FFPROBE,"-v","error","-show_entries","format=duration","-of","json",str(path)],capture_output=True,timeout=15)
    if proc.returncode:raise ValueError("지원되는 미디어가 아닙니다")
    return float(json.loads(proc.stdout).get("format",{}).get("duration",0) or 0)
def probe_video(path):
    with path.open("rb") as f:header=f.read(16)
    if header.startswith(bytes.fromhex("1a45dfa3")):container="matroska"
    elif len(header)>=8 and header[4:8] in (b"ftyp",b"moov",b"mdat",b"wide",b"free"):container="mov"
    else:raise ValueError("지원하는 직접 영상 컨테이너(MP4/MOV/WEBM)가 아닙니다.")
    r=subprocess.run([FFPROBE,"-v","error","-protocol_whitelist","file,pipe","-f",container,"-show_entries","stream=codec_type,width,height,sample_aspect_ratio:stream_disposition=attached_pic:stream_tags=rotate:stream_side_data=rotation:format=duration","-of","json",str(path)],capture_output=True,timeout=30)
    if r.returncode:raise ValueError("다운로드 파일이 재생 가능한 영상이 아닙니다.")
    try:
        data=json.loads(r.stdout);v=next(x for x in data.get("streams",[]) if x.get("codec_type")=="video" and not x.get("disposition",{}).get("attached_pic"))
        duration=float(data["format"]["duration"]);w=int(v["width"]);h=int(v["height"])
        if not (0<duration<=1800 and 0<w<=8192 and 0<h<=8192):raise ValueError()
        return {"duration":duration,"width":w,"height":h,"orientation":famous.orientation(v),
                "audio":any(x.get("codec_type")=="audio" for x in data["streams"])}
    except (ValueError,TypeError,KeyError,StopIteration):raise ValueError("영상 해상도 또는 길이를 확인할 수 없습니다.") from None
def create_timeline(pid,opts,*,ranked_windows=None):
    p=project(pid);sel=selection(pid)["items"];sc=read(pd(pid)/"script.json")
    if not sel or any(not x["local_path"] or not (pd(pid)/x["local_path"]).exists() for x in sel):raise ValueError("선택한 모든 소재에 로컬 이미지/영상 파일이 필요합니다")
    if not sc:raise ValueError("먼저 대본을 저장하세요")
    secs=float(opts.get("secondsPerLine",3));secs=max(1,min(10,secs))
    lines=sc["lines"];durations=[secs]*len(lines)
    if sc.get("voiceDuration"):
        total=sc["voiceDuration"];frames=max(len(lines),round(total*30));weights=[max(1,len(x)) for x in lines];remaining=frames
        for i,w in enumerate(weights):
            count=remaining if i==len(lines)-1 else max(1,min(remaining-(len(lines)-1-i),round(frames*w/sum(weights))))
            durations[i]=count/30;remaining-=count
    def color(value,default):
        return value.upper() if isinstance(value,str) and re.fullmatch(r"#[A-Fa-f0-9]{6}",value) else default
    edit={"secondsPerLine":secs,"fontSize":max(24,min(100,int(opts.get("fontSize",54)))),"subtitleY":max(.20,min(.90,float(opts.get("subtitleY",.80)))),"outline":max(0,min(10,int(opts.get("outline",4)))),"color":color(opts.get("color"),"#FFFFFF"),"titleColor":color(opts.get("titleColor"),"#FFD400"),"title1":str(opts.get("title1","")).strip()[:60],"title2":str(opts.get("title2","")).strip()[:60],"adLabel":bool(opts.get("adLabel",False)),"fit":"contain" if opts.get("fit")=="contain" else "cover","subtitleBox":bool(opts.get("subtitleBox",False))}
    assignments=opts.get("sceneItems",[])
    if not isinstance(assignments,list):assignments=[]
    asset_by_id={x["id"]:x for x in sel}
    assets=[asset_by_id.get(assignments[i]) if i<len(assignments) and isinstance(assignments[i],str) else None
            for i in range(len(lines))]
    assets=[asset or sel[i%len(sel)] for i,asset in enumerate(assets)]
    if ranked_windows:
        durations=[window["duration"] for window in ranked_windows]
    elif (record:=production_record(pid)) and record.get("mode")=="famous":
        previous={clip["sourceId"]:clip for clip in record.get("ranked",[])}
        if all(asset["id"] in previous for asset in assets):
            ranked_windows=[previous[asset["id"]] for asset in assets]
            durations=[window["duration"] for window in ranked_windows]
    uses={}
    for asset in assets:
        if asset["kind"]=="video":
            path=asset["local_path"]
            uses[path]=uses.get(path,0)+1
    reuse={path:probe(pd(pid)/path) for path,count in uses.items() if count>1}
    occurrences={}
    current=0;video=[];text=[]
    for i,(line,dur) in enumerate(zip(lines,durations)):
        asset=assets[i]; path=asset["local_path"]; start=round(current,6);dur=round(dur,6)
        source_in=0
        if path in reuse:
            index=occurrences.get(path,0)
            source_in=round(max(0,reuse[path]-dur)*index/(uses[path]-1),6)
            occurrences[path]=index+1
        if ranked_windows:source_in=ranked_windows[i]["in"]
        keep_audio=bool(ranked_windows and ranked_windows[i]["audio"])
        video.append({"id":"v"+str(i),"kind":"video","start":start,"duration":dur,"enabled":True,"source":{"path":path,"in":source_in,"out":round(source_in+dur,6),"type":asset["kind"]},"fit":edit["fit"],"transform":{"x":.5,"y":.5},"speed":1,"filters":[],"volume":1 if keep_audio else 0,"muteOriginal":not keep_audio})
        text.append({"id":"t"+str(i),"kind":"text","start":start,"duration":dur,"enabled":True,"text":line,"style":{"font":"Malgun Gothic","fontSize":edit["fontSize"],"color":edit["color"],"outline":edit["outline"],"background":edit["subtitleBox"]},"box":{"x":.05,"y":edit["subtitleY"]-.075,"w":.9,"h":.15},"words":[]})
        current+=dur
    tracks=[{"id":"video","kind":"video","index":0,"clips":video},{"id":"subtitle","kind":"text","index":1,"clips":text}]
    if sc.get("voicePath"):tracks.append({"id":"voice","kind":"audio","index":2,"clips":[{"id":"a1","kind":"audio","start":0,"duration":round(current,6),"enabled":True,"source":{"path":sc["voicePath"]}}]})
    record=production_record(pid) if ranked_windows else None
    music=record.get("music") if record else (read(pd(pid)/"music.json") or {}).get("music")
    if music:
        tracks.append({"id":"music","kind":"audio","index":len(tracks),"clips":[
            {"id":"bgm","kind":"audio","start":0,"duration":round(current,6),"enabled":True,
             "source":{"path":music["path"]},"volume":music["volume"]}]})
    t={"schemaVersion":"3.0","id":pid,"meta":{"title":p["title"],"productName":p["title"],"productUrl":p["product_url"],"disclosure":True,"createdAt":p["created_at"],"updatedAt":now()},"canvas":{"width":1080,"height":1920,"fps":30,"background":"#101620"},"duration":round(current,6),"tracks":tracks,"markers":[],"presets":{"subtitle":"basic"},"draft":{"paramsHash":digest(opts),"stageHashes":{"D1":digest(sc),"D8":digest(video)},"manualLocks":[]},"attribution":[{"platform":x["platform"],"url":x["url"]} for x in sel if x["url"]]}
    t["meta"]["titleLines"]=[edit["title1"],edit["title2"]]
    t["meta"]["disclosure"]=edit["adLabel"]
    t["presets"]["edit"]=edit
    previous_timeline=read(pd(pid)/"timeline.json")
    if ranked_windows and len(video)==4:
        if "rankOptions" in opts:
            rank_edit.initialize(t,opts["rankOptions"])
            for clip,result in zip(video,opts.get("_captionDetections",[])):
                attach_scan(clip,result)
        elif previous_timeline and previous_timeline.get("presets",{}).get("edit",{}).get("rankLayout"):
            rank_edit.initialize(t)
            restore_caption_edits(previous_timeline,t)
    validate(t);atomic(pd(pid)/"timeline.json",t);touch(pid);return t
def validate(t):
    if t["schemaVersion"]!="3.0" or t["canvas"]!={"width":1080,"height":1920,"fps":30,"background":t["canvas"]["background"]}:raise ValueError("잘못된 타임라인")
    end=0
    for track in t["tracks"]:
        last=0
        for clip in track["clips"]:
            if clip["start"]<last-1e-5 or clip["duration"]<=0:raise ValueError("겹치는 장면 또는 잘못된 시간")
            last=clip["start"]+clip["duration"];end=max(end,last)
            if clip["kind"] in ("video","audio"):
                path=clip["source"]["path"]
                if not re.fullmatch(r"(media|voice)/[a-zA-Z0-9_.-]+",path) or ".." in path:raise ValueError("잘못된 소재 경로")
    if abs(end-t["duration"])>1e-5:raise ValueError("길이 불일치")
def seo_save(pid,d):
    project(pid);title=str(d.get("title","")).strip()[:120]
    if not title:raise ValueError("제목을 입력하세요")
    previous=read(pd(pid)/"seo.json",{})
    values=publication.fields({"title":title,"language":d.get("language",previous.get("language","ko")),
                "line1":d.get("line1",(previous.get("coverText") or [title[:45],""])[0]),
                "line2":d.get("line2",(previous.get("coverText") or ["",""])[1]),
                "description":d.get("description",previous.get("description",""))})
    seo={**previous,"title":title,"language":values["language"],"coverText":[values["line1"],values["line2"]],
         "description":values["description"],"hashtags":str(d.get("hashtags"," ".join(previous.get("hashtags",[])))).split(),
         "pinnedComment":str(d.get("pinnedComment",previous.get("pinnedComment","")))[:500],
         "disclosure":"이 게시물은 제휴 활동으로 일정액의 수수료를 제공받을 수 있습니다.","updatedAt":now()}
    if "metadataSource" in d:seo["metadataSource"]=d["metadataSource"]
    if d.get("manual"):seo["manual"]=True
    atomic(pd(pid)/"seo.json",seo);touch(pid);return seo


def setting(key,default):
    with db() as connection:row=connection.execute("SELECT value FROM settings WHERE key=?",(key,)).fetchone()
    return json.loads(row[0]) if row else default


def save_setting(key,value):
    with db() as connection:connection.execute("INSERT OR REPLACE INTO settings VALUES(?,?)",(key,json.dumps(value,ensure_ascii=False)))
    return value


def bgm_settings():
    return setting("bgm",shorts_music.DEFAULT)

NAVER_DATALAB=naver_datalab.Datalab()

def datalab_key(category,period):
    if not isinstance(category,str) or not isinstance(period,str) or category not in naver_datalab.CATEGORIES or period not in naver_datalab.PERIODS:
        raise ValueError("데이터랩 분야와 기간을 선택하세요.")
    return f"naver-ranking-{category}-{period}"

def datalab_rank(category,period):
    saved=setting(datalab_key(category,period),None)
    try:
        if category==naver_datalab.DEFAULT_CATEGORY and period=="date":
            return NAVER_DATALAB.latest()
        return naver_datalab.browser_rank(BROWSER_SEARCH.datalab_rank(category,period))
    except (providers.ProviderError,ValueError) as error:
        if not saved:raise
        return {**saved,"notice":str(error)}


def storage_status():
    return {"path":str(DATA),"free":shutil.disk_usage(DATA).free,**DATA_MOVE}


def run_data_move(target):
    def progress(value):
        if value<100 and DATA_MOVE_CANCEL.is_set():raise ValueError("폴더 이동을 취소했습니다.")
        DATA_MOVE.update(progress=value)
    try:
        path=local_storage.move_data(ROOT,DATA,target,progress)
        DATA_MOVE.update(state="restart",target=path,progress=100)
    except (OSError,ValueError,sqlite3.Error) as error:
        DATA_MOVE.update(state="failed",error=str(error) if isinstance(error,ValueError) else "데이터를 복사하지 못했습니다. 기존 저장 폴더를 사용합니다.")


def start_data_move(target):
    with LOCK,DATA_WRITE_LOCK:
        with db() as connection:active=connection.execute("SELECT 1 FROM jobs WHERE status IN ('queued','running') LIMIT 1").fetchone()
        pending=any((p.get("production") or {}).get("state") in ("queued","selecting","collecting","analyzing","preparing")
                    or ((p.get("production") or {}).get("schedule") or {}).get("state")=="uploading" for p in list_projects())
        if DATA_WRITERS!=1 or DATA_MOVE["state"] in ("moving","restart") or active or pending or BROWSER_SEARCH.active:
            raise ValueError("진행 중인 작업이 끝난 뒤 저장 폴더를 옮기세요.")
        DATA_MOVE.update(state="moving",progress=0,error="")
        DATA_MOVE_CANCEL.clear()
        threading.Thread(target=run_data_move,args=(target,),daemon=True).start()
        return storage_status()


def publication_save(pid,data):
    data=publication.fields(data)
    with LOCK:
        result=seo_save(pid,{**data,"manual":True,"metadataSource":"manual"})
        render=render_record(pid,read(pd(pid)/"timeline.json"))
        if render:publication.cover(pd(pid),render,result,digest([render["path"],result["coverText"]]))
        return result


def publication_generate(pid,provider=None,slot=1,language=None):
    project_data=project(pid)
    record=production_record(pid) or {}
    current=read(pd(pid)/"seo.json",{})
    if current.get("manual"):return current
    language=publication.fields({"language":language or record.get("publicationLanguage") or current.get("language","ko")})["language"]
    templates=setting("publication-presets",{}).get(language,{})
    captions=[entry.get("caption","") for entry in record.get("ranked",[])]
    originals=selection(pid)["items"]
    script=(read(pd(pid)/"script.json") or {}).get("text","")
    title=current.get("title") or project_data["title"]
    description="\n".join(captions) or script
    hashtags=current.get("hashtags",[])
    label="basic"
    provider=provider or record.get("provider")
    slot=record.get("slot") or slot
    if provider in ("gemini","codex"):
        try:
            result=text_provider.generate("seo",provider,slot,{"product":project_data["title"],"script":description,
                "facts":"\n".join(str(entry.get("evidence") or "") for entry in record.get("ranked",[])),
                "language":{"ko":"한국어","en":"English","ja":"Japanese","zh":"Simplified Chinese"}.get(language,"한국어")})
            title,description,hashtags=result["titles"][0],result["description"] or description,result["hashtags"]
            label="ai"
        except (ValueError,OSError,RuntimeError):pass
    if not description:description=current.get("description",project_data["title"])
    credits=[]
    for item in originals:
        if item.get("url"):
            meta=item["metadata"]
            credits.append(" · ".join(value for value in (item["title"],meta.get("author"),meta.get("license"),
                                                          meta.get("licenseUrl"),item["url"]) if value))
    text=templates.get("description") or description
    if credits:text=text[:max(0,4800-len("\n".join(credits)))]+("\n\n원본 출처\n"+"\n".join(credits))
    with LOCK:
        latest=read(pd(pid)/"seo.json",{})
        if latest.get("manual"):return latest
        if not templates.get("title"):
            with db() as connection:ids=[row[0] for row in connection.execute("SELECT id FROM projects WHERE id<>?",(pid,))]
            other=[read(pd(key)/"seo.json",{}) for key in ids]
            taken={row.get("title") for row in other if row.get("language","ko")==language}
            stem=title[:112]
            for ordinal in range(2,len(taken)+2):
                if title not in taken:break
                title=f"{stem} {ordinal}탄"
        result=seo_save(pid,{"title":templates.get("title") or title,"description":text,"language":language,
            "line1":templates.get("line1") or project_data["title"][:45],
            "line2":templates.get("line2") or (captions[-1][:45] if captions else title[:45]),
            "hashtags":" ".join(hashtags),"metadataSource":label})
        latest_record=production_record(pid)
        if latest_record:production_activity(pid,latest_record,"게시 문구·커버 저장")
        render=render_record(pid,read(pd(pid)/"timeline.json"))
        if render:publication.cover(pd(pid),render,result,digest([render["path"],result["coverText"]]))
        return result


def background_publication(pid):
    global DATA_WRITERS
    with DATA_WRITE_LOCK:
        if DATA_MOVE["state"] in ("moving","restart"):return
        DATA_WRITERS+=1
    try:publication_generate(pid)
    except (ValueError,OSError,sqlite3.Error):
        with LOCK:
            record=production_record(pid)
            if record:production_activity(pid,record,"게시 문구 또는 커버를 준비하지 못했습니다. 보관함에서 다시 생성할 수 있습니다.")
    finally:
        with DATA_WRITE_LOCK:DATA_WRITERS-=1


def preview_ticket(pid,version):
    return hmac.new(WEB_SESSION.encode(),f"{pid}/{version}".encode(),hashlib.sha256).hexdigest()
def jobrow(jid):
    with db() as c:r=c.execute("SELECT * FROM jobs WHERE id=?",(jid,)).fetchone()
    return dict(r) if r else None
def jobs(pid):
    with db() as c:return [dict(r) for r in c.execute("SELECT * FROM jobs WHERE project_id=? ORDER BY created_at DESC LIMIT 15",(pid,))]
def render_record(pid,t):
    if not t:return None
    with db() as c:r=c.execute("SELECT * FROM renders WHERE project_id=? AND timeline_hash=? ORDER BY created_at DESC LIMIT 1",(pid,digest(t))).fetchone()
    if not r or not (pd(pid)/r["path"]).is_file():return None
    result=dict(r);thumb="renders/thumb_"+result["timeline_hash"][:8]+".jpg"
    result["thumbnail"]=thumb if (pd(pid)/thumb).is_file() else None
    result["bytes"]=(pd(pid)/result["path"]).stat().st_size
    return result

def render_versions(pid):
    with db() as c:
        rows=[dict(r) for r in c.execute("SELECT * FROM renders WHERE project_id=? AND kind='final' ORDER BY created_at DESC",(pid,))]
    result={}
    for row in rows:
        if (pd(pid)/row["path"]).is_file():
            result.setdefault(row["path"],row)
    return list(result.values())

def scan_summary(result):
    return {"pending":"미검사","unavailable":"자동 감지 미실행","failed":"감지 실패","off":"끄기"}.get(
        result["status"],f"감지 영역 {len(result['boxes'])}개 · 검토 {sum(bool(box.get('review')) for box in result['boxes'])}개")

def attach_scan(clip,result):
    if result["status"]!="done":
        clip["textBlur"]["status"]=result["status"]
        return
    automatic=[]
    previous={f["id"] for f in clip["filters"] if f.get("kind")=="subtitleBlur" and f.get("origin")=="auto"}
    excluded=set(clip["textBlur"]["excluded"])
    for box in result["boxes"][:24]:
        try:
            validated=rank_edit.clean_box(box,clip,"auto")
            if box.get("review"):
                validated["review"]=box["review"]
                if validated["id"] not in previous:excluded.add(validated["id"])
            automatic.append(validated)
        except ValueError:continue
    clip["filters"]=[f for f in clip["filters"] if f.get("kind")!="subtitleBlur" or f.get("origin")!="auto"]+automatic
    clip["textBlur"]["status"]="done"
    clip["textBlur"]["excluded"]=sorted(excluded & {box["id"] for box in automatic})

def restore_caption_edits(previous,current):
    old_video,old_text=rank_edit.tracks(previous)
    video,text=rank_edit.tracks(current)
    current["presets"]["edit"]["rankLayout"]=previous["presets"]["edit"]["rankLayout"]
    for clip,row in zip(video,text):
        match=next(((v,t) for v,t in zip(old_video,old_text) if v["source"]==clip["source"] and v["id"]==clip["id"]),None)
        if match:
            old,caption=match
            clip["filters"]=old["filters"]
            clip["textBlur"]=old["textBlur"]
            if "rankPosition" in caption:row["rankPosition"]=caption["rankPosition"]
        loc=rank_edit.placement(current,row)
        row["box"].update(x=loc["x"],y=loc["y"],w=loc["width"])

def rank_edit_timeline(pid,revision=None):
    project(pid)
    record=production_record(pid) or {}
    timeline=read(pd(pid)/"timeline.json")
    if record.get("mode")!="famous" or not timeline:
        raise ValueError("편집할 바이럴 쇼츠를 선택하세요.")
    actual=digest(timeline)
    if revision is not None and actual!=revision:
        raise ValueError("이 편이 변경되었습니다. 자막·블러 편집을 다시 열어 주세요.")
    return rank_edit.initialize(timeline),actual

def rank_edit_view(pid):
    timeline,revision=rank_edit_timeline(pid)
    video,texts=rank_edit.tracks(timeline)
    current=render_record(pid,read(pd(pid)/"timeline.json"))
    return {"revision":revision,"layout":timeline["presets"]["edit"]["rankLayout"],
            "clips":[{"id":clip["id"],"start":clip["source"]["in"],"end":clip["source"]["out"],
                      "fit":clip["fit"],"rank":text["rank"],"caption":text["text"],
                      "position":rank_edit.placement(timeline,text),"filters":[f for f in clip["filters"] if f.get("kind")=="subtitleBlur"],
                      "override":bool(text.get("rankPosition")),"blur":clip["textBlur"]}
                     for clip,text in zip(video,texts)],
            "hasLatest":bool(current),"musicOptions":(production_record(pid) or {}).get("musicOptions",bgm_settings()),
            "versions":[{"id":v["id"],"createdAt":v["created_at"]} for v in render_versions(pid)]}


def project_music(pid,data=None):
    with LOCK:
        record=production_record(pid)
        prefs=record if record else read(pd(pid)/"music.json",{})
        if data is None:return prefs.get("musicOptions",bgm_settings())
        settings=shorts_music.options(data)
        timeline=read(pd(pid)/"timeline.json")
        if not timeline:raise ValueError("자동 편집 초안을 먼저 만드세요.")
        if any(row["kind"]=="render.final" and row["status"] in ("queued","running") for row in jobs(pid)):
            raise ValueError("영상 합성이 끝난 뒤 배경음악을 바꾸세요.")
        music,fallback=shorts_music.select(pd(pid),DATA/"bgm",FFPROBE,prefs.get("category"),settings,prefs.get("music"))
        shorts_music.apply(timeline,music)
        store_rank_edit(pid,timeline)
        prefs.update(music=music,musicOptions=settings)
        if record:
            job=queue_render(pid)
            prefs.update(jobId=job["id"],state="render")
            production_activity(pid,prefs,fallback or "배경음악 변경 · 새 MP4 버전 대기")
        else:
            atomic(pd(pid)/"music.json",prefs)
            queue_render(pid)
        return {"options":settings,"message":fallback or "배경음악을 변경하고 새 버전을 요청했습니다."}

def store_rank_edit(pid,timeline):
    validate(timeline)
    atomic(pd(pid)/"timeline.json",timeline)
    BUS.emit("stage",{"projectId":pid,"state":"ST5"})

def save_rank_edit(pid,data):
    with LOCK:
        if not isinstance(data.get("revision"),str):raise ValueError("편집 버전을 먼저 불러오세요.")
        timeline,_=rank_edit_timeline(pid,data["revision"])
        rank_edit.apply(timeline,data)
        if "musicOptions" in data:
            record=production_record(pid)
            settings=shorts_music.options(data["musicOptions"])
            music,_=shorts_music.select(pd(pid),DATA/"bgm",FFPROBE,record.get("category"),settings,record.get("music"))
            record.update(music=music,musicOptions=settings)
            shorts_music.apply(timeline,music)
            save_production(pid,record)
        store_rank_edit(pid,timeline)
        if data.get("render") is True:
            record=production_record(pid)
            job=queue_render(pid)
            record.update(state="render",jobId=job["id"])
            production_activity(pid,record,"자막·블러 변경 · 새 MP4 버전 대기")
        return rank_edit_view(pid)

def detect_rank_edit(pid,data):
    if not isinstance(data.get("revision"),str):raise ValueError("편집 버전을 먼저 불러오세요.")
    timeline,_=rank_edit_timeline(pid,data["revision"])
    clip=rank_edit.apply(timeline,{"clipId":data.get("clipId")})
    if not RANK_FRAME_LOCK.acquire(blocking=False):raise ValueError("다른 프레임을 처리 중입니다. 잠시 뒤 다시 시도하세요.")
    try:
        result=subtitle_scan.scan(ROOT,FFMPEG,pd(pid),clip)
    finally:
        RANK_FRAME_LOCK.release()
    with LOCK:
        rank_edit_timeline(pid,data["revision"])
        attach_scan(clip,result)
        store_rank_edit(pid,timeline)
        return rank_edit_view(pid)

def preview_rank_edit(pid,data):
    if not isinstance(data.get("revision"),str):raise ValueError("편집 버전을 먼저 불러오세요.")
    timeline,_=rank_edit_timeline(pid,data["revision"])
    clip=rank_edit.apply(timeline,data)
    first,last=clip["source"]["in"],clip["source"]["out"]
    at=rank_edit.number(data.get("time"),first,last)
    offset=min(at-first,max(0,clip["duration"]-1/30))
    folder=pd(pid)
    with RANK_FRAME_LOCK, tempfile.TemporaryDirectory(prefix="rank-preview-",dir=folder) as temp:
        ass=Path(temp)/"preview.ass"
        cmd=[FFMPEG,"-hide_banner","-v","error","-ss",str(first+offset),"-i",clip["source"]["path"],"-an"]
        if data.get("original") is True:
            size="128:192" if data.get("thumbnail") is True else "540:960"
            cmd+=["-vf","scale=w='max(2,min(8192,trunc(iw*if(gt(sar,0),sar,1)/2)*2))':h=ih,setsar=1,scale="+size+":force_original_aspect_ratio=decrease"]
        else:
            ass.write_text(build_ass(timeline),encoding="utf-8-sig")
            rel=ass.relative_to(folder).as_posix()
            graph=rank_edit.video_graph(clip,"0:v","placed","preview",offset)
            graph.append(f"[placed]settb=1/90000,setpts=PTS+{clip['start']+offset:.6f}/TB,ass={rel},scale=540:960[result]")
            cmd+=["-filter_complex_threads","1","-filter_complex",";".join(graph),"-map","[result]"]
        cmd+=["-frames:v","1","-c:v","mjpeg","-threads:v","1","-q:v","3","-f","image2pipe","-"]
        try:result=subprocess.run(cmd,cwd=folder,capture_output=True,timeout=18,check=True)
        except (OSError,subprocess.SubprocessError):raise ValueError("선택한 시점의 미리보기를 만들지 못했습니다.") from None
        if not result.stdout:raise ValueError("선택한 시점의 원본 프레임이 없습니다.")
    return {"clipId":clip["id"],"time":at,"image":"data:image/jpeg;base64,"+base64.b64encode(result.stdout).decode("ascii")}
def snapshot(pid):
    p=project(pid);s=selection(pid);sc=read(pd(pid)/"script.json");t=read(pd(pid)/"timeline.json");seo=read(pd(pid)/"seo.json");rr=render_record(pid,t);js=jobs(pid)
    if not s["items"]:stage="ST1"
    elif any(not x["local_path"] or not (pd(pid)/x["local_path"]).is_file() for x in s["items"]):stage="ST2"
    elif not sc:stage="ST3"
    elif not t:stage="ST4"
    elif not rr:stage="ST5"
    elif not seo:stage="ST6"
    elif not p["finished_at"]:stage="ST7"
    else:stage="DONE"
    ref=read(pd(pid)/"reference.json") or {}
    note=ref.get("note","") if ref.get("title")==p["title"] and ref.get("url")==p["product_url"] else ""
    reference=read(pd(pid)/"product-reference.json")
    if reference and p["product_url"] and p["product_url"]!=reference.get("sourceUrl"):
        reference=None
    elif reference and reference.get("state")=="checking" and pid not in REFERENCE_RUNNING:
        reference={**reference,"state":"failed"}
    production=production_record(pid)
    if production and production.get("clearCaptionsOnly"):
        production["captionChecks"]=famous_caption_checks(production)
    previous=next(iter(render_versions(pid)),None) if production and not rr and t else None
    return {**p,"production":production,"basket":basket_ids(pid),"referenceNote":note,"productReference":reference,"stage":stage,"stageLabel":STATES[stage],"items":items(pid),"selection":s,"script":sc,"timeline":t,"seo":seo,"render":rr,"previousRender":previous,"jobs":js,"board":COLLECTOR.latest(pid)}


def resolve_product_link(pid,value):
    project(pid)
    parsed_url(value)
    file=pd(pid)/"product-reference.json"
    with LOCK:
        if pid in REFERENCE_RUNNING:
            raise ValueError("이 편의 원본 페이지를 확인하고 있습니다.")
        atomic(file,{"state":"checking","sourceUrl":value})
        REFERENCE_RUNNING.add(pid)
    try:
        try:result=REFERENCE.lookup(value)
        except providers.ProviderError:
            result=BROWSER_SEARCH.reference(value)
        result={**result,"state":"resolved","sourceUrl":value}
        with LOCK:atomic(file,result)
        return result
    except (ValueError,providers.ProviderError) as exc:
        with LOCK:atomic(file,{"state":"failed","sourceUrl":value})
        raise ValueError(str(exc)) from None
    finally:
        with LOCK:REFERENCE_RUNNING.discard(pid)
def production_record(pid):
    return read(pd(pid)/"production.json")

def save_production(pid,record):
    atomic(pd(pid)/"production.json",record)

def production_activity(pid,record,message,percent=None):
    record["eventSeq"]=record.get("eventSeq",len(record.get("activity",[])))+1
    event={"at":now(),"message":message,"seq":record["eventSeq"]}
    record["activity"]=(record.get("activity",[])+[event])[-160:]
    if percent is not None:record["activityPercent"]=percent
    save_production(pid,record)
    BUS.emit("activity",{})
    if record.get("batchId") and record.get("state") in ("sources","error","cancelled"):
        FAMOUS_POOL.submit(advance_famous_batch)

def create_short(body):
    source_id=body.get("projectId")
    source=project(source_id)
    lookup={x["id"]:x for x in items(source_id)}
    source_ids=basket_ids(source_id) or list(lookup)
    ready=[]
    seen=set()
    for sid in source_ids:
        item=lookup.get(sid)
        if not item or not item["local_path"]:continue
        signature=item["sha256"] or item["local_path"]
        if signature in seen:continue
        seen.add(signature)
        ready.append(item)
        if len(ready)>=8:break
    if not ready:raise ValueError("편집 가능 소재를 담은 편을 선택하세요.")
    folder=pd(source_id).resolve()
    sources=[]
    for item in ready:
        original=(folder/item["local_path"]).resolve()
        if not original.is_relative_to(folder) or not original.is_file():
            raise ValueError("편집할 원본 파일이 없어 소재를 다시 연결해야 합니다.")
        sources.append(original)
    if shutil.disk_usage(DATA).free<3*1024**3+sum(file.stat().st_size for file in sources):
        raise ValueError("쇼츠를 만들 저장 공간이 부족합니다.")
    use_ai=body.get("useAI") is True
    if use_ai:
        plan=montage.plan(folder,ready,FFMPEG,probe,body.get("provider"),body.get("slot",1),choose_topic=True)
        topic=plan["topic"]
    else:
        topic=source["title"]
        lines=[item["title"][:160] for item in ready]
        plan={"lines":lines,"sceneItems":[item["id"] for item in ready]}
    with LOCK:
        edition=new_project(topic,source["product_url"],sample=bool(source["sample"]))
        pid=edition["id"]
        original_to_copy={}
        record={"sourceProjectId":source_id,"mode":"ai" if use_ai else "local","state":"preparing",
                "provider":body.get("provider") if use_ai else None,"slot":body.get("slot",1),"publicationLanguage":body.get("language","ko")}
        save_production(pid,record)
        try:
            (pd(pid)/"media").mkdir()
            for original,item in zip(sources,ready):
                sid=uid("src")
                rel="media/"+sid+original.suffix
                shutil.copy2(original,pd(pid)/rel)
                entry=add_item(pid,item["title"],url=item["url"],local_path=rel,kind=item["kind"],
                    sid=sid,platform=item["platform"],origin="seller" if item["origin"]=="seller" else "production",
                    external_id=item["external_id"],sha256=item["sha256"],
                    rights_confirmed=bool(item["rights_confirmed"]),metadata=item["metadata"])
                original_to_copy[item["id"]]=entry["id"]
            ids=list(original_to_copy.values())
            save_selection(pid,ids)
            atomic(pd(pid)/"basket.json",ids)
            script_save(pid,{"text":"\n".join(plan["lines"]),"voiceMode":"none"})
            create_timeline(pid,{"secondsPerLine":4,"title1":topic[:60],
                                  "sceneItems":[original_to_copy[sid] for sid in plan["sceneItems"]]})
            seo_save(pid,{"title":topic,"description":"\n".join(plan["lines"])})
            job=queue_render(pid)
            save_production(pid,{**record,"state":"render","jobId":job["id"]})
        except (OSError,ValueError,sqlite3.Error):
            save_production(pid,{"sourceProjectId":source_id,"mode":"ai" if use_ai else "local","state":"error"})
            raise
        return snapshot(pid)

def start_famous(body):
    sites=body.get("sites",[])
    if not isinstance(sites,list) or any(site not in famous.SITES for site in sites) or len(set(sites))!=len(sites):
        raise ValueError("지원하는 영상 검색 사이트를 선택하세요.")
    sites=[site for site in famous.SITES if site in sites]
    search_languages=None
    if "searchLanguages" in body:
        selected=body["searchLanguages"]
        if (not isinstance(selected,list) or not selected or
                any(not isinstance(lang,str) or lang not in famous.SEARCH_LANGUAGES for lang in selected)):
            raise ValueError("영상 검색 언어를 한 개 이상 선택하세요.")
        search_languages=[lang for lang in famous.SEARCH_LANGUAGES if lang in selected]
    use_ai=body.get("useAI") is True
    tts=body.get("ttsProvider","local" if body.get("narrate") is True else "none")
    if tts not in ("none","local","typecast"):raise ValueError("TTS 방식을 선택하세요.")
    narrate=tts!="none"
    clear_captions_only=body.get("clearCaptionsOnly") is True
    category=body.get("category","animal")
    if not isinstance(category,str) or category not in famous.THEMES:
        raise ValueError("유명 쇼츠 유형을 선택하세요.")
    provider,slot=body.get("provider"),body.get("slot",1)
    if use_ai and (provider not in ("gemini","codex") or type(slot) is not int or not 1<=slot<=5 or
                   (not text_provider.key_at(slot) if provider=="gemini" else not text_provider.cli_path())):
        raise ValueError("설정에서 사용할 AI를 연결하세요.")
    rank_options=rank_edit.options(body.get("rankOptions",{}))
    if clear_captions_only:rank_options["blur"]="off"
    count=body.get("count",1)
    topic=body.get("topic","")
    request_id=body.get("requestId")
    if type(count) is not int or not 1<=count<=3:raise ValueError("제작 편수는 1~3편으로 선택하세요.")
    if not isinstance(topic,str) or len(topic)>120:raise ValueError("직접 주제는 120자 이내로 입력하세요.")
    topic=" ".join(topic.split())
    if request_id is not None and (not isinstance(request_id,str) or not re.fullmatch(r"[A-Za-z0-9_-]{12,80}",request_id)):
        raise ValueError("유효하지 않은 제작 요청입니다.")
    music=shorts_music.options(body["music"]) if "music" in body else bgm_settings()
    language=publication.fields({"language":body.get("language","ko")})["language"]
    voice=TYPECAST.voice(body.get("typecastVoiceId")) if tts=="typecast" else None
    with LOCK:
        with db() as connection:
            ids=[row["id"] for row in connection.execute("SELECT id FROM projects ORDER BY project_no DESC")]
        previous=[(pid,record) for pid in ids if (record:=production_record(pid)) and record.get("mode")=="famous"]
        duplicate=[pid for pid,record in reversed(previous) if request_id and record.get("batchId")==request_id]
        if duplicate:return snapshot(duplicate[0])
        recent=[record["theme"]["id"] for _,record in previous if record.get("category","animal")==category and record.get("theme")]
        batch=request_id or uid("batch")
        first=None
        for index in range(1,count+1):
            theme=famous.custom_theme(topic,index) if topic else famous.choose_theme(recent,category)
            pid=new_project(theme["title"]+" TOP 4")["id"]
            first=first or pid
            record={"mode":"famous","state":"queued","theme":theme,"category":category,"topic":topic,
                    "batchId":batch,"batchIndex":index,"batchCount":count,"recentTopics":recent,
                    "autoContinue":True,"chooseSources":body.get("chooseSources") is True and not clear_captions_only,
                    "clearCaptionsOnly":clear_captions_only,
                    "rankOptions":rank_options,"musicOptions":music,"publicationLanguage":language,"sites":sites,"useAI":use_ai,
                    "searchProvider":provider if provider in ("gemini","codex") else None,
                    "searchSlot":slot if type(slot) is int and 1<=slot<=5 else 1,
                    "narrate":narrate,"ttsProvider":tts,"typecastVoice":voice,
                    "provider":provider if use_ai else None,"slot":slot if use_ai else None,
                    "topicSelection":{"method":"direct" if topic else "local"}}
            if search_languages is not None:record["searchLanguages"]=search_languages
            production_activity(pid,record,f"{index}/{count} 제작 대기",0)
            recent=[theme["id"],*recent]
    FAMOUS_POOL.submit(advance_famous_batch)
    return snapshot(first)


def advance_famous_batch():
    with LOCK:
        with db() as connection:
            ids=[row[0] for row in connection.execute("SELECT id FROM projects ORDER BY project_no")]
        records=[(pid,record) for pid in ids if (record:=production_record(pid)) and record.get("mode")=="famous"]
        for _,record in records:
            if record["state"] in ("selecting","collecting","analyzing"):
                return
            if record["state"]=="render" and (job:=jobrow(record.get("jobId"))) and job["status"] in ("queued","running"):
                return
        pending=next(((pid,record) for pid,record in records if record["state"]=="queued"),None)
        if not pending:return
        pid,record=pending
        sites=record["sites"]
        resume=record.pop("resumePhase",None)
        prior_themes=[other["theme"]["id"] for other_pid,other in records if other_pid!=pid
            and other.get("batchId")==record["batchId"] and other.get("batchIndex",0)<record["batchIndex"]]
        if not resume and not record.get("topic") and record["theme"]["id"] in prior_themes:
            record["theme"]=famous.choose_theme([*prior_themes,*record.get("recentTopics",[])],record["category"])
            with db() as connection:
                connection.execute("UPDATE projects SET title=? WHERE id=?",(record["theme"]["title"]+" TOP 4",pid))
        use_trend=not resume and not record.get("topic") and record.get("batchIndex",1)==1 and "유튜브" in sites and bool(providers.youtube_key())
        FAMOUS_CANCEL[pid]=threading.Event()
        record.update(state="sources" if resume=="analyzing" else "selecting" if use_trend else "collecting")
        production_activity(pid,record,f'{record["batchIndex"]}/{record["batchCount"]} 제작 시작',5)
        if resume=="analyzing" and record.get("chooseSources"):
            queue_famous(pid,automatic=True)
            return
    try:
        if resume=="analyzing":queue_famous(pid,automatic=True)
        elif resume=="collecting":acquire_famous(pid)
        else:begin_famous_sources(pid,sites,record.get("recentTopics",[]))
    except Exception:
        with LOCK:
            record=production_record(pid) or record
            record.update(state="error",message="주제 또는 원본 검색을 시작하지 못했습니다.")
            production_activity(pid,record,record["message"])

def begin_famous_sources(pid,sites,recent):
    record=production_record(pid)
    if record["state"]=="selecting":
        def report_sample(query,count):
            message=f"표본 조회 · {query}" if count is None else f"표본 조회 · {query} · 비교 가능 {count}개"
            with LOCK:
                production_activity(pid,record,"유튜브 "+message)
        selection,method=famous.youtube_theme(recent,record["category"],report=report_sample,
                                             language=record.get("searchLanguages",["ko"])[0])
        if production_cancelled(pid):
            finish_famous_cancel(pid,record)
            return
        record["topicSelection"]={"method":method}
        if selection:
            record["theme"]=selection["theme"]
            record["topicSelection"].update({key:selection[key] for key in ("windowDays","compared","samples")})
        with LOCK:
            with db() as connection:
                connection.execute("UPDATE projects SET title=?,updated_at=? WHERE id=?",
                                   (record["theme"]["title"]+" TOP 4",now(),pid))
            record["state"]="collecting"
            summary={
                "youtube":f"유튜브 최근 14일 표본으로 주제 {record['topicSelection'].get('compared',0)}개 비교",
                "youtube_error":"유튜브 조회 실패 · 내장 주제로 진행",
                "insufficient":"유튜브 비교 표본 부족 · 내장 주제로 진행",
            }
            production_activity(pid,record,summary.get(method,"주제 비교 완료"))
    with LOCK:
        production_activity(pid,record,"주제 · "+record["theme"]["title"],15)
    acquire_famous(pid)

def prepared_famous(pid):
    videos={}
    record=production_record(pid) or {}
    rejected=set(record.get("themeRejected",[]))|set(record.get("clipRejected",[]))
    earlier=batch_sources(record)
    for item in items(pid):
        local=item["local_path"]
        if item["id"] not in rejected and local and item["kind"]=="video" and (pd(pid)/local).is_file() and not (
                ("url",item.get("url_norm")) in earlier or ("sha",item.get("sha256")) in earlier):
            key=item["sha256"] or local
            if key not in videos or (item["metadata"] or {}).get("orientation"):
                videos[key]=item
    return list(videos.values())


def batch_sources(record):
    if not record.get("batchId") or record.get("batchCount",1)<=1:return set()
    with db() as connection:
        ids=[row[0] for row in connection.execute("SELECT id FROM projects")]
    used=set()
    for pid in ids:
        previous=production_record(pid) or {}
        if previous.get("batchId")!=record["batchId"] or previous.get("batchIndex")==record["batchIndex"]:continue
        selected={row["sourceId"] for row in previous.get("ranked",[])}
        for item in items(pid):
            if item["id"] in selected:
                used.update((key,item[field]) for key,field in (("url","url_norm"),("sha","sha256")) if item.get(field))
    return used

def download_source(pid,item,cancelled=lambda:False):
    lock=SOURCE_LOCKS[hash((pid,item["id"]))%len(SOURCE_LOCKS)]
    with lock:
        current=next(x for x in items(pid) if x["id"]==item["id"])
        if current["local_path"]:
            return current
        return fetch_source_file(pid,item,cancelled)

def fetch_source_file(pid,item,cancelled):
    if shutil.disk_usage(DATA).free<3*1024**3+video_download.MAX_BYTES:
        raise video_download.DownloadError("space","영상을 받을 저장 공간이 부족합니다")
    with tempfile.TemporaryDirectory(prefix="isom-original-",dir=pd(pid)) as directory:
        source_metadata={}
        if item["platform"]=="타오바오":
            file,source_metadata=video_download.download_taobao(item,Path(directory),SELLER.transport,cancelled)
        else:
            file=video_download.download(ROOT,FFMPEG,item,Path(directory),cancelled)
        try:
            info=probe_video(file)
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            raise video_download.DownloadError("format","받은 영상 파일을 검증하지 못했습니다") from exc
        if (production_record(pid) or {}).get("mode")=="famous" and info["duration"]<2:
            raise video_download.DownloadError("format","영상 길이가 2초 미만입니다")
        if cancelled():
            raise video_download.DownloadError("cancelled","원본 받기가 취소됐습니다")
        return commit_source_file(pid,item,file,{**info,**source_metadata})

def commit_source_file(pid,item,file,info):
    sid=uid("src")
    rel="media/"+sid+file.suffix
    target=pd(pid)/rel
    target.parent.mkdir(exist_ok=True)
    with LOCK:
        current=next(x for x in items(pid) if x["id"]==item["id"])
        if current["local_path"]:
            return current
        os.replace(file,target)
        try:
            return store_media(pid,file.name,target,rel,"video",sid,item["id"],False,info=info)
        except Exception:
            target.unlink(missing_ok=True)
            raise

def start_download_job(pid,source_id):
    project(pid)
    with LOCK,db() as c:
        item=next((x for x in items(pid) if x["id"]==source_id),None)
        if not item or item["platform"] not in video_download.SUPPORTED:
            raise ValueError("자동으로 받을 수 있는 영상 후보를 선택하세요.")
        if item["local_path"]:
            return {"item":item}
        payload={"itemId":source_id}
        hashed=digest(payload)
        prior=c.execute("SELECT * FROM jobs WHERE project_id=? AND kind='collect.video.download' AND payload_hash=? AND status IN ('queued','running')",(pid,hashed)).fetchone()
        if prior:
            return {"job":dict(prior)}
        jid=uid("job")
        c.execute("INSERT INTO jobs(id,project_id,kind,status,progress,payload_hash,error,created_at,updated_at,output,payload_json) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                  (jid,pid,"collect.video.download","queued",0,hashed,None,now(),now(),None,json.dumps(payload)))
    DOWNLOAD_POOL.submit(run_download_job,jid,pid,item)
    return {"job":jobrow(jid)}

def run_download_job(jid,pid,item):
    try:
        update_job(jid,"running",.1)
        stored=download_source(pid,item)
        update_job(jid,"done",1,output=stored["local_path"])
    except video_download.DownloadError as exc:
        update_job(jid,"failed",0,str(exc))
    except Exception:
        update_job(jid,"failed",0,"영상 파일을 저장하지 못했습니다")

def enough_famous_sources(ready,target):
    if target is not None:
        return len(ready)>=target
    return sum((item["metadata"] or {}).get("orientation")=="portrait" for item in ready)>=4

FAMOUS_CAPTION_LABELS={
    "clear":"자막 미감지",
    "detected":"화면 글자 감지 · 제외",
    "unavailable":"자막 감지 도구 없음 · 제외",
    "failed":"자막 확인 실패 · 제외",
}

def famous_caption_key(item):
    return item["sha256"] or item["local_path"]

def famous_caption_checks(record):
    return record.get("captionChecks",{}) if record.get("captionAuditVersion")==subtitle_scan.AUDIT_VERSION else {}

def eligible_famous_sources(pid,record):
    ready=prepared_famous(pid)
    if not record.get("clearCaptionsOnly"):
        return ready
    checks=famous_caption_checks(record)
    return [item for item in ready if checks.get(famous_caption_key(item))=="clear"]

def save_famous_caption_check(pid,record,item,status):
    with LOCK:
        checks=famous_caption_checks(record)
        checks[famous_caption_key(item)]=status
        record.update(captionChecks=checks,captionAuditVersion=subtitle_scan.AUDIT_VERSION)
        production_activity(pid,record,f"원본 자막 · {FAMOUS_CAPTION_LABELS[status]} · {item['title'][:72]}")

def scan_new_famous_sources(pid,record):
    if not record.get("clearCaptionsOnly"):
        return
    for item in prepared_famous(pid):
        if production_cancelled(pid):
            return
        if famous_caption_key(item) in famous_caption_checks(record):
            continue
        with LOCK:
            production_activity(pid,record,"원본 전체 자막 확인 중 · "+item["title"][:72])
        save_famous_caption_check(pid,record,item,full_famous_caption_status(pid,item))

def translate_famous_search(pid,record,sites):
    topic=record.get("topic")
    if not topic:
        return sites
    queries=record["theme"]["queries"]
    chinese_sites=[site for site in sites if site in providers.ZH]
    chinese_ready=famous.is_chinese_query(topic) or record.get("chineseSearchReady") is True
    needs_chinese=bool(chinese_sites and not chinese_ready)
    if not needs_chinese and (not record.get("useAI") or record.get("searchTranslationAttempted")):
        return sites

    preferred=record.get("searchProvider") or record.get("provider")
    slot=record.get("searchSlot") or record.get("slot") or 1
    if needs_chinese:
        gemini_slot=next((index for index in dict.fromkeys([slot,1,2,3,4,5]) if text_provider.key_at(index)),None)
        available={}
        if gemini_slot is not None:available["gemini"]=gemini_slot
        if text_provider.cli_path():available["codex"]=slot
        providers_to_try=[(provider,available[provider]) for provider in dict.fromkeys([preferred,"gemini","codex"])
                          if provider in available]
    else:
        providers_to_try=[(preferred,slot)] if preferred else []

    suffix=famous.custom_search_suffix(record.get("batchIndex",1))
    for provider,selected_slot in providers_to_try:
        if production_cancelled(pid):
            return []
        try:
            words=text_provider.quick_search_queries(topic,provider,selected_slot,timeout=20 if needs_chinese else 5)
        except (ValueError,OSError,subprocess.SubprocessError):
            continue
        if words.get("en"):queries["en"]=words["en"]+suffix["en"]
        translated_chinese=famous.is_chinese_query(words.get("zh",""))
        if translated_chinese:
            queries["zh"]=words["zh"]+suffix["zh"]
            record["chineseSearchReady"]=True
        if not needs_chinese or translated_chinese:
            record["searchTranslationAttempted"]=True
            message=f"자동 번역 · 중국어 검색어 {queries['zh']}" if needs_chinese else "직접 입력 주제 · 해외 검색어 생성 완료"
            with LOCK:production_activity(pid,record,message)
            return sites

    record["searchTranslationAttempted"]=True
    if needs_chinese:
        with LOCK:production_activity(pid,record,"중국어 검색어를 만들지 못해 "+", ".join(chinese_sites)+" 검색을 건너뜁니다. 설정에서 AI 연결을 확인하세요.")
        return [site for site in sites if site not in chinese_sites]
    with LOCK:production_activity(pid,record,"해외 검색어를 생성하지 못해 직접 입력한 원문으로 검색합니다.")
    return sites

def localized_famous_languages(pid,record):
    selected=record["searchLanguages"]
    topic=record.get("topic")
    if not topic:
        return selected
    ready=set(record.get("translatedSearchLanguages",[]))
    original=famous.topic_language(topic)
    if original:ready.add(original)
    missing=[lang for lang in selected if lang not in ready]
    if not missing:
        record.pop("searchMessage",None)
        return selected

    preferred=record.get("searchProvider") or record.get("provider")
    slot=record.get("searchSlot") or record.get("slot") or 1
    gemini_slot=next((index for index in dict.fromkeys([slot,1,2,3,4,5]) if text_provider.key_at(index)),None)
    available={"gemini":gemini_slot,"codex":slot if text_provider.cli_path() else None}
    suffix=famous.custom_search_suffix(record.get("batchIndex",1))
    queries=record["theme"]["queries"]
    for provider in dict.fromkeys([preferred,"gemini","codex"]):
        if production_cancelled(pid):return []
        if not available.get(provider):continue
        try:
            words=text_provider.quick_search_queries(topic,provider,available[provider],timeout=20)
        except (ValueError,OSError,subprocess.SubprocessError):
            continue
        for lang in missing:
            word=words.get(lang,"")
            if famous.topic_language(word)==lang:
                try:providers.queries({lang:word})
                except ValueError:continue
                queries[lang]=word+suffix[lang]
                ready.add(lang)
        missing=[lang for lang in missing if lang not in ready]
        if not missing:break

    languages=[lang for lang in selected if lang in ready]
    record["translatedSearchLanguages"]=languages
    record.pop("searchMessage",None)
    with LOCK:
        if languages:
            production_activity(pid,record,"영상 검색어 · "+" · ".join(f"{famous.SEARCH_LANGUAGES[lang]} {queries[lang]}" for lang in languages))
        if missing:
            skipped=", ".join(famous.SEARCH_LANGUAGES[lang] for lang in missing)
            record["searchMessage"]=f"번역 검색어를 만들지 못해 {skipped} 검색을 건너뜁니다. 설정에서 AI 연결을 확인하세요."
            production_activity(pid,record,record["searchMessage"])
    return languages

def acquire_platform_videos(pid,record,target=None,languages=None):
    prior=COLLECTOR.latest(pid)
    saved_sites=record.get("sites",[row["platform"] for row in (prior or {}).get("sources",[])])
    sites=[site for site in famous.SITES if site in saved_sites]
    if not sites:
        return
    if enough_famous_sources(eligible_famous_sources(pid,record),target):
        return
    if languages is None:
        sites=translate_famous_search(pid,record,sites)
    if not sites:
        return
    results=record.setdefault("downloads",{})
    tried={key for key,entry in results.items() if entry.get("state")=="done"}
    blocked=set()
    youtube_api=True
    limit=12
    attempts={site:0 for site in sites if site in video_download.SUPPORTED}
    attempt_count=0
    rounds=[(lang,queries) for queries in famous.search_rounds(record["theme"],record.get("category"))
            for lang in ([None] if languages is None else languages)]
    initial_rounds=len(languages) if languages is not None else 0
    pending={"queued","running","retry_queued","browser_starting","opening","waiting","login","restricted","reading"}
    for round_no,(lang,queries) in enumerate(rounds,1):
        if round_no>initial_rounds and (attempt_count>=limit or enough_famous_sources(eligible_famous_sources(pid,record),target)):
            break
        active_sites=[site for site in sites if site not in blocked]
        if production_cancelled(pid) or not active_sites:
            break
        round_limit=limit if round_no>=initial_rounds else limit*round_no//initial_rounds
        label=famous.SEARCH_LANGUAGES.get(lang)
        query=f"{label} {queries[lang]}" if label else queries["ko"]
        try:
            with LOCK:
                production_activity(pid,record,f"플랫폼 검색 {round_no}/{len(rounds)} · {', '.join(active_sites)} · {query}")
            session=BROWSER_SEARCH.start(pid,{"queries":queries,"sources":active_sites,"officialYouTube":youtube_api},query_language=lang)
        except ValueError as exc:
            with LOCK:production_activity(pid,record,str(exc))
            session=None
        deadline=time.monotonic()+230
        while session and time.monotonic()<deadline and not production_cancelled(pid):
            ready=eligible_famous_sources(pid,record)
            current=COLLECTOR.get(session["id"])
            waiting=[source for source in (current or {}).get("sources",[]) if source["state"] in pending]
            if attempt_count>=round_limit or enough_famous_sources(ready,target):
                if round_no>initial_rounds or not waiting:break
                time.sleep(.4)
                continue
            protected=set(attempts) if session and round_no<len(rounds) else {source["platform"] for source in waiting}
            protected.intersection_update(attempts)
            protected.difference_update(blocked)
            rows=(item for item in items(pid) if item["kind"]=="link" and not item["used_by"]
                  and item["platform"] in attempts and item["platform"] not in blocked and item["id"] not in tried)
            item=famous.next_platform_video(rows,attempts,protected,limit,record["theme"])
            if item:
                tried.add(item["id"])
                attempts[item["platform"]]+=1
                attempt_count=sum(attempts.values())
                results[item["id"]]={"state":"running"}
                with LOCK:
                    production_activity(pid,record,f"원본 받기 {attempt_count}/{limit} · {item['platform']} · {item['title'][:72]}")
                try:
                    for retry in range(2):
                        try:
                            stored=download_source(pid,item,lambda:production_cancelled(pid))
                            break
                        except video_download.DownloadError as exc:
                            if exc.code!="network" or retry:
                                raise
                    orientation=stored["metadata"].get("orientation")
                    results[item["id"]]={"state":"done","orientation":orientation}
                    scan_new_famous_sources(pid,record)
                    ready=eligible_famous_sources(pid,record)
                    portrait=sum(x["metadata"].get("orientation")=="portrait" for x in ready)
                    label="자막 미감지 원본" if record.get("clearCaptionsOnly") else "원본 검증"
                    message=f"{label} {min(4,len(ready))}/4 · 세로 {portrait}개 · {item['title'][:72]}"
                except video_download.DownloadError as exc:
                    if exc.code=="cancelled":
                        break
                    results[item["id"]]={"state":"failed","reason":str(exc),"code":exc.code}
                    if exc.code in ("tool","blocked","network","space"):
                        blocked.add(item["platform"])
                    message=f"{item['platform']} · {exc} · {item['title'][:72]}"
                with LOCK:production_activity(pid,record,message)
                continue
            if not waiting:
                break
            time.sleep(.4)
        if not session:
            break
        BROWSER_SEARCH.stop(pid,session["id"])
        browser_closed=BROWSER_SEARCH.wait_for_close(pid,session["id"],8)
        final_board=COLLECTOR.get(session["id"])
        with LOCK:
            for source in (final_board or {}).get("sources",[]):
                if source["platform"]=="유튜브" and source["mode"]=="api" and source["state"] in ("ok","empty","not_configured") and not source["count"]:
                    youtube_api=False
                    production_activity(pid,record,"유튜브 API 후보 0개 · 다음 검색은 전용 브라우저로 진행")
                if source["state"] in ("network","login_timeout","closed","failed","blocked","error"):
                    label="연결 실패" if source["state"]=="network" else source.get("error") or source["state"]
                    production_activity(pid,record,f"{source['platform']} · {label} · 검색 {round_no}차")
            if not browser_closed:
                production_activity(pid,record,"검색 탭 종료가 지연돼 확보한 원본으로 진행합니다.")
        if not browser_closed:break

def acquire_famous(pid):
    record=production_record(pid)
    caption_only=record.get("clearCaptionsOnly")
    if caption_only:
        python,model=subtitle_scan.resources(ROOT)
        if not python or not python.is_file() or not model:
            with LOCK:
                if production_cancelled(pid):
                    finish_famous_cancel(pid,record)
                    return
                record.update(state="sources",message="자막 감지 도구를 찾을 수 없어 원본 검색을 멈췄습니다.")
                production_activity(pid,record,record["message"],20)
            return
    acquired=0
    try:
        scan_new_famous_sources(pid,record)
        target_count=4 if caption_only else max(6,len(prepared_famous(pid))+4) if record.get("chooseSources") else None
        languages=localized_famous_languages(pid,record) if "searchLanguages" in record else None
        acquire_platform_videos(pid,record,target_count,languages)
        if production_cancelled(pid):
            finish_famous_cancel(pid,record)
            return
        existing={x["url"] for x in items(pid)}
        existing_hashes={x["sha256"] for x in items(pid) if x["sha256"]}
        with db() as connection:
            used_items=connection.execute("""SELECT DISTINCT s.url,s.sha256
                FROM source_items s JOIN item_uses i ON s.id=i.source_item_id""").fetchall()
        used={row["url"] for row in used_items if row["url"]}
        existing_hashes.update(row["sha256"] for row in used_items if row["sha256"])
        downloaded_attempts=0
        ready=eligible_famous_sources(pid,record)
        ready_count=len(ready)
        portrait_count=sum(x["metadata"].get("orientation")=="portrait" for x in ready)
        candidates=[]
        if not enough_famous_sources(ready,target_count) and languages!=[]:
            theme=record["theme"]
            commons_query=theme["commons"] if languages is None or "en" in languages and not record.get("topic") else theme["queries"][languages[0]]
            with LOCK:
                production_activity(pid,record,"Commons 원본 검색 · "+commons_query,20+5*min(4,ready_count))
            candidates=commons_video.search(commons_query)
        with LOCK:
            production_activity(pid,record,f"Commons · 라이선스·형식 조건 통과 {len(candidates)}개")
        for candidate in candidates:
            if production_cancelled(pid):
                finish_famous_cancel(pid,record)
                return
            if caption_only:
                enough=ready_count>=target_count
            elif target_count is not None:
                enough=ready_count+acquired>=target_count
            else:
                enough=ready_count+acquired>=6 or portrait_count>=4
            if enough or downloaded_attempts>=8:break
            if candidate["url"] in used or candidate["url"] in existing:continue
            if shutil.disk_usage(DATA).free<3*1024**3+commons_video.MAX_BYTES:
                raise ValueError("영상을 받을 저장 공간이 부족합니다.")
            downloaded_attempts+=1
            with LOCK:
                production_activity(pid,record,f"Commons 다운로드 시도 {downloaded_attempts}/8 · {candidate['title'][:100]}")
            try:
                with tempfile.TemporaryDirectory(prefix="isom-commons-",dir=pd(pid)) as folder:
                    original=Path(folder)/("source"+candidate["ext"])
                    commons_video.download(candidate,original)
                    info=probe_video(original)
                    if info["duration"]<2:
                        with LOCK:production_activity(pid,record,"Commons 원본 제외 · 2초 미만")
                        continue
                    sid=uid("src")
                    rel="media/"+sid+candidate["ext"]
                    target=pd(pid)/rel
                    target.parent.mkdir(exist_ok=True)
                    with original.open("rb") as file:sha=hashlib.file_digest(file,"sha256").hexdigest()
                    if sha in existing_hashes:
                        with LOCK:production_activity(pid,record,"Commons 원본 제외 · 중복 파일")
                        continue
                    os.replace(original,target)
                    try:
                        row=add_item(pid,candidate["title"],candidate["url"],kind="link",platform="Wikimedia Commons",
                                     origin="famous",metadata={"author":candidate["author"],"license":candidate["license"],
                                     "licenseUrl":candidate["licenseUrl"],"source":"Wikimedia Commons"})
                        store_media(pid,original.name,target,rel,"video",sid,row["id"],False,info=info)
                    except Exception:
                        target.unlink(missing_ok=True)
                        raise
                    acquired+=1
                    portrait_count+=info["orientation"]=="portrait"
                    existing.add(candidate["url"])
                    existing_hashes.add(sha)
                    if caption_only:
                        scan_new_famous_sources(pid,record)
                        ready=eligible_famous_sources(pid,record)
                        ready_count=len(ready)
                    with LOCK:
                        total=min(4,ready_count if caption_only else ready_count+acquired)
                        production_activity(pid,record,f"Commons 원본 검증 · {info['duration']:.1f}초 · {original.suffix.lstrip('.').upper()} · {candidate['license']}")
                        label="자막 미감지 원본" if caption_only else "편집용 원본 확보"
                        production_activity(pid,record,f"{label} {total}/4",20+5*total)
            except (OSError,ValueError,subprocess.SubprocessError):
                with LOCK:production_activity(pid,record,"Commons 다운로드 또는 영상 확인 실패")
                continue
        scan_new_famous_sources(pid,record)
        count=len(eligible_famous_sources(pid,record))
        record["message"]=(f"자막 미감지 원본 {min(count,4)}/4개" if caption_only else
                           f"편집 가능한 원본 {count}개" if target_count is not None else
                           f"편집 가능한 서로 다른 영상 {min(count,4)}/4개")+f" · Commons 추가 {acquired}개"
    except Exception as error:
        label="자막 미감지 원본" if caption_only else "편집 가능"
        record["message"]=f"원본 검색을 마치지 못했습니다 · {label} {min(4,len(eligible_famous_sources(pid,record)))}/4개"
        with LOCK:production_activity(pid,record,"원본 확보 중 오류 · "+type(error).__name__)
    with LOCK:
        if production_cancelled(pid):
            finish_famous_cancel(pid,record)
            return
        record["state"]="sources"
        production_activity(pid,record,record["message"])
    continue_famous_if_ready(pid)

def retry_famous_sources(pid):
    with LOCK:
        record=production_record(pid)
        if not record or record.get("mode")!="famous" or record["state"] not in ("sources","cancelled"):
            raise ValueError("원본 파일이 부족한 유명 쇼츠를 선택하세요.")
        record.pop("selectedSourceIds",None)
        if record.get("clearCaptionsOnly"):
            record["captionChecks"]={key:status for key,status in famous_caption_checks(record).items()
                                     if status in ("clear","detected")}
        if record.get("batchId"):
            record.update(state="queued",resumePhase="collecting",message="같은 주제로 다시 검색할 차례를 기다립니다.")
            production_activity(pid,record,record["message"])
            FAMOUS_POOL.submit(advance_famous_batch)
            return snapshot(pid)
        record.update(state="collecting",message="같은 주제로 추가 원본을 찾습니다.")
        FAMOUS_CANCEL[pid]=threading.Event()
        production_activity(pid,record,record["message"])
    FAMOUS_POOL.submit(acquire_famous,pid)
    return snapshot(pid)

def continue_famous_if_ready(pid):
    with LOCK:
        record=production_record(pid)
        if not record or record.get("mode")!="famous" or record["state"]!="sources":
            return
        if record.get("chooseSources") and not record.get("selectedSourceIds"):
            FAMOUS_POOL.submit(advance_famous_batch)
            return
        ready=eligible_famous_sources(pid,record)
        if record.get("clearCaptionsOnly") and len(ready)<4 and any(
                famous_caption_key(item) not in famous_caption_checks(record) for item in prepared_famous(pid)):
            retry_famous_sources(pid)
            return
        if record.get("batchId"):
            if len(ready)<4:return
            record.update(state="queued",resumePhase="analyzing")
            label="자막 미감지 원본" if record.get("clearCaptionsOnly") else "편집 가능한 원본"
            production_activity(pid,record,f"{label} 4개 확보 · 렌더 순서 대기",42)
            FAMOUS_POOL.submit(advance_famous_batch)
            return
        try:queue_famous(pid,automatic=True)
        except ValueError:pass

def production_cancelled(pid):
    flag=FAMOUS_CANCEL.get(pid)
    return bool(flag and flag.is_set())

def finish_famous_cancel(pid,record):
    with LOCK:
        record.update(state="cancelled",message="제작을 취소했습니다. 확보한 원본은 이 편에 남아 있습니다.")
        for status in record.get("downloads",{}).values():
            if status.get("state")=="running":
                status.update(state="failed",reason="취소됨",code="cancelled")
        production_activity(pid,record,record["message"])
        FAMOUS_CANCEL.pop(pid,None)

def cancel_famous(pid):
    with LOCK:
        record=production_record(pid)
        if not record or record.get("mode")!="famous":
            raise ValueError("바이럴 쇼츠 작업을 선택하세요.")
        if record["state"]=="queued":
            finish_famous_cancel(pid,record)
            return {"requested":True}
        job=jobrow(record.get("jobId"))
        if record["state"] in ("selecting","collecting","analyzing") or (
                record["state"]=="render" and job and job["status"] in ("queued","running") and job["progress"]<.96):
            FAMOUS_CANCEL.setdefault(pid,threading.Event()).set()
        return {"requested":production_cancelled(pid)}

def famous_source_choices(pid):
    record=production_record(pid) or {}
    if record.get("mode")!="famous" or not record.get("chooseSources") or record.get("state") not in ("sources","error","cancelled"):
        raise ValueError("원본을 직접 고를 수 있는 바이럴 쇼츠를 선택하세요.")
    return prepared_famous(pid)

def check_famous_caption(pid,source_id):
    item=next((item for item in famous_source_choices(pid) if item["id"]==source_id),None)
    if not item:raise ValueError("편집 가능한 원본 영상이 없습니다.")
    return famous_caption_result(pid,item)

def famous_caption_result(pid,item,window=None):
    folder=pd(pid).resolve()
    media=(folder/item["local_path"]).resolve()
    if not media.is_relative_to(folder) or not media.is_file():
        return {"status":"failed"}
    try:
        if window is None:
            window=famous.highlight(FFMPEG,media,probe_video(media)["duration"])
        start,end=window["in"],round(window["in"]+window["duration"],6)
        result=subtitle_scan.scan(ROOT,FFMPEG,folder,{"source":{"path":item["local_path"],"in":start,"out":end}})
        status=("detected" if result["boxes"] else "clear") if result["status"]=="done" else result["status"]
        return {"status":status,"start":start,"end":end}
    except (OSError,ValueError,subprocess.SubprocessError):
        return {"status":"failed"}

def full_famous_caption_status(pid,item,duration=None):
    folder=pd(pid).resolve()
    media=(folder/item["local_path"]).resolve()
    if not media.is_relative_to(folder) or not media.is_file():
        return "failed"
    try:
        duration=probe_video(media)["duration"] if duration is None else duration
        return subtitle_scan.audit_source(ROOT,FFMPEG,folder,media,duration)
    except (OSError,ValueError,subprocess.SubprocessError):
        return "failed"

def queue_famous(pid,*,automatic=False,source_ids=None):
    with LOCK:
        record=production_record(pid)
        if not record or record["mode"]!="famous" or record["state"] not in ("sources","error","render","cancelled"):
            raise ValueError("소재를 확보한 유명 쇼츠 작업을 선택하세요.")
        if record["state"]=="render":
            job=jobrow(record.get("jobId"))
            timeline=read(pd(pid)/"timeline.json")
            if job and job["status"] in ("queued","running","done"):
                raise ValueError("이미 렌더 요청된 작업입니다.")
            if timeline and job and job["status"] in ("failed","interrupted"):
                result=queue_render(pid)
                record["jobId"]=result["id"]
                production_activity(pid,record,"MP4 합성 다시 요청",80)
                return snapshot(pid)
        verified=sorted(eligible_famous_sources(pid,record),key=famous.edit_priority,reverse=True)
        if record.get("chooseSources"):
            ids=record.get("selectedSourceIds") if automatic else source_ids
            if not isinstance(ids,list) or len(ids)!=4 or not all(isinstance(sid,str) for sid in ids) or len(set(ids))!=4:
                raise ValueError("제작에 사용할 서로 다른 원본 영상 4개를 선택하세요.")
            verified=[item for item in verified if item["id"] in ids]
            if len(verified)!=4:
                if automatic:
                    record.pop("selectedSourceIds",None)
                    production_activity(pid,record,"선택한 원본 중 일부를 사용할 수 없습니다. 다시 선택하세요.",40)
                    FAMOUS_POOL.submit(advance_famous_batch)
                    return
                raise ValueError("사용 가능한 원본 영상 4개를 다시 선택하세요.")
            record["selectedSourceIds"]=ids
            if not automatic and record.get("batchId"):
                record.update(state="queued",resumePhase="analyzing")
                production_activity(pid,record,"선택한 원본 4개 · 편집 순서 대기",42)
                FAMOUS_POOL.submit(advance_famous_batch)
                return snapshot(pid)
        if len(verified)<4:
            if record.get("clearCaptionsOnly"):
                if automatic:
                    retry_famous_sources(pid)
                    return
                raise ValueError("자막이 감지되지 않은 서로 다른 영상 4개가 필요합니다.")
            raise ValueError("서로 다른 영상 파일 네 개가 필요합니다.")
        record["state"]="analyzing"
        FAMOUS_CANCEL[pid]=threading.Event()
        record.pop("rankMessage",None)
        record.pop("voiceMessage",None)
        production_activity(pid,record,"하이라이트 분석 시작 · 유효한 원본 4개 필요",45)
    FAMOUS_POOL.submit(render_famous,pid,record,verified[:12])
    if not automatic:return snapshot(pid)

def render_famous(pid,record,candidates):
    try:
        folder=pd(pid).resolve()
        clips=[]
        scene_hashes=set()
        excluded=[]
        for item in candidates:
            if production_cancelled(pid):
                finish_famous_cancel(pid,record)
                return
            media=(folder/item["local_path"]).resolve()
            if not media.is_relative_to(folder) or not media.is_file():continue
            try:
                info=probe_video(media)
                if record.get("clearCaptionsOnly"):
                    status=full_famous_caption_status(pid,item,info["duration"])
                    if status!="clear":
                        save_famous_caption_check(pid,record,item,status)
                        continue
                window=famous.highlight(FFMPEG,media,info["duration"])
                if window["sceneHash"] in scene_hashes:
                    excluded.append(item["id"])
                    with LOCK:production_activity(pid,record,"하이라이트 제외 · 같은 장면 "+item["title"][:72])
                    continue
                scene_hashes.add(window["sceneHash"])
                window["audio"]=info["audio"]
                window["orientation"]=info["orientation"]
                clips.append((item,window))
                with LOCK:
                    production_activity(pid,record,f"하이라이트 분석 {len(clips)}/4 · {item['title'][:100]}",45+5*min(4,len(clips)))
            except (OSError,ValueError,subprocess.SubprocessError):
                excluded.append(item["id"])
                continue
            if len(clips)==(6 if record.get("useAI") else 4):break
        if excluded:
            record["clipRejected"]=list(dict.fromkeys([*record.get("clipRejected",[]),*excluded]))
        if len(clips)<4:
            with LOCK:
                retry=not record.get("chooseSources") and not record.get("clipsRetried")
                record.pop("selectedSourceIds",None)
                label="자막 미감지 편집 구간" if record.get("clearCaptionsOnly") else "서로 다른 편집 구간"
                record.update(state="collecting" if retry else "sources",clipsRetried=True,
                              message=f"{label} {len(clips)}/4개 · 같은 주제의 원본을 더 찾을 수 있습니다.")
                production_activity(pid,record,record["message"],40)
            if retry:
                FAMOUS_POOL.submit(acquire_famous,pid)
            elif record.get("chooseSources"):
                FAMOUS_POOL.submit(advance_famous_batch)
            return
        ai=None
        provider_label=""
        if record["useAI"]:
            provider,slot=record["provider"],record["slot"]
            provider_label="Gemini" if provider=="gemini" else "Codex CLI"
            def ai(prompt,frames):
                with LOCK:
                    production_activity(pid,record,f"{provider_label} · 대표 장면 {len(frames)}장 전송 요청 · 응답 대기")
                if provider=="gemini":return text_provider.gemini(prompt,slot,frames)
                return text_provider.codex_request(prompt,frames)
        with LOCK:
            production_activity(pid,record,provider_label+" · AI 순위·자막 분석 준비" if ai else "움직임·인기도로 순위 편집",68)
        try:
            ranked=famous.rank_clips(clips,record["theme"],ai,folder,FFMPEG)
        except famous.ThemeMismatch as exc:
            with LOCK:
                record["themeRejected"]=list(dict.fromkeys([*record.get("themeRejected",[]),*exc.rejected]))
                retry=not record.get("chooseSources") and not record.get("themeRetried")
                record.pop("selectedSourceIds",None)
                record.update(state="collecting" if retry else "sources",message=str(exc),autoContinue=True)
                record["themeRetried"]=True
                production_activity(pid,record,record["message"],40)
            if retry:
                FAMOUS_POOL.submit(acquire_famous,pid)
            elif record.get("chooseSources"):
                FAMOUS_POOL.submit(advance_famous_batch)
            return
        except (ValueError,KeyError,TypeError,OSError,subprocess.SubprocessError):
            if not ai:raise
            ranked=famous.rank_clips(clips,record["theme"])
            record["rankMessage"]="AI 순위를 받지 못해 장면 움직임과 확인 가능한 인기도로 정렬했습니다."
        preset=record.get("rankOptions") or rank_edit.options({})
        if record.get("clearCaptionsOnly"):preset={**preset,"blur":"off"}
        caption_detections=[]
        if preset["blur"]=="auto":
            with LOCK:production_activity(pid,record,"원본 자막 감지 · 선택한 컷 4개 검사",72)
            for item,window,_ in ranked:
                if production_cancelled(pid):
                    break
                source={"path":item["local_path"],"in":window["in"],"out":round(window["in"]+window["duration"],6)}
                result=subtitle_scan.scan(ROOT,FFMPEG,folder,{"source":source})
                caption_detections.append(result)
                with LOCK:production_activity(pid,record,"원본 자막 · "+scan_summary(result)+" · "+item["title"][:65])
        ids=[item["id"] for item,_,_ in ranked]
        lines=[caption for _,_,caption in ranked]
        text="\n".join(lines)
        prepared_voice=None
        if record.get("ttsProvider")=="typecast":
            with LOCK:
                if production_cancelled(pid):
                    finish_famous_cancel(pid,record)
                    return
                voice=record["typecastVoice"]
                production_activity(pid,record,"타입캐스트 내레이션 생성 · "+voice["name"],74)
            prepared_voice=typecast_narration(pid,text,voice)
        with LOCK:
            if production_cancelled(pid):
                finish_famous_cancel(pid,record)
                return
            if record.get("rankMessage"):
                production_activity(pid,record,record["rankMessage"])
            elif ai:
                production_activity(pid,record,provider_label+" · 순위와 자막 응답 확인")
            production_activity(pid,record,"순위 확정 · 내레이션 생성 중" if record.get("narrate") else "순위 확정 · 자막 및 컷 구성 중",75)
            save_selection(pid,ids)
            atomic(folder/"basket.json",ids)
            if prepared_voice is not None:
                script_save(pid,{"text":text,"voiceMode":"typecast"},prepared_voice=prepared_voice)
                record["voiceMessage"]="타입캐스트 내레이션 · "+record["typecastVoice"]["name"]
            else:
                try:
                    script_save(pid,{"text":text,"voiceMode":"sapi" if record.get("narrate") else "none"})
                except (ValueError,OSError,subprocess.SubprocessError):
                    if not record.get("narrate"):raise
                    script_save(pid,{"text":text,"voiceMode":"none"})
                    record["voiceMessage"]="한국어 Windows 음성을 사용할 수 없어 원본 소리와 자막으로 제작했습니다."
                    production_activity(pid,record,record["voiceMessage"])
            title=record["theme"]["title"]+" TOP 4"
            credits=[]
            for item,_,_ in ranked:
                metadata=item["metadata"] or {}
                if item["url"]:
                    credits.append(" · ".join(value for value in (item["title"],metadata.get("author"),metadata.get("license"),metadata.get("licenseUrl"),item["url"]) if value))
            music,fallback=shorts_music.select(folder,DATA/"bgm",FFPROBE,record.get("category"),record.get("musicOptions",bgm_settings()),record.get("music"))
            record["music"]=music
            if fallback:production_activity(pid,record,fallback)
            production_activity(pid,record,"BGM 선택 · "+music["title"]+" · 원음 및 음성과 합성" if music else "배경음악 사용 안 함")
            create_timeline(pid,{"title1":title,"sceneItems":ids,"fit":"contain","subtitleBox":True,
                                 "rankOptions":preset,"_captionDetections":caption_detections},
                            ranked_windows=[window for _,window,_ in ranked])
            markers=[]
            offset=0
            for index,(item,window,caption) in enumerate(ranked):
                markers.append({"sourceId":item["id"],"rank":4-index,"caption":caption,
                                "timelineAt":round(offset,3),"orientation":item["metadata"].get("orientation"),**window})
                offset+=window["duration"]
            for marker in markers:
                start=marker["in"]
                caption=marker["caption"].removeprefix(f"{marker['rank']}위 · ")
                production_activity(pid,record,f"{marker['rank']}위 컷 · {start:.1f}~{start+marker['duration']:.1f}초 · {caption[:90]}")
            tag=famous.CATEGORY_TAGS.get(record.get("category"),"#동물")
            seo_save(pid,{"title":title,"description":"\n".join(lines+["","원본 출처 · 영상 구간 편집"]+credits),"hashtags":f"{tag} #쇼츠 #TOP4"})
            job=queue_render(pid)
            record.update(state="render",jobId=job["id"],ranked=markers)
            production_activity(pid,record,"세로 MP4 합성 요청",80)
    except Exception as exc:
        with LOCK:
            if production_cancelled(pid):
                finish_famous_cancel(pid,record)
                return
            record.update(state="error",message=str(exc)[:170] if isinstance(exc,ValueError) else "영상 편집에 실패했습니다. 소재를 확인하고 다시 시도하세요.")
            production_activity(pid,record,record["message"])
        if record.get("chooseSources"):
            FAMOUS_POOL.submit(advance_famous_batch)

def reserve_short(pid,body):
    with LOCK:
        production=production_record(pid)
        if not production or not snapshot(pid)["render"]:
            raise ValueError("렌더가 완료된 자동 제작 쇼츠를 선택하세요.")
        if production.get("schedule",{}).get("state") in ("uploading","scheduled","check"):
            raise ValueError("YouTube Studio에서 기존 업로드를 확인하세요.")
        taken=set()
        with db() as connection:
            ids=[r["id"] for r in connection.execute("SELECT id FROM projects WHERE id<>?",(pid,))]
        for other_id in ids:
            schedule=(production_record(other_id) or {}).get("schedule",{})
            if schedule.get("publishAt"):taken.add(schedule["publishAt"])
        slot=random_time(body.get("start"),body.get("end"),taken)
        production["schedule"]={"state":"draft","publishAt":slot}
        production_activity(pid,production,"YouTube 공개 예약 초안 저장")
        return production

def upload_short(pid,body):
    if body.get("confirmed") is not True or type(body.get("madeForKids")) is not bool:
        raise ValueError("채널, 소재 사용 권한과 아동용 여부를 확인하세요.")
    access=youtube_publish.token()
    account=youtube_publish.channel(access)
    if body.get("channelId")!=account["id"]:
        raise ValueError("확인한 계정과 연결된 YouTube 채널이 다릅니다.")
    with LOCK:
        production=production_record(pid) or {}
        schedule=production.get("schedule",{})
        p=snapshot(pid)
        if schedule.get("state") not in ("draft","failed") or schedule.get("publishAt")!=body.get("publishAt") or not p["render"] or not p["seo"]:
            raise ValueError("완성된 영상의 예약 초안을 다시 확인하세요.")
        if p["render"]["path"]!=body.get("renderPath"):
            raise ValueError("영상이 바뀌었습니다. 새 영상을 확인한 뒤 다시 시도하세요.")
        if body.get("seoRevision") is not None and body["seoRevision"]!=p["seo"].get("updatedAt"):
            raise ValueError("게시 문구가 변경되었습니다. 최신 문구를 확인하세요.")
        if p["sample"]:raise ValueError("앱 내장 샘플은 YouTube 업로드에 사용할 수 없습니다.")
        when=schedule["publishAt"]
        video=pd(pid)/p["render"]["path"]
        seo=p["seo"]
        title=seo["title"][:100]
        description=seo["description"]
        if p["product_url"]:
            description=(description[:4300]+"\n\n"+seo["disclosure"]+"\n"+p["product_url"])[:5000]
        schedule.update(state="uploading",channel=account)
        schedule.pop("error",None)
        production_activity(pid,production,"YouTube 영상 업로드 요청")
    try:
        result=youtube_publish.upload(access,video,title,description,when,body["madeForKids"])
        schedule.update(videoId=result["videoId"],state="scheduled" if result["confirmed"] else "check")
    except youtube_publish.UploadUncertain as error:
        schedule.update(state="check",error=str(error))
    except ValueError as error:
        schedule.update(state="failed",error=str(error))
    except OSError:
        schedule.update(state="check",error="업로드 상태를 확인할 수 없습니다. YouTube Studio에서 확인하세요.")
    with LOCK:
        message={"scheduled":"YouTube 예약 접수 완료","check":"YouTube Studio에서 접수 상태 확인","failed":"YouTube 업로드 실패"}[schedule["state"]]
        production_activity(pid,production,message)
    return production

def list_projects():
    with db() as c:ids=[r[0] for r in c.execute("SELECT id FROM projects ORDER BY project_no DESC")]
    return [snapshot(i) for i in ids]
def update_job(jid,status,progress,error=None,output=None):
    with db() as c:c.execute("UPDATE jobs SET status=?,progress=?,error=?,output=?,updated_at=? WHERE id=?",(status,progress,error,output,now(),jid))
    row=jobrow(jid)
    if row:
        BUS.emit("job",{"id":jid,"kind":row["kind"],"status":status,"progress":progress})
        if status=="done":
            p=snapshot(row["project_id"])
            BUS.emit("stage",{"projectId":p["id"],"state":p["stage"]})
def ass_time(s):
    cs=round(s*100);return f"{cs//360000}:{cs//6000%60:02}:{cs//100%60:02}.{cs%100:02}"
def ass_text(s):return s.replace("\\","＼").replace("{","｛").replace("}","｝").replace("\n",r"\N")

class RenderProcessError(RuntimeError):
    def __init__(self,code,detail):
        self.code=code
        super().__init__(f"FFmpeg 렌더 실패 (종료 코드 {code})"+(f" · {detail}" if detail else ""))

def encode_video(jid,base,cmd,duration):
    progress_path=base/"renders"/(jid+".progress")
    start=time.monotonic()
    last_progress=.25
    try:
        with tempfile.TemporaryFile() as error_log, subprocess.Popen(
            [*cmd[:1],"-nostdin","-progress",str(progress_path),"-stats_period","1",*cmd[1:]],
            cwd=base,stdout=subprocess.DEVNULL,stderr=error_log,
        ) as process:
            try:
                while True:
                    if production_cancelled(base.name):
                        raise InterruptedError("영상 합성을 취소했습니다")
                    try:
                        process.wait(timeout=min(1,max(0,600-(time.monotonic()-start))))
                        break
                    except subprocess.TimeoutExpired:
                        if time.monotonic()-start>=600:raise RuntimeError("FFmpeg 렌더 제한 시간 초과") from None
                    if progress_path.exists():
                        values=re.findall(rb"(?m)^out_time_us=(\d+)\r?$",progress_path.read_bytes())
                        if values:
                            fraction=min(1,int(values[-1])/(duration*1_000_000))
                            progress=round(.25+.69*fraction,2)
                            if progress>last_progress:
                                update_job(jid,"running",progress)
                                last_progress=progress
            finally:
                if process.poll() is None:process.kill()
            if process.returncode:
                size=error_log.seek(0,os.SEEK_END)
                error_log.seek(max(0,size-600))
                raise RenderProcessError(process.returncode,error_log.read().decode(errors="replace").strip())
    finally:
        progress_path.unlink(missing_ok=True)

def build_ass(t):
    texts=t["tracks"][1]["clips"]
    size=texts[0]["style"]["fontSize"]
    edit=t.get("presets",{}).get("edit",{})
    def ass_color(hexcolor):
        h=hexcolor.lstrip("#")
        return "&H00"+h[4:6]+h[2:4]+h[0:2]
    subcolor=ass_color(edit.get("color","#FFFFFF"))
    accent=ass_color(edit.get("titleColor","#FFD400"))
    outline=edit.get("outline",4)
    border=3 if edit.get("subtitleBox") else 1
    y=round(1920*edit.get("subtitleY",.80))
    margin=max(25,1920-y)
    headers="[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
    headers+=f"Style: Default,Malgun Gothic,{size},{subcolor},{subcolor},&H00202020,&H90000000,-1,0,0,0,100,100,0,0,{border},{outline},1,2,65,65,{margin},1\n"
    headers+=f"Style: Title1,Malgun Gothic,68,&H00FFFFFF,&H00FFFFFF,&H00101010,&H90000000,-1,0,0,0,100,100,0,0,1,5,1,8,60,60,125,1\n"
    headers+=f"Style: Title2,Malgun Gothic,78,{accent},{accent},&H00101010,&H90000000,-1,0,0,0,100,100,0,0,1,5,1,8,60,60,220,1\n"
    headers+="Style: Ad,Malgun Gothic,38,&H00FFFFFF,&H00FFFFFF,&H00101010,&H90000000,0,0,0,0,100,100,0,0,1,2,0,9,60,50,45,1\n"
    headers+="Style: Rank,Malgun Gothic,48,&H00FFFFFF,&H00FFFFFF,&H00101A20,&H90000000,-1,0,0,0,100,100,0,0,1,4,1,4,0,0,0,1\n"
    headers+="[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    if edit.get("rankLayout") and all("rank" in text for text in texts):
        headers+=rank_edit.ass_events(t,texts,ass_time,ass_text)
    else:
        headers+="".join(f"Dialogue: 0,{ass_time(x['start'])},{ass_time(x['start']+x['duration'])},Default,,0,0,0,,{ass_text(x['text'])}\n" for x in texts)
    for style,key in (("Title1","title1"),("Title2","title2")):
        if edit.get(key):headers+=f"Dialogue: 1,0:00:00.00,{ass_time(t['duration'])},{style},,0,0,0,,{ass_text(edit[key])}\n"
    if edit.get("adLabel"):headers+=f"Dialogue: 2,0:00:00.00,{ass_time(t['duration'])},Ad,,0,0,0,,(광고)\n"
    return headers

def render_job(jid,pid,t):
    base=pd(pid)
    tmp=f"renders/{jid}.tmp.mp4"
    subtitle=f"renders/{jid}.ass"
    thumb_tmp=f"renders/{jid}.tmp.jpg"
    graph_file=f"renders/{jid}.filters"
    try:
        if production_cancelled(pid):
            raise InterruptedError("영상 합성을 취소했습니다")
        update_job(jid,"running",.1);(base/"renders").mkdir(exist_ok=True)
        if shutil.disk_usage(base).free<3*1024**3:raise ValueError("여유 공간이 3GB 미만입니다")
        h=digest(t);dest="renders/final_"+h[:8]+".mp4"
        clips=t["tracks"][0]["clips"];texts=t["tracks"][1]["clips"]
        (base/subtitle).write_text(build_ass(t),encoding="utf-8-sig")
        cmd=[FFMPEG,"-hide_banner","-loglevel","error","-y"];filters=[]
        for i,x in enumerate(clips):
            src=x["source"];d=x["duration"]
            if src["type"]=="image":
                cmd+=["-loop","1","-framerate","30"]
            else:
                cmd+=["-stream_loop","-1"]
                if src.get("in",0)>0:
                    cmd+=["-ss",str(src["in"])]
            cmd+=["-t",str(d),"-i",src["path"]]
            filters.extend(rank_edit.video_graph(x,f"{i}:v",f"v{i}",f"c{i}"))

        voice=next((z for z in t["tracks"] if z["kind"]=="audio" and z["id"]!="music"),None)
        music=next((z["clips"][0] for z in t["tracks"] if z["kind"]=="audio" and z["id"]=="music"),None)
        keep_audio=any(not clip.get("muteOriginal",True) for clip in clips)
        if voice:cmd+=["-i",voice["clips"][0]["source"]["path"]]
        if keep_audio:
            for i,clip in enumerate(clips):
                duration=clip["duration"]
                if clip.get("muteOriginal",True):
                    filters.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={duration}[a{i}]")
                else:
                    filters.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,apad,atrim=duration={duration},asetpts=PTS-STARTPTS[a{i}]")
            filters.append("".join(f"[a{i}]" for i in range(len(clips)))+f"concat=n={len(clips)}:v=0:a=1[aout]")
            if voice:
                filters.append(f"[aout]volume=0.26[original];[{len(clips)}:a]apad[narration];[original][narration]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[mixed]")
        elif not voice and not music:
            cmd+=["-f","lavfi","-t",str(t["duration"]),"-i","anullsrc=r=48000:cl=stereo"]
        audio_output=("[mixed]" if voice else "[aout]") if keep_audio else f"{len(clips)}:a:0"
        if music:
            index=len(clips)+int(bool(voice))
            length=t["duration"]
            cmd+=["-stream_loop","-1","-i",music["source"]["path"]]
            filters.append(f"[{index}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=duration={length},"
                           f"volume={music['volume']},afade=t=in:d=0.25,afade=t=out:st={max(0,length-.55):.3f}:d=0.55[bgm]")
            if keep_audio or voice:
                source=audio_output if audio_output.startswith("[") else f"[{audio_output}]"
                filters.append(f"{source}aformat=sample_fmts=fltp:channel_layouts=stereo,apad,"
                               f"atrim=duration={length},asplit=2[program][key]")
                filters.append("[bgm][key]sidechaincompress=threshold=0.035:ratio=5:attack=20:release=350[ducked]")
                filters.append("[program][ducked]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[final_audio]")
            else:
                filters.append("[bgm]anull[final_audio]")
            audio_output="[final_audio]"
        filters.append("".join(f"[v{i}]" for i in range(len(clips)))+f"concat=n={len(clips)}:v=1:a=0[joined]")
        filters.append(f"[joined]ass={subtitle}[vout]")
        graph=";".join(filters)
        if len(graph)<24000:
            graph_args=["-filter_complex",graph]
        else:
            (base/graph_file).write_text(graph,encoding="utf-8")
            graph_args=["-/filter_complex",graph_file]
        cmd+=["-filter_complex_threads","2",*graph_args,"-map","[vout]","-map",audio_output,"-t",str(t["duration"]),"-c:v","libx264","-preset","veryfast","-crf","22","-threads","4","-pix_fmt","yuv420p","-c:a","aac","-b:a","128k","-movflags","+faststart",tmp]
        update_job(jid,"running",.25)
        try:
            encode_video(jid,base,cmd,t["duration"])
        except RenderProcessError as exc:
            if exc.code not in (3221225477,-1073741819) or production_cancelled(pid):
                raise
            record=production_record(pid)
            if record and record.get("mode")=="famous":
                with LOCK:production_activity(pid,record,"인코더가 예기치 않게 종료돼 스레드 수를 줄여 한 번 더 합성합니다.")
            cmd[cmd.index("-threads")+1]="1"
            cmd[cmd.index("-filter_complex_threads")+1]="1"
            encode_video(jid,base,cmd,t["duration"])
        with LOCK:
            if production_cancelled(pid):
                raise InterruptedError("영상 합성을 취소했습니다")
            update_job(jid,"running",.96)
        output=probe_video(base/tmp)
        if (output["width"],output["height"])!=(1080,1920) or not output["audio"] or abs(output["duration"]-t["duration"])>.3:
            raise ValueError("출력 해상도·오디오·길이 검증 실패")
        thumb="renders/thumb_"+h[:8]+".jpg"
        thumbnail_time=clips[-1]["start"]+clips[-1]["duration"]*.55 if music else 0
        for at in dict.fromkeys((thumbnail_time,0)):
            try:
                subprocess.run([FFMPEG,"-hide_banner","-loglevel","error","-y","-threads","1","-ss",str(at),"-i",tmp,
                                "-frames:v","1","-filter_threads","1","-vf","scale=540:960",
                                "-c:v","mjpeg","-threads:v","1",thumb_tmp],cwd=base,capture_output=True,timeout=30,check=True)
                if (base/thumb_tmp).is_file() and (base/thumb_tmp).stat().st_size:
                    os.replace(base/thumb_tmp,base/thumb)
                    break
            except (OSError,subprocess.SubprocessError):
                continue
        else:
            if music:
                raise ValueError("완성본 썸네일을 만들지 못했습니다")
        os.replace(base/tmp,base/dest)
        with LOCK,db() as c:
            c.execute("INSERT INTO renders VALUES(?,?,?,?,?,?)",(uid("rnd"),pid,"final",h,dest,now()))
            canonical=read(pd(pid)/"timeline.json")
            if canonical and digest(canonical)==h:
                for chosen in selection(pid)["items"]:
                    c.execute("UPDATE item_uses SET stage='rendered' WHERE project_id=? AND source_item_id=?",(pid,chosen["id"]))
        update_job(jid,"done",1,output=dest)
        production=production_record(pid)
        if production and not (read(pd(pid)/"seo.json") or {}).get("manual"):
            METADATA_POOL.submit(background_publication,pid)
    except InterruptedError:
        update_job(jid,"cancelled",0,"영상 합성을 취소했습니다")
        record=production_record(pid)
        if record and record.get("mode")=="famous":
            finish_famous_cancel(pid,record)
    except Exception as e:update_job(jid,"failed",0,str(e)[:800])
    finally:
        (base/tmp).unlink(missing_ok=True)
        (base/subtitle).unlink(missing_ok=True)
        (base/thumb_tmp).unlink(missing_ok=True)
        (base/graph_file).unlink(missing_ok=True)
        FAMOUS_CANCEL.pop(pid,None)
        if (production_record(pid) or {}).get("batchId"):
            FAMOUS_POOL.submit(advance_famous_batch)
def queue_render(pid):
    t=read(pd(pid)/"timeline.json")
    if not t:raise ValueError("먼저 자동 편집 초안을 생성하세요")
    validate(t);h=digest(t)
    with LOCK,db() as c:
        prev=c.execute("SELECT * FROM jobs WHERE project_id=? AND payload_hash=? AND status IN ('queued','running')",(pid,h)).fetchone()
        if prev:return dict(prev)
        jid=uid("job")
        if t.get("presets",{}).get("edit",{}).get("rankLayout"):
            atomic(pd(pid)/"renders"/(jid+".timeline.json"),t)
        c.execute("INSERT INTO jobs(id,project_id,kind,status,progress,payload_hash,error,created_at,updated_at,output,payload_json) VALUES(?,?,?,?,?,?,?,?,?,?,?)",(jid,pid,"render.final","queued",0,h,None,now(),now(),None,json.dumps({"timelineHash":h})))
    BUS.emit("job",{"id":jid,"kind":"render.final","status":"queued","progress":0})
    POOL.submit(render_job,jid,pid,t);return jobrow(jid)
def recover_jobs():
    with db() as c:rows=[dict(r) for r in c.execute("SELECT * FROM jobs WHERE status IN ('queued','running')")]
    for row in rows:
        if row["kind"]=="render.final":
            try:
                folder=pd(row["project_id"])
                t=read(folder/"renders"/(row["id"]+".timeline.json")) or read(folder/"timeline.json")
                if t and digest(t)==row["payload_hash"]:
                    validate(t)
                    update_job(row["id"],"queued",0)
                    POOL.submit(render_job,row["id"],row["project_id"],t)
                    continue
            except Exception:pass
        update_job(row["id"],"interrupted",0,"프로그램 재시작으로 중단됨. 다시 요청해 주세요.")
def store_media(pid,name,target,rel,kind,sid,source_id,rights,*,info=None):
    h=hashlib.sha256()
    with target.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):h.update(chunk)
    sha=h.hexdigest()
    with LOCK:
        with db() as c:
            if source_id:
                source_row=c.execute("SELECT local_path,metadata_json FROM source_items WHERE id=? AND project_id=?",(source_id,pid)).fetchone()
                if not source_row or source_row["local_path"]:
                    target.unlink(missing_ok=True);raise ValueError("후보가 이미 다른 파일에 연결되었습니다")
            existing=c.execute("SELECT * FROM media_assets WHERE project_id=? AND sha256=?",(pid,sha)).fetchone()
            if existing and (pd(pid)/existing["local_path"]).is_file():
                target.unlink();rel=existing["local_path"]
            else:
                source=c.execute("SELECT url_norm FROM source_items WHERE project_id=? AND id=?",(pid,source_id)).fetchone() if source_id else None
                c.execute("INSERT INTO media_assets(id,project_id,local_path,origin_url_norm,sha256,quality,status,size_bytes,created_at) VALUES(?,?,?,?,?,?,?,?,?)",(uid("med"),pid,rel,source["url_norm"] if source else None,sha,"original","ready",target.stat().st_size,now()))
            if source_id:
                metadata=json.loads(source_row["metadata_json"] or "{}")
                if info:
                    metadata.update(info)
                c.execute("UPDATE source_items SET local_path=?,kind=?,sha256=?,rights_confirmed=MAX(rights_confirmed,?),metadata_json=? WHERE project_id=? AND id=?",
                          (rel,kind,sha,int(rights),json.dumps(metadata,ensure_ascii=False),pid,source_id))
        if source_id:
            chosen=selection(pid)["items"]
            if any(x["id"]==source_id for x in chosen):save_selection(pid,[x["id"] for x in chosen])
            else:touch(pid,reset=False)
            stored=next(x for x in items(pid) if x["id"]==source_id)
        else:
            stored=add_item(pid,Path(name).stem,local_path=rel,kind=kind,sid=sid,sha256=sha,rights_confirmed=rights,metadata=info)
    if kind=="video":
        record=production_record(pid)
        if record and record.get("autoContinue"):
            continue_famous_if_ready(pid)
    return stored

def seed():
    p=new_project("무선 미니 청소기 · 샘플",sample=True);pid=p["id"];folder=pd(pid)/"media";folder.mkdir(exist_ok=True)
    try:
        from PIL import Image,ImageDraw,ImageFont
        colors=[(28,48,62),(38,59,50),(59,43,62)]
        fontpath=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts/malgunbd.ttf"
        font=ImageFont.truetype(str(fontpath),52);small=ImageFont.truetype(str(fontpath),29)
        for i,(label,col) in enumerate(zip(["미니 청소기","책상 위 먼지","간편한 수납"],colors)):
            img=Image.new("RGB",(540,960),col);d=ImageDraw.Draw(img)
            for y in range(960):
                f=y/960;d.line((0,y,540,y),fill=tuple(int(v*(1-f*.55)) for v in col))
            d.rounded_rectangle((40,100,500,820),40,fill=tuple(min(255,v+18) for v in col),outline=(121,156,165),width=2)

            d.rounded_rectangle((160,280,385,570),45,fill=(224,231,222));d.rounded_rectangle((230,575,300,720),18,fill=(107,135,130));d.rounded_rectangle((190,345,355,477),28,fill=(36,53,61));d.ellipse((242,370,303,431),fill=(85,178,162));d.rectangle((225,518,315,540),fill=(113,144,139))
            d.text((58,139),"ISOM · SAMPLE",font=small,fill=(255,189,129));d.text((58,752),label,font=font,fill=(255,255,255))
            fn=f"sample_{i+1}.png";img.save(folder/fn);add_item(pid,label,local_path="media/"+fn,kind="image",platform="샘플",origin="fixture")
    except Exception:
        pass
def media_file(pid,sid):
    p=next((x for x in items(pid) if x["id"]==sid),None)
    if not p or not p["local_path"]:raise ValueError("로컬 소재 없음")
    return pd(pid)/p["local_path"]

def analyze_video_reference(body):
    pid=body.get("projectId")
    project(pid)
    if body.get("confirmed") is not True:
        raise ValueError("AI 제공자에게 영상 장면을 보내는 선택을 확인하세요.")
    provider,slot=body.get("provider"),body.get("slot",1)
    if provider not in ("gemini","codex") or type(slot) is not int or not 1<=slot<=5:
        raise ValueError("AI 제공자 또는 키 슬롯을 확인하세요.")
    if (provider=="gemini" and not text_provider.key_at(slot)) or (provider=="codex" and not text_provider.cli_path()):
        raise ValueError("설정에서 AI 제공자를 연결하세요.")
    if "url" in body:
        link=normalize_link("유튜브", body["url"]) if isinstance(body["url"],str) else None
        if provider!="gemini" or not link or body.get("sourceId"):
            raise ValueError("공개 유튜브 영상 링크와 Gemini를 선택하세요.")
        if not VIDEO_REFERENCE_LOCK.acquire(blocking=False):
            raise ValueError("다른 영상의 제품을 확인하고 있습니다. 완료 후 다시 시도하세요.")
        try:
            reply=text_provider.gemini(text_provider.visual_prompt(),slot,youtube_url=link[0])
            return {**text_provider.decode(reply,"visual_reference"),"method":"youtube"}
        finally:
            VIDEO_REFERENCE_LOCK.release()
    sid=body.get("sourceId")
    source=next((item for item in items(pid) if item["id"]==sid and item["kind"]=="video"),None)
    if not source or not source["local_path"]:
        raise ValueError("이 편에 등록된 영상 파일을 선택하세요.")
    folder=pd(pid).resolve()
    video=(folder/source["local_path"]).resolve()
    if not video.is_relative_to(folder) or not video.is_file():
        raise ValueError("이 편의 영상 파일을 찾을 수 없습니다.")
    if not VIDEO_REFERENCE_LOCK.acquire(blocking=False):
        raise ValueError("다른 영상의 제품을 확인하고 있습니다. 완료 후 다시 시도하세요.")
    try:
        info=probe_video(video)
        return identify_from_video(FFMPEG,video,info["duration"],
                                   lambda frames:text_provider.identify_product(provider,slot,frames))
    finally:
        VIDEO_REFERENCE_LOCK.release()
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def reply(self,status,data,headers=None):
        body=json.dumps(data,ensure_ascii=False).encode("utf-8");self.send_response(status);self.send_header("Content-Type","application/json; charset=utf-8");self.send_header("Content-Length",str(len(body)));self.send_header("Cache-Control","no-store")
        for k,v in (headers or {}).items():self.send_header(k,v)
        self.end_headers();self.wfile.write(body)
    def ok(self,data):self.reply(200,{"ok":True,"data":data,"error":None})
    def fail(self,e,status=400):self.reply(status,{"ok":False,"data":None,"error":str(e)})
    def bearer_authorized(self):return hmac.compare_digest(self.headers.get("Authorization",""),"Bearer "+(TOKEN or ""))
    def browser_client(self):
        host="127.0.0.1:"+str(self.server.server_port)
        origin=self.headers.get("Origin")
        fetch_site=self.headers.get("Sec-Fetch-Site")
        return (self.headers.get("Host")==host and self.headers.get("X-Isom-Client")=="web" and
                (not origin or origin=="http://"+host) and (not fetch_site or fetch_site=="same-origin"))
    def request_path(self):
        raw=urlsplit(self.path).path
        return "/api"+raw[len(WEB_API_PREFIX):] if raw.startswith(WEB_API_PREFIX+"/") else raw
    def cookie_name(self):return "isom_web_"+WEB_ROUTE
    def authorized(self):
        if self.bearer_authorized():return True
        if not self.browser_client() or not urlsplit(self.path).path.startswith(WEB_API_PREFIX+"/"):return False
        try:
            cookies=SimpleCookie();cookies.load(self.headers.get("Cookie",""));v=cookies.get(self.cookie_name())
            return bool(v and hmac.compare_digest(v.value,WEB_SESSION))
        except (CookieError,ValueError):return False
    def bootstrap_web(self):
        if not self.bearer_authorized() or not self.browser_client():return self.fail("브라우저 로그인 요청이 유효하지 않습니다",401)
        cookie=f"{self.cookie_name()}={WEB_SESSION}; Path={WEB_API_PREFIX}/; HttpOnly; SameSite=Strict"
        return self.reply(200,{"ok":True,"data":{"mode":"web","route":WEB_ROUTE},"error":None},{"Set-Cookie":cookie})
    def json_request(self,limit=2*1024*1024):
        n=int(self.headers.get("Content-Length",0))
        if n<0 or n>limit:raise ValueError("요청이 너무 큽니다")
        return json.loads(self.rfile.read(n)) if n else {}
    def file(self,path):
        if not path.is_file():return self.fail("파일 없음",404)
        with path.open("rb") as f:
            size=os.fstat(f.fileno()).st_size
            start,end=0,size-1
            raw=self.headers.get("Range")
            if raw:
                match=re.fullmatch(r"bytes=(\d{0,16})-(\d{0,16})",raw)
                if match and any(match.groups()):
                    first,last=match.groups()
                    start=int(first) if first else max(0,size-int(last))
                    end=min(end,int(last)) if first and last else end
                if not match or not any(match.groups()) or not 0<=start<=end:
                    self.send_response(416)
                    self.send_header("Content-Range",f"bytes */{size}")
                    self.send_header("Content-Length","0")
                    self.end_headers()
                    return
            length=max(0,end-start+1)
            self.send_response(206 if raw else 200)
            self.send_header("Content-Type",STATIC_MIME.get(path.suffix.lower(),"audio/mp4" if path.suffix.lower()==".m4a" else "application/octet-stream"))
            self.send_header("Content-Length",str(length))
            self.send_header("Accept-Ranges","bytes")
            if raw:self.send_header("Content-Range",f"bytes {start}-{end}/{size}")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Cache-Control","no-store")
            self.end_headers()
            f.seek(start)
            while length:
                chunk=f.read(min(length,1024*1024))
                if not chunk:break
                self.wfile.write(chunk)
                length-=len(chunk)
    def do_GET(self):
        path=self.request_path();parts=path.strip("/").split("/")
        try:
            if len(parts)==4 and parts[0]=="preview":
                _,pid,version,ticket=parts
                if self.headers.get("Host")!=f"127.0.0.1:{self.server.server_port}" or not hmac.compare_digest(ticket,preview_ticket(pid,version)):
                    return self.fail("미리보기 인증 필요",401)
                selected=next((row for row in render_versions(pid) if row["id"]==version),None)
                return self.file(pd(pid)/selected["path"]) if selected else self.fail("완성본 없음",404)
            if len(parts)==4 and parts[0]=="source-preview":
                _,pid,sid,ticket=parts
                if self.headers.get("Host")!=f"127.0.0.1:{self.server.server_port}" or not hmac.compare_digest(ticket,preview_ticket(pid,"source/"+sid)):
                    return self.fail("미리보기 인증 필요",401)
                return self.file(media_file(pid,sid))
            if path=="/health" or path.startswith("/api/"):
                if not self.authorized():return self.fail("인증 필요",401)
                if path=="/health":
                    with db() as c:tables=c.execute("SELECT count(*) FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchone()[0]
                    return self.ok({"version":"0.23.3","database":"sqlite","schemaVersion":2,"tables":tables,"renderer":"ffmpeg","mode":"local","ffmpeg":bool(shutil.which(FFMPEG) or Path(FFMPEG).exists()),**video_download.status(ROOT)})
                if path=="/api/production/youtube":
                    return self.ok(youtube_publish.channel(youtube_publish.token()))
                if path=="/api/session/status":return self.ok({"authenticated":True})
                if path=="/api/insights/naver":
                    return self.ok({"categories":naver_datalab.CATEGORIES,"periods":naver_datalab.PERIODS,
                                    "defaultCategory":naver_datalab.DEFAULT_CATEGORY})
                if path=="/api/insights/itemscout/trends":
                    return self.ok(BROWSER_SEARCH.itemscout_trends())
                if len(parts)==6 and parts[1:4]==["insights","naver","rank"]:
                    return self.ok(datalab_rank(parts[4],parts[5]))
                if path=="/api/collect/capabilities":return self.ok(capabilities())
                if path=="/api/collect/browser/diagnose":return self.ok(BROWSER_SEARCH.diagnose())
                if path=="/api/collect/browser/platforms":return self.ok(BROWSER_SEARCH.platforms())
                if path=="/api/settings/codex":return self.ok(text_provider.cli_status())
                if path=="/api/settings/theme":return self.ok(setting("theme",""))
                if path=="/api/settings/storage":return self.ok(storage_status())
                if path=="/api/settings/bgm":return self.ok({"options":bgm_settings(),"tracks":shorts_music.library(DATA/"bgm",FFPROBE)})
                if path=="/api/settings/publication":return self.ok(setting("publication-presets",{}))
                if len(parts)==4 and parts[1:3]==["settings","bgm"]:
                    track_id=parts[3]
                    category=track_id.removeprefix("default-")
                    if track_id.startswith("default-") and category in famous.THEMES:
                        with tempfile.TemporaryDirectory(prefix="isom-bgm-preview-") as folder:
                            path=shorts_music.prepare(Path(folder),category)["path"]
                            return self.file(Path(folder)/path)
                    track=shorts_music.entries(DATA/"bgm").get(track_id)
                    return self.file(track) if track else self.fail("음원 없음",404)
                if path=="/api/collect/video/status":return self.ok(video_download.status(ROOT))
                if path=="/api/collect/youtube/key":return self.ok(providers.youtube_key_status())
                if path=="/api/settings/tts":return self.ok(TYPECAST.status())
                if path=="/api/settings/tts/voices":return self.ok(TYPECAST.voices())
                if path=="/api/collect/seller/affiliate":return self.ok(AFFILIATE.status())
                if path=="/api/collect/seller/affiliate/image-signature":return self.ok(AFFILIATE_IMAGE.status())
                if path=="/api/start/coupang":return self.ok(COUPANG.status())
                if len(parts)==5 and parts[1:4]==["collect","seller","status"]:return self.ok(SELLER.status(parts[4]))
                if len(parts)==5 and parts[1:4]==["collect","seller","catalog"]:return self.ok(CATALOG.get(parts[4]))
                if len(parts)==6 and parts[1:5]==["collect","seller","catalog","live-check"]:return self.ok(CATALOG.check(parts[5]))
                if path=="/api/projects":return self.ok(list_projects())
                if path=="/api/ai/keys":return self.ok(text_provider.status())
                if path=="/api/events":
                    try:last=int(self.headers.get("Last-Event-ID")) if self.headers.get("Last-Event-ID") else None
                    except ValueError:last=None
                    self.send_response(200);self.send_header("Content-Type","text/event-stream; charset=utf-8");self.send_header("Cache-Control","no-cache");self.send_header("Connection","close");self.end_headers()
                    for event in BUS.stream(last):self.wfile.write(event);self.wfile.flush()
                    return
                if len(parts)>=3 and parts[1]=="projects":
                    pid=parts[2];p=snapshot(pid)
                    if len(parts)==3:return self.ok(p)
                    if parts[3]=="timeline":return self.ok(p["timeline"])
                    if parts[3]=="rank-edit":return self.ok(rank_edit_view(pid))
                    if parts[3]=="famous-sources" and len(parts)==4:return self.ok(famous_source_choices(pid))
                    if parts[3]=="music":return self.ok(project_music(pid))
                    if parts[3]=="preview":
                        versions=render_versions(pid)
                        chosen=next((row for row in versions if len(parts)==5 and row["id"]==parts[4]),None) if len(parts)==5 else p["render"] or next(iter(versions),None)
                        if not chosen:return self.fail("완성본 없음",404)
                        version=chosen["id"]
                        return self.ok({"path":f"/preview/{pid}/{version}/{preview_ticket(pid,version)}","version":version,
                            "latest":p["render"]["id"] if p["render"] else None,
                            "versions":[{"id":row["id"],"at":row["created_at"]} for row in versions]})
                    if parts[3]=="cover":
                        with LOCK:
                            if DATA_MOVE["state"]=="moving":return self.fail("폴더 복사가 끝난 후 커버를 열어 주세요.",409)
                            artwork=publication.cover(pd(pid),p["render"],p["seo"],digest([p["render"]["path"],(p["seo"] or {}).get("coverText")])) if p["render"] else None
                        return self.file(pd(pid)/artwork) if artwork else self.fail("커버 없음",404)
                    if parts[3]=="render-version" and len(parts)==5:
                        version=next((r for r in render_versions(pid) if r["id"]==parts[4]),None)
                        return self.file(pd(pid)/version["path"]) if version else self.fail("이전 완성본 없음",404)
                    if parts[3]=="media" and len(parts)==5:return self.file(media_file(pid,parts[4]))
                    if parts[3]=="source-preview" and len(parts)==5:
                        sid=parts[4]
                        if not any(item["id"]==sid and item["kind"]=="video" and item["local_path"] for item in p["items"]):
                            return self.fail("원본 영상 없음",404)
                        return self.ok({"path":f"/source-preview/{pid}/{sid}/{preview_ticket(pid,'source/'+sid)}"})
                    if parts[3]=="render" and p["render"]:return self.file(pd(pid)/p["render"]["path"])
                    if parts[3]=="thumbnail" and p["render"] and p["render"].get("thumbnail"):return self.file(pd(pid)/p["render"]["thumbnail"])
                    if parts[3]=="voice" and p["script"] and p["script"].get("voicePath"):return self.file(pd(pid)/p["script"]["voicePath"])
                if len(parts)==3 and parts[1]=="board":return self.ok(COLLECTOR.get(parts[2]) if parts[2].startswith("bs_") else snapshot(parts[2]))
                if len(parts)==3 and parts[1]=="jobs":return self.ok(jobrow(parts[2]))
                return self.fail("API 경로 없음",404)
            rel=unquote(path).lstrip("/") or "index.html"; f=(DIST/rel).resolve()
            if not f.is_relative_to(DIST.resolve()):return self.fail("경로 오류",403)
            return self.file(f)
        except ConnectionError:return
        except Exception as e:
            try:self.fail(e)
            except ConnectionError:pass
    def do_POST(self):
        global DATA_WRITERS
        if not self.authorized():return self.fail("인증 필요",401)
        route=self.request_path()
        if route=="/api/settings/storage/cancel":
            DATA_MOVE_CANCEL.set()
            return self.ok(storage_status())
        if route=="/api/session/bootstrap":return self._post()
        with DATA_WRITE_LOCK:
            if DATA_MOVE["state"] in ("moving","restart"):
                return self.fail("저장 폴더 이동 상태를 확인하고 앱을 다시 시작하세요.",409)
            DATA_WRITERS+=1
        try:self._post()
        finally:
            with DATA_WRITE_LOCK:DATA_WRITERS-=1

    def _post(self):
        path=self.request_path();parts=path.strip("/").split("/")
        try:
            if path=="/api/session/bootstrap":
                self.json_request(1024)
                return self.bootstrap_web()
            if len(parts)==4 and parts[1]=="projects" and parts[3]=="import":
                pid=parts[2];project(pid);n=int(self.headers.get("Content-Length",0))
                if n<=0 or n>250*1024*1024:raise ValueError("파일 최대 250MB")
                source_id=self.headers.get("X-Source-Id")
                rights=self.headers.get("X-Rights-Confirmed")=="1"
                if source_id:
                    candidate=next((x for x in items(pid) if x["id"]==source_id),None)
                    if not candidate or not candidate["url"]:raise ValueError("출처 후보를 찾을 수 없습니다")
                    if candidate["local_path"]:raise ValueError("이미 소재 파일이 연결되었습니다")
                if shutil.disk_usage(DATA).free<3*1024**3:raise ValueError("여유 공간이 3GB 미만입니다")
                name=unquote(self.headers.get("X-File-Name","asset"));ext=Path(name).suffix.lower()
                if ext not in (".mp4",".mov",".webm",".mkv",".jpg",".jpeg",".png",".webp"):raise ValueError("지원 파일: MP4/MOV/WEBM/MKV/JPG/PNG/WEBP")
                sid=uid("src");rel="media/"+sid+ext;target=pd(pid)/rel;target.parent.mkdir(exist_ok=True)
                with target.open("wb") as f:
                    remaining=n
                    while remaining:
                        chunk=self.rfile.read(min(1024*1024,remaining))
                        if not chunk:raise ValueError("파일 전송 중단")
                        f.write(chunk);remaining-=len(chunk)
                kind="image" if ext in (".jpg",".jpeg",".png",".webp") else "video"
                info=None
                try:
                    if kind=="video":
                        record=production_record(pid)
                        if record and record.get("mode")=="famous":
                            info=probe_video(target)
                            if info["duration"]<2:
                                target.unlink(missing_ok=True)
                                return self.fail("유명 쇼츠에 연결할 영상은 2초 이상이어야 합니다.")
                        else:probe(target)
                    else:
                        from PIL import Image
                        with Image.open(target) as im:im.verify()
                except Exception:
                    target.unlink(missing_ok=True);raise ValueError("미디어 검증 실패")
                return self.ok(store_media(pid,name,target,rel,kind,sid,source_id,rights,info=info))
            if path=="/api/settings/bgm/file":
                name=Path(unquote(self.headers.get("X-File-Name",""))).name
                length=int(self.headers.get("Content-Length",0))
                suffix=Path(name).suffix.lower()
                if suffix not in shorts_music.EXTENSIONS or not 0<length<=50*1024**2:
                    raise ValueError("MP3·WAV·M4A 파일을 최대 50MB까지 추가할 수 있습니다.")
                folder=DATA/"bgm"
                folder.mkdir(exist_ok=True)
                with tempfile.TemporaryDirectory(dir=folder) as temporary:
                    stage=Path(temporary)/("audio"+suffix)
                    with stage.open("wb") as output:
                        while length:
                            chunk=self.rfile.read(min(length,1024*1024))
                            if not chunk:raise ValueError("음원 전송이 중단됐습니다.")
                            output.write(chunk);length-=len(chunk)
                    shorts_music.probe(stage,FFPROBE)
                    with LOCK:
                        target=folder/name
                        if target.exists():target=folder/(Path(name).stem[:100]+"-"+uuid.uuid4().hex[:8]+suffix)
                        if not target.resolve().is_relative_to(folder.resolve()):raise ValueError("유효하지 않은 음원 이름입니다.")
                        os.replace(stage,target)
                return self.ok({"name":target.stem})
            d=self.json_request(8*1024*1024 if path=="/api/collect/public/import" else 6*1024*1024 if path=="/api/collect/seller/parse" else 2*1024*1024)
            if path=="/api/settings/tts":return self.ok(TYPECAST.configure(d.get("key")))
            if path=="/api/settings/tts/test":return self.ok({"voices":len(TYPECAST.voices(refresh=True))})
            if path=="/api/settings/tts/preview":
                provider=d.get("provider")
                if provider not in ("local","typecast"):raise ValueError("미리 들을 TTS 방식을 선택하세요.")
                text="4위, 고양이의 점프. 3위, 강아지의 공중 캐치!"
                with tempfile.TemporaryDirectory(prefix="isom-tts-preview-") as temporary:
                    folder=Path(temporary)
                    if provider=="local":
                        voice=local_voice(folder,text)
                    else:
                        voice=folder/"narration.wav"
                        voice.write_bytes(TYPECAST.synthesize(text,TYPECAST.voice(d.get("voiceId"))))
                    if probe(voice)<=0:raise ValueError("미리 들을 음성을 읽지 못했습니다.")
                    return self.file(voice)
            if path=="/api/insights/naver/import":
                key=datalab_key(d.get("category"),d.get("period"))
                rank=naver_datalab.pasted_rank(d.get("text"))
                return self.ok(save_setting(key,rank))
            if path=="/api/insights/itemscout/search":
                return self.ok(BROWSER_SEARCH.itemscout_search(d.get("keyword")))
            if path=="/api/settings/bgm":return self.ok(save_setting("bgm",shorts_music.options(d)))
            if path=="/api/settings/theme":
                if d.get("theme") not in ("dark","light","midnight"):raise ValueError("지원하는 화면 테마를 선택하세요.")
                return self.ok(save_setting("theme",d["theme"]))
            if path=="/api/settings/codex":
                if "path" in d:
                    value=d["path"]
                    if not isinstance(value,str) or (value and (not Path(value).is_absolute() or not Path(value).is_file() or Path(value).suffix.lower()!=".exe")):
                        raise ValueError("설치된 codex.exe의 전체 경로를 입력하세요.")
                    text_provider.CLI_OVERRIDE=save_setting("codex-path",value)
                return self.ok(text_provider.cli_status(refresh=True))
            if path=="/api/settings/storage/pick":return self.ok({"path":local_storage.pick_folder()})
            if path=="/api/settings/storage/move":return self.ok(start_data_move(d.get("path")))
            if path=="/api/settings/storage/open":
                target=DATA/"bgm" if d.get("folder")=="bgm" else DATA
                target.mkdir(exist_ok=True)
                if os.name!="nt":raise ValueError("Windows에서 폴더를 열 수 있습니다.")
                os.startfile(str(target))
                return self.ok(True)
            if path=="/api/settings/publication":
                template=publication.fields(d)
                with LOCK:
                    presets=setting("publication-presets",{})
                    presets[template["language"]]=template
                    save_setting("publication-presets",presets)
                return self.ok(presets)
            if path=="/api/collect/browser/platforms":return self.ok(BROWSER_SEARCH.platform_action(d.get("platform"),d.get("action")))
            if path=="/api/production/metadata":return self.ok(publication_generate(d["projectId"],d.get("provider"),d.get("slot",1),d.get("language")))
            if path=="/api/ai/keys/configure":return self.ok(text_provider.configure(d.get("slot"),d.get("key",""),API_KEYS))
            if path=="/api/ai/gemini/model":return self.ok(text_provider.select_model(d.get("slot"),d.get("model")))
            if path=="/api/ai/gemini/models":return self.ok(text_provider.list_models(d.get("slot")))
            if path=="/api/ai/gemini/test":return self.ok(text_provider.check_key(d.get("slot")))
            if path=="/api/collect/youtube/key":
                key=text_provider.validate_google_key(d.get("key"),"Google Cloud 콘솔")
                return self.ok(providers.set_youtube_key(key,API_KEYS))
            if path=="/api/collect/youtube/test":
                try:
                    providers.youtube_search("고양이",limit=1)
                except providers.ProviderError as exc:
                    raise ValueError(str(exc)) from None
                return self.ok({"connected":True})
            if path=="/api/ai/generate":
                result=text_provider.generate(d.get("kind"),d.get("provider"),d.get("slot",1),d.get("data") or {})
                return self.ok({"result":result,"status":text_provider.status()})
            if path=="/api/collect/browser/start":return self.ok(BROWSER_SEARCH.start(d["projectId"],d))
            if path=="/api/collect/browser/retry":return self.ok(BROWSER_SEARCH.retry(d["projectId"],d.get("sessionId"),d.get("platform")))
            if path=="/api/collect/browser/stop":return self.ok(BROWSER_SEARCH.stop(d["projectId"],d.get("sessionId")))
            if path=="/api/collect/video/download":return self.ok(start_download_job(d["projectId"],d.get("sourceId")))
            if path=="/api/collect/search":return self.ok(COLLECTOR.start(d["projectId"],{**d,"browser":False}))
            if path=="/api/collect/browser/download":
                pid=d["projectId"];project(pid)
                item=next((i for i in items(pid) if i["id"]==d.get("sourceId")),None)
                if not item:raise ValueError("출처 후보를 찾을 수 없습니다.")
                if item["local_path"]:return self.ok(item)
                if shutil.disk_usage(DATA).free<3*1024**3:raise ValueError("여유 공간이 3GB 미만입니다.")
                with tempfile.TemporaryDirectory(prefix="browser-media-",dir=pd(pid)) as tmp:
                    file=BROWSER_SEARCH.download(pid,item,Path(tmp)/"download")
                    if not file.is_file() or not 0<file.stat().st_size<=250*1024**2:raise ValueError("파일 최대 250MB")
                    info=probe_video(file)
                    record=production_record(pid)
                    if record and record.get("mode")=="famous" and info["duration"]<2:
                        raise ValueError("유명 쇼츠에 연결할 영상은 2초 이상이어야 합니다.")
                    return self.ok(commit_source_file(pid,item,file,info))
            if path=="/api/production/famous/start":return self.ok(start_famous(d))
            if path=="/api/production/famous/cancel":return self.ok(cancel_famous(d["projectId"]))
            if path=="/api/production/famous/retry-sources":return self.ok(retry_famous_sources(d["projectId"]))
            if path=="/api/production/famous/check-caption":return self.ok(check_famous_caption(d["projectId"],d["sourceId"]))
            if path=="/api/production/famous/render":return self.ok(queue_famous(d["projectId"],source_ids=d.get("sourceIds")))
            if path=="/api/production/create":return self.ok(create_short(d))
            if path=="/api/production/reserve":return self.ok(reserve_short(d["projectId"],d))
            if path=="/api/production/upload":return self.ok(upload_short(d["projectId"],d))
            if path=="/api/ai/cart-plan":
                pid=d["projectId"];project(pid)
                if d.get("confirmed") is not True:raise ValueError("선택한 소재의 장면 분석을 확인하세요.")
                ids=d.get("ids")
                if not isinstance(ids,list) or not 1<=len(ids)<=12 or not all(isinstance(x,str) for x in ids) or len(ids)!=len(set(ids)):
                    raise ValueError("편집할 소재 1~12개를 선택하세요.")
                lookup={x["id"]:x for x in items(pid)}
                if any(x not in lookup for x in ids):raise ValueError("이 편에서 선택한 소재가 필요합니다.")
                return self.ok(montage.plan(pd(pid),[lookup[x] for x in ids],FFMPEG,probe,d.get("provider"),d.get("slot",1)))
            if path=="/api/start/video-reference":return self.ok(analyze_video_reference(d))
            if path=="/api/start/product-reference":return self.ok(resolve_product_link(d["projectId"],d.get("url")))
            if path=="/api/start/browser-reference":
                project(d["projectId"])
                return self.ok(BROWSER_SEARCH.reference(d.get("url")))
            if path=="/api/start/reference":
                project(d["projectId"])
                try:
                    return self.ok(REFERENCE.lookup(d.get("url")))
                except ValueError:
                    return self.fail("지원하는 공개 상품 또는 게시물의 HTTPS 상세 링크가 필요합니다.")
            if path=="/api/collect/public/import":return self.ok(COLLECTOR.import_public_results(d["projectId"],d))
            if path=="/api/start/coupang":return self.ok(COUPANG.configure(d))
            if path=="/api/start/coupang/search":
                pid=d["projectId"];project(pid)
                return self.ok(COUPANG.search(pid,d.get("query")))
            if path=="/api/collect/seller/catalog":return self.ok(CATALOG.match(d["projectId"],d))
            if path=="/api/collect/seller/catalog/live":return self.ok(CATALOG.search(d["projectId"],d))
            if path=="/api/collect/seller/affiliate":return self.ok(AFFILIATE.configure(d))
            if path=="/api/collect/seller/affiliate/image-signature":return self.ok(AFFILIATE_IMAGE.configure(d))
            if path=="/api/collect/seller/catalog/collect":return self.ok(CATALOG.collect(d["projectId"],d))
            if path=="/api/collect/seller/scan":return self.ok(SELLER.scan(d["projectId"],d.get("urls",[]),d.get("force") is True))
            if path=="/api/collect/seller/parse":return self.ok(SELLER.import_html(d["projectId"],d.get("productUrl"),d.get("html")))
            if path=="/api/collect/seller/feed":return self.ok(SELLER.import_feed(d["projectId"],d.get("records",[])))
            if path=="/api/collect/seller/download":return self.ok(SELLER.download(d["projectId"],d.get("ids",[])))
            if path=="/api/collect/import":
                pid=d["projectId"];project(pid);lines=[x.strip() for x in str(d.get("text","")).splitlines() if x.strip()]
                if not lines or len(lines)>60:raise ValueError("링크는 한 번에 1~60개 입력하세요")
                prepared=[];errors=[]
                for index,line in enumerate(lines,1):
                    pair=line.split("\t",1);title,url=(pair[0],pair[1]) if len(pair)==2 else ("",pair[0])
                    try:
                        url=valid_url(url.strip())
                        prepared.append((title.strip() or classify(url)+" 후보",url))
                    except ValueError as e:errors.append({"line":index,"error":str(e)})
                added=[];seen=set()
                with LOCK:
                    before={x["id"] for x in items(pid)}
                    for title,url in prepared:
                        item=add_item(pid,title,url,origin="pick")
                        if item["id"] not in seen:added.append(item);seen.add(item["id"])
                return self.ok({"items":added,"added":sum(1 for x in added if x["id"] not in before),"duplicates":len(prepared)-sum(1 for x in added if x["id"] not in before),"errors":errors})
            with LOCK:
                if path=="/api/projects":return self.ok(new_project(d.get("title","새 편"),valid_url(d["url"]) if d.get("url") else ""))
                if path=="/api/start/resolve":
                    pid=d["projectId"];project(pid)
                    domestic=COUPANG.selected(pid,d["coupang"]) if "coupang" in d else None
                    url=domestic["url"] if domestic else str(d.get("url","")).strip()
                    title=domestic["title"] if domestic else str(d.get("title","")).strip()
                    if url:valid_url(url)
                    if not title or (title=="새 편" and url):title=(classify(url)+" 상품" if url else "새 편")
                    product_reference_path=pd(pid)/"product-reference.json"
                    product_reference=read(product_reference_path,{})
                    if product_reference and product_reference.get("sourceUrl")!=url:
                        atomic(product_reference_path,{})
                    with db() as c:
                        c.execute("UPDATE projects SET title=?,product_url=?,updated_at=? WHERE id=?",(title[:160],url,now(),pid))
                        c.execute("INSERT INTO products(project_id,title,source_url,queries_json,updated_at) VALUES(?,?,?,'{}',?) ON CONFLICT(project_id) DO UPDATE SET title=excluded.title,source_url=excluded.source_url,updated_at=excluded.updated_at",(pid,title[:160],url,now()))
                    note=d.get("referenceNote")
                    reference_path=pd(pid)/"reference.json"
                    if isinstance(note,str) and note.strip():
                        atomic(reference_path,{"title":title[:160],"url":url,"note":note.strip()[:400]})
                    elif reference_path.exists():
                        atomic(reference_path,{})
                    if domestic:
                        add_item(pid,title,url,external_id=domestic["productId"],metadata={
                            "source":"coupang-partners","brand":domestic["brand"],"productId":domestic["productId"],
                        })
                        CATALOG.set_domestic_reference(pid,title,domestic["brand"])
                    elif url:add_item(pid,title,url)
                    return self.ok(snapshot(pid))
                if len(parts)==4 and parts[1]=="board" and parts[3]=="detail":
                    pid=COLLECTOR.get(parts[2])["project_id"] if parts[2].startswith("bs_") else parts[2];project(pid)
                    ids=d.get("ids",[])
                    if not isinstance(ids,list) or len(ids)>60:raise ValueError("최대 60개 후보")
                    result=[{"id":x["id"],"state":"available" if x["metadata"] else "manual","metadata":x["metadata"],"sourceUrl":x["url"],"localPath":x["local_path"]} for x in items(pid) if x["id"] in ids]
                    return self.ok(result)
                if len(parts)==4 and parts[1]=="board" and parts[3]=="select":
                    pid=COLLECTOR.get(parts[2])["project_id"] if parts[2].startswith("bs_") else parts[2]
                    return self.ok(save_selection(pid,d.get("ids",[])))
                if len(parts)==3 and parts[1]=="export":
                    if d.get("kind","mp4")!="mp4":raise ValueError("현재 MP4만 지원합니다")
                    return self.ok(queue_render(parts[2]))
                if len(parts)==4 and parts[1]=="projects":
                    pid,action=parts[2],parts[3]
                    if action=="basket":return self.ok(edit_basket(pid,d))
                    if action=="source":return self.ok(add_item(pid,d.get("title","직접 담은 링크"),valid_url(d["url"])))
                    if action=="script":return self.ok(script_save(pid,d))
                    if action=="timeline":return self.ok(create_timeline(pid,{k:v for k,v in d.items() if k not in ("rankOptions","_captionDetections")}))
                    if action=="rank-edit":return self.ok(save_rank_edit(pid,d))
                    if action=="music":return self.ok(project_music(pid,d))
                    if action=="rank-frame":return self.ok(preview_rank_edit(pid,d))
                    if action=="rank-scan":return self.ok(detect_rank_edit(pid,d))
                    if action=="seo":return self.ok(seo_save(pid,{**d,"manual":True}))
                    if action=="publication":return self.ok(publication_save(pid,d))
                    if action=="finish":
                        if snapshot(pid)["stage"]!="ST7":raise ValueError("완성 영상과 문구를 먼저 준비하세요")
                        with db() as c:c.execute("UPDATE projects SET finished_at=?,updated_at=? WHERE id=?",(now(),now(),pid))
                        return self.ok(snapshot(pid))
            return self.fail("API 경로 없음",404)
        except ConnectionError:return
        except Exception as e:
            try:self.fail(e)
            except ConnectionError:pass
COLLECTOR=Collector(db,project,uid,now,digest,add_item,update_job,BUS)
BROWSER_SEARCH=BrowserSearch(ROOT,DATA,COLLECTOR)
SELLER=SellerCollector(db,project,uid,now,digest,add_item,items,jobrow,update_job,pd,store_media,probe_video,BUS)
AFFILIATE=AliExpressAffiliate()
AFFILIATE_IMAGE=AliExpressImageSearch(AFFILIATE._keys)
CATALOG=SellerCatalog(project,pd,read,atomic,uid,SELLER,AFFILIATE,now,AFFILIATE_IMAGE)
COUPANG=CoupangPartners(uid)
REFERENCE=ReferencePages()
if __name__=="__main__":
    if not TOKEN or not os.environ.get("SIDECAR_PORT"):sys.exit("SIDECAR_TOKEN/SIDECAR_PORT required")
    def watch_launcher():
        # Terminate only this sidecar if its launcher disappears.
        pid=os.environ.get("ISOM_LAUNCHER_PID","")
        if os.name!="nt" or not pid.isdigit():return
        import ctypes
        from ctypes import wintypes
        k=ctypes.WinDLL("kernel32",use_last_error=True)
        k.OpenProcess.argtypes=(wintypes.DWORD,wintypes.BOOL,wintypes.DWORD);k.OpenProcess.restype=wintypes.HANDLE
        k.WaitForSingleObject.argtypes=(wintypes.HANDLE,wintypes.DWORD);k.WaitForSingleObject.restype=wintypes.DWORD
        k.CloseHandle.argtypes=(wintypes.HANDLE,)
        handle=k.OpenProcess(0x00100000,False,int(pid))
        if handle:
            result=k.WaitForSingleObject(handle,0xffffffff);k.CloseHandle(handle)
            if result==0:os._exit(0)
    threading.Thread(target=watch_launcher,daemon=True).start()
    DATA.mkdir(parents=True,exist_ok=True)
    with (DATA/"engine.lock").open("a+b") as marker:
        if os.name=="nt":
            import msvcrt
            try:marker.seek(0);msvcrt.locking(marker.fileno(),msvcrt.LK_NBLCK,1)
            except OSError:sys.exit("이 저장 폴더는 실행 중인 Isom Studio에서 사용하고 있습니다.")
        init()
        ThreadingHTTPServer(("127.0.0.1",int(os.environ["SIDECAR_PORT"])),Handler).serve_forever()
