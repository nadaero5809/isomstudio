"""User-selected workspace data, isolated from installation files and credentials."""
import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from pathlib import Path


def registry(root):
    base=Path(os.environ.get("LOCALAPPDATA") or Path.home())/"Isom Studio"/"Locations"
    name=hashlib.sha256(os.path.normcase(str(root.resolve())).encode()).hexdigest()[:24]
    return Path(os.environ.get("ISOM_STORAGE_CONFIG") or base/(name+".json"))


def data_root(root):
    override=os.environ.get("ISOM_DATA_DIR")
    if override:return Path(override).resolve()
    try:
        selected=Path(json.loads(registry(root).read_text(encoding="utf-8"))["data"])
        if selected.is_absolute() and selected.is_dir():return selected
    except (OSError,ValueError,TypeError,KeyError):pass
    return root/"data"


def move_data(root,source,value,progress):
    if not isinstance(value,str) or not value.strip():
        raise ValueError("옮길 저장 폴더를 선택하세요.")
    requested=Path(value.strip())
    if not requested.is_absolute():raise ValueError("절대 경로의 폴더를 선택하세요.")
    target=requested.resolve()
    if target==source or target.is_relative_to(source) or source.is_relative_to(target):
        raise ValueError("현재 데이터 폴더와 겹치지 않는 위치를 선택하세요.")
    if not target.parent.is_dir() or target.exists() and (not target.is_dir() or any(target.iterdir())):
        raise ValueError("상위 경로가 존재하는 새 폴더 또는 빈 폴더를 선택하세요.")
    skip={"app.db","app.db-wal","app.db-shm","search-browser","electron-profile","launcher.lock","engine.lock","reopen.request"}
    files=[]
    for candidate in source.rglob("*"):
        relative=candidate.relative_to(source)
        if relative.parts[0] not in skip and candidate.is_file() and not candidate.is_symlink():
            if candidate.resolve().is_relative_to(source):
                files.append((candidate,relative,candidate.stat().st_size))
    size=sum(size for _,_,size in files)
    if shutil.disk_usage(target.parent).free<size+(source/"app.db").stat().st_size+32*1024**2:
        raise ValueError("새 드라이브의 여유 공간이 부족합니다.")
    config=registry(root)
    config.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".isom-copy-",dir=target.parent) as scratch:
        staged=Path(scratch)/"data"
        staged.mkdir()
        done=0
        for file,relative,length in files:
            destination=staged/relative
            destination.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(file,destination)
            if destination.stat().st_size!=length:raise ValueError("복사된 파일 크기가 맞지 않습니다.")
            done+=length
            progress(round(95*done/max(1,size)))
        with closing(sqlite3.connect(source/"app.db")) as original,closing(sqlite3.connect(staged/"app.db")) as copied:
            original.backup(copied)
            if copied.execute("PRAGMA quick_check").fetchone()[0]!="ok":
                raise ValueError("복사한 데이터베이스 검사에 실패했습니다.")
            for pid,path in copied.execute("SELECT project_id,path FROM renders"):
                rel=Path("projects")/pid/path
                if (source/rel).is_file() and not (staged/rel).is_file():
                    raise ValueError("복사된 완성 MP4를 찾을 수 없습니다.")
        sqlite3_path=staged/"app.db"
        if not sqlite3_path.is_file():raise ValueError("복사된 데이터베이스가 없습니다.")
        progress(99)
        if target.exists():target.rmdir()
        os.replace(staged,target)
        with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=config.parent,delete=False) as output:
            temporary=Path(output.name)
            json.dump({"data":str(target)},output)
        try:os.replace(temporary,config)
        finally:temporary.unlink(missing_ok=True)
    progress(100)
    return str(target)


def pick_folder():
    if os.name!="nt":raise ValueError("Windows에서 폴더를 선택할 수 있습니다.")
    script=("$ErrorActionPreference='Stop'; Add-Type -AssemblyName System.Windows.Forms; "
            "[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
            "$d=New-Object Windows.Forms.FolderBrowserDialog; "
            "try { if ($d.ShowDialog() -eq 'OK') { [Console]::WriteLine($d.SelectedPath) } } finally { $d.Dispose() }")
    result=subprocess.run(["powershell.exe","-NoProfile","-STA","-Command",script],
        capture_output=True,encoding="utf-8",errors="replace",timeout=180,
        creationflags=subprocess.CREATE_NO_WINDOW)
    if result.returncode:raise ValueError("Windows 폴더 선택 창을 열지 못했습니다.")
    return result.stdout.strip()


if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(data_root(Path(sys.argv[1])))
