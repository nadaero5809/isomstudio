"""Windows local web launcher. Uses no Electron, Node, npm or external dependency installation."""
from __future__ import annotations
import argparse, contextlib, json, os, re, secrets, shutil, socket, http.cookiejar
import subprocess, sys, tempfile, time, urllib.request, webbrowser
from pathlib import Path
from datetime import datetime

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"sidecar/app"))
from core.local_storage import data_root
DIST = ROOT / "apps/web/dist"
APP = ROOT / "sidecar/app/main.py"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def executable(name):
    override = os.environ.get("ISOM_" + name.upper())
    options = [
        override,
        str(ROOT / "sidecar/vendor/ffmpeg" / (name + ".exe")),
        str(ROOT.parent.parent / "shorts-studio/assets/tools" / (name + ".exe")),
        r"H:\Agent\Auto Project\shorts-studio\assets\tools" + "\\" + name + ".exe",
        shutil.which(name),
    ]
    for p in options:
        if p and (Path(p).is_file() or shutil.which(p)):
            return str(Path(p).resolve()) if Path(p).is_file() else p
    return name
def request(origin, path, token, timeout=10):
    req=urllib.request.Request(origin+path,headers={"Authorization":"Bearer "+token})
    with OPENER.open(req,timeout=timeout) as response:
        return response.read()
def open_browser(url):
    if os.name=="nt":
        # Open a visible new browser window rather than relying on a possibly stale default handler.
        choices=[os.environ.get("ISOM_BROWSER_EXE")]
        for base in (os.environ.get("PROGRAMFILES"),os.environ.get("PROGRAMFILES(X86)"),os.environ.get("LOCALAPPDATA")):
            if base:
                choices.extend([str(Path(base)/"Google/Chrome/Application/chrome.exe"),str(Path(base)/"Microsoft/Edge/Application/msedge.exe")])
        for exe in choices:
            if exe and Path(exe).is_file():
                try:
                    subprocess.Popen([exe,"--new-window",url],cwd=ROOT,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
                    return True
                except OSError:continue
        try:os.startfile(url);return True
        except OSError:return False
    return bool(webbrowser.open(url,new=1))
def check_browser_session(origin,token):
    jar=http.cookiejar.CookieJar()
    client=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPCookieProcessor(jar))
    req=urllib.request.Request(origin+"/api/session/bootstrap",data=b"{}",headers={"Authorization":"Bearer "+token,"X-Isom-Client":"web","Origin":origin,"Content-Type":"application/json"},method="POST")
    with client.open(req,timeout=10) as r:body=json.load(r)
    route=body["data"]["route"]
    if not re.fullmatch("[a-f0-9]{32}",route):raise RuntimeError("브라우저 연결 정보 오류")
    request=urllib.request.Request(origin+"/isom-"+route+"/api/session/status",headers={"X-Isom-Client":"web"})
    with client.open(request,timeout=10) as r:
        if not json.load(r).get("ok"):raise RuntimeError("브라우저 연결 갱신 실패")
def allocate():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        return sock.getsockname()[1]
def read_health(origin,token):
    obj=json.loads(request(origin,"/health",token))
    if not obj.get("ok"):raise RuntimeError("Health check did not succeed")
    return obj["data"]
def log_data(data_dir):
    log_dir=data_dir/"logs";log_dir.mkdir(exist_ok=True,parents=True)
    return log_dir/"isom-startup.log"
