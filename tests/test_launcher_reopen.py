import os,sys,time,subprocess,tempfile,urllib.request,json,socket
from pathlib import Path
root=Path(__file__).resolve().parents[1]
data=Path(tempfile.mkdtemp(prefix="isom-reopen-test-"))
mark=data/"opened.txt"
env={**os.environ,"ISOM_DATA_DIR":str(data),"PYTHONUTF8":"1"}
code=r"""
import sys,os
from pathlib import Path
from urllib.parse import urlsplit
sys.path.insert(0,'tools')
import launch_web
def fake_open(url):
    with (Path(os.environ['ISOM_DATA_DIR'])/'opened.txt').open('a') as f:
        f.write(str(urlsplit(url).port)+'\n')
    return True
launch_web.open_browser=fake_open
sys.exit(launch_web.run(False))
"""
first=subprocess.Popen([sys.executable,"-c",code],cwd=root,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
port=None
try:
    for _ in range(100):
        if first.poll() is not None:raise RuntimeError("launcher failed")
        if mark.exists() and mark.read_text().strip():break
        time.sleep(.1)
    else:raise RuntimeError("first browser open timeout")
    port=int(mark.read_text().splitlines()[0])
    second=subprocess.run([sys.executable,"-c",code],cwd=root,env=env,capture_output=True,timeout=12)
    assert second.returncode==0,second.stderr
    for _ in range(50):
        if len(mark.read_text().splitlines())>=2:break
        time.sleep(.1)
    else:raise RuntimeError("reopen signal not observed")
    assert mark.read_text().splitlines()==[str(port),str(port)]
    assert first.poll() is None
    print("Single-instance launcher: second start reopens existing browser; no separate server started.")
finally:
    first.terminate();first.wait(timeout=5)
    if port:
        for _ in range(50):
            with socket.socket() as sock:
                sock.settimeout(.1)
                if sock.connect_ex(("127.0.0.1",port))!=0:break
            time.sleep(.1)
        else:raise RuntimeError("launcher child did not stop")
        print("Launcher owner exit: its sidecar stopped.")