def run(check=False):
    if not APP.is_file() or not (DIST/"index.html").is_file():
        raise RuntimeError("프로그램 파일이 누락되었습니다. 전체 폴더를 압축 해제한 후 실행하세요.")
    if check:
        data=Path(tempfile.mkdtemp(prefix="isom-launch-check-"))
    else:
        data=data_root(ROOT).resolve()
    data.mkdir(parents=True,exist_ok=True)
    log_path=log_data(data)
    ffmpeg=executable("ffmpeg");ffprobe=executable("ffprobe")
    port=allocate();token=secrets.token_hex(32);origin=f"http://127.0.0.1:{port}"
    env={**os.environ,"SIDECAR_PORT":str(port),"SIDECAR_TOKEN":token,"ISOM_DATA_DIR":str(data),
         "ISOM_FFMPEG":ffmpeg,"ISOM_FFPROBE":ffprobe,"PYTHONUTF8":"1","ISOM_LAUNCHER_PID":str(os.getpid())}
    child=None
    lock_handle=None
    locked=False
    reopen=data/"reopen.request"
    try:
        if not check and os.name=="nt":
            import msvcrt
            lock_handle=(data/"launcher.lock").open("a+b")
            try:
                lock_handle.seek(0);msvcrt.locking(lock_handle.fileno(),msvcrt.LK_NBLCK,1);locked=True
            except OSError:
                # No credential/port is stored. The current launcher receives a request to open its own authenticated URL.
                reopen.touch(exist_ok=True)
                print("이미 실행 중인 Isom Studio에 브라우저 다시 열기를 요청했습니다.",flush=True)
                return 0
            reopen.unlink(missing_ok=True)
        with log_path.open("a",encoding="utf-8") as log:
            log.write("\n=== "+datetime.now().isoformat()+" Isom Studio startup ===\n")
            log.write("Python: "+sys.version.split()[0]+"\n")
            log.write("App files: present; ffmpeg resolved: "+str(bool(Path(ffmpeg).is_file() or shutil.which(ffmpeg)))+"\n")
            log.flush()
            kwargs={"creationflags":subprocess.CREATE_NO_WINDOW} if os.name=="nt" else {}
            child=subprocess.Popen([sys.executable,"-u",str(APP)],cwd=ROOT,env=env,stdout=log,stderr=log,stdin=subprocess.DEVNULL,**kwargs)
            health=None
            for _ in range(120):
                if child.poll() is not None:
                    raise RuntimeError(f"Python 서버가 종료되었습니다 (코드 {child.returncode}). 로그: {log_path}")
                try:
                    health=read_health(origin,token);break
                except (OSError,ValueError,RuntimeError):
                    time.sleep(.1)
            if health is None:raise RuntimeError(f"로컬 서버 시작 시간 초과. 로그: {log_path}")
            log.write("Health: OK; checking HTML\n");log.flush()
            page=request(origin,"/",token).decode("utf-8")
            if "Isom Studio" not in page:raise RuntimeError("대시보드 화면을 확인하지 못했습니다")
            assets=re.findall(r'(?:src|href)="(\./assets/[^"]+)"',page)
            if not assets:raise RuntimeError("화면의 빌드 파일이 없습니다")
            log.write("HTML: OK; checking compiled assets\n");log.flush()
            for a in assets:
                log.write("Checking "+a+"\n");log.flush()
                if not request(origin,"/"+a.removeprefix("./"),token):raise RuntimeError("화면 리소스 로딩 실패")
            log.write("Assets: OK; checking projects\n");log.flush()
            projects=json.loads(request(origin,"/api/projects",token))
            if not projects.get("ok"):raise RuntimeError("프로젝트 데이터 확인 실패")
            check_browser_session(origin,token)
            log.write("Health: OK; dashboard: OK; compiled assets: "+str(len(assets))+"; project API: OK; browser session: OK\n")
            log.flush()
            print("Isom Studio "+str(health.get("version",""))+" - 실행 준비 완료",flush=True)
            print("서버 / 화면 파일 / 프로젝트 API / 브라우저 연결: 정상",flush=True)
            print("FFmpeg: "+("준비됨" if health.get("ffmpeg") else "미설치 (화면은 실행 가능, MP4 렌더에는 필요)"),flush=True)
            if "downloader" in health:
                print("원본 받기: "+("yt-dlp · Node 준비됨" if health["downloader"] and health.get("javascript") else "yt-dlp 또는 Node 확인 필요"),flush=True)
            if check:
                browser=json.loads(request(origin,"/api/collect/browser/diagnose",token,22))["data"]
                print("검색 브라우저: "+browser["message"],flush=True)
                log.write("Search browser: "+browser["code"]+"\n")
                log.flush()
                if not browser["ready"]:
                    print("검색 브라우저 점검 실패",flush=True)
                    return 1
            print("로그: "+str(log_path),flush=True)
            if check:
                print("CHECK PASSED",flush=True)
                return 0
            url=origin+"/#token="+token
            print("\n브라우저가 자동으로 열리지 않으면 아래 주소를 이 PC의 브라우저에 붙여넣으세요.",flush=True)
            print(url,flush=True)
            print("이 창을 닫으면 Isom Studio 서버도 종료됩니다.\n",flush=True)
            if not open_browser(url):print("자동 브라우저 실행 실패. 위 주소를 직접 열어 주세요.",flush=True)
            log.write("Browser window launch requested\n");log.flush()
            while child.poll() is None:
                if reopen.is_file():
                    reopen.unlink(missing_ok=True)
                    open_browser(url)
                    log.write("Browser reopen requested\n");log.flush()
                time.sleep(.5)
            return child.returncode or 0
    finally:
        if child is not None and child.poll() is None:
            child.terminate()
            try:child.wait(timeout=5)
            except subprocess.TimeoutExpired:child.kill();child.wait()
        if lock_handle:
            if locked:
                with contextlib.suppress(OSError):
                    reopen.unlink(missing_ok=True)
                    lock_handle.seek(0);msvcrt.locking(lock_handle.fileno(),msvcrt.LK_UNLCK,1)
            lock_handle.close()
if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--check",action="store_true",help="Verify startup and compiled UI without opening a browser.")
    args=parser.parse_args()
    try:sys.exit(run(args.check))
    except KeyboardInterrupt:sys.exit(0)
    except Exception as exc:
        print("실행 오류: "+str(exc),file=sys.stderr,flush=True)
        sys.exit(1)
