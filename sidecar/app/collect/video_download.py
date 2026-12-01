"""Fetch public video files through a bounded, local downloader process."""
import os
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

from .providers import ProviderError
from .public_search import normalize_link
from .seller_pages import parse_product

MAX_BYTES = 250 * 1024**2
EXTRACTOR_PLATFORMS = {"유튜브", "틱톡", "인스타", "더우인", "샤오홍슈"}
SUPPORTED = EXTRACTOR_PLATFORMS | {"타오바오"}
CONTAINERS = {".mp4", ".webm", ".mkv", ".mov"}


class DownloadError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def tool(root, name, variable):
    override = os.environ.get(variable)
    if override:
        return shutil.which(override) or (override if Path(override).is_file() else None)
    directories=[root / "sidecar/vendor/download", root / "sidecar/vendor/browser"]
    for location in (root.parent,root.parent.parent,root.parent.parent.parent):
        directories+= [location / "shorts-studio/assets/tools",
                       location / "Isom-Studio-Portable-v0.15.0/sidecar/vendor/download",
                       location / "Isom-Studio-Portable-v0.15.0/sidecar/vendor/browser"]
    for folder in directories:
        candidate = folder / (name + ".exe")
        if candidate.is_file():
            return str(candidate)
    return shutil.which(name)


def status(root):
    return {"downloader": bool(tool(root, "yt-dlp", "ISOM_YTDLP")),
            "javascript": bool(tool(root, "node", "ISOM_NODE"))}


def failure(output):
    error = output.lower()
    if any(word in error for word in ("sign in", "log in", "login required", "requiring login", "login cookies", "fresh cookies", "private video", "captcha")):
        return DownloadError("login", "로그인 또는 사이트 확인이 필요한 원본")
    if any(word in error for word in ("drm", "http error 403", "http error 429", "geo-restricted", "not available in your country")):
        return DownloadError("blocked", "플랫폼이 이 원본의 접근을 제한했습니다")
    if any(word in error for word in ("winerror 10013", "connection", "timed out", "certificate", "getaddrinfo", "http error 5")):
        return DownloadError("network", "영상 서버에 연결하지 못했습니다")
    if any(word in error for word in ("file is larger", "max-filesize", "larger than")):
        return DownloadError("size", "영상이 250MB 한도를 초과합니다")
    if "unsupported url" in error:
        return DownloadError("unsupported", "이 상세 링크 형식은 자동으로 받을 수 없습니다")
    if "no supported javascript runtime" in error or "unable to solve challenge" in error:
        return DownloadError("tool", "YouTube 영상을 읽을 Node 또는 yt-dlp JS 구성 요소를 확인하세요")
    return DownloadError("unavailable", "받을 수 있는 영상 형식을 찾지 못했습니다")


def download(root, ffmpeg, item, directory, cancelled=lambda: False):
    platform = item["platform"]
    link = normalize_link(platform, item["url"]) if platform in EXTRACTOR_PLATFORMS else None
    if not link:
        raise DownloadError("unsupported", "자동으로 받을 수 있는 상세 영상 링크가 아닙니다")
    binary = tool(root, "yt-dlp", "ISOM_YTDLP")
    node = tool(root, "node", "ISOM_NODE")
    if not binary or (platform == "유튜브" and not node) or not (Path(ffmpeg).is_file() or shutil.which(ffmpeg)):
        raise DownloadError("tool", "yt-dlp, Node 또는 FFmpeg 실행 파일을 찾지 못했습니다")
    command = [binary, "--ignore-config", "--no-cache-dir", "--no-playlist", "--no-progress",
               "--no-plugin-dirs", "--socket-timeout", "7", "--retries", "0", "--extractor-retries", "0",
               "--fragment-retries", "0", "--max-filesize", str(MAX_BYTES),
               "--match-filter", "!is_live", "-f", "bv*[width<=1920][height<=1920]+ba/b[width<=1920][height<=1920]",
               "--merge-output-format", "mp4", "--ffmpeg-location", ffmpeg,
               "-o", str(directory / "source.%(ext)s")]
    if node:
        command += ["--js-runtimes", "node:" + node]
    command += ["--", link[0]]
    try:
        with tempfile.TemporaryFile() as log, subprocess.Popen(
                command, cwd=directory, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as child:
            try:
                deadline = time.monotonic() + 55
                while child.poll() is None:
                    if cancelled():
                        raise DownloadError("cancelled", "원본 받기가 취소됐습니다")
                    if time.monotonic() >= deadline:
                        raise DownloadError("timeout", "원본 받기 시간이 초과됐습니다")
                    if sum(size(p) for p in directory.glob("source.*")) > MAX_BYTES:
                        raise DownloadError("size", "영상이 250MB 한도를 초과합니다")
                    time.sleep(.2)
            finally:
                if child.poll() is None:
                    if os.name == "nt":
                        try:
                            subprocess.run(["taskkill", "/PID", str(child.pid), "/T", "/F"],
                                           capture_output=True, timeout=8, creationflags=subprocess.CREATE_NO_WINDOW)
                        except (OSError,subprocess.TimeoutExpired):
                            pass
                    if child.poll() is None:
                        child.kill()
                    child.wait()
            length=log.seek(0,os.SEEK_END)
            log.seek(max(0,length - 12000))
            output = log.read().decode("utf-8", "replace")
            if child.returncode:
                raise failure(output)
    except OSError as exc:
        raise DownloadError("tool", "다운로드 도구를 실행할 수 없습니다") from exc
    files = [p for p in directory.iterdir() if p.is_file() and p.stem == "source" and p.suffix in CONTAINERS]
    if len(files) != 1:
        raise failure(output)
    if not 0 < files[0].stat().st_size <= MAX_BYTES:
        raise DownloadError("size", "영상 파일이 비어 있거나 250MB 한도를 초과합니다")
    return files[0]

def download_taobao(item, directory, transport, cancelled):
    link=normalize_link("타오바오",item["url"])
    if not link:
        raise DownloadError("unsupported","타오바오 상품 상세 링크가 필요합니다")

    def check_cancelled(*_progress):
        if cancelled():
            raise DownloadError("cancelled","원본 받기가 취소됐습니다")

    check_cancelled()
    try:
        html=transport.fetch_page(link[0])
        check_cancelled()
        candidates=parse_product(html,link[0])["candidates"]
        if not candidates:
            raise DownloadError("unavailable","상품 상세에서 공개 영상 파일을 찾지 못했습니다")
        metadata=candidates[0]["metadata"]
        address=metadata["mediaUrl"]
        output=directory/("source"+Path(urlsplit(address).path).suffix.lower())
        transport.download(address,"타오바오",output,check_cancelled)
        check_cancelled()
        return output,{"sellerVideo":True,"captureMode":metadata["captureMode"],"evidence":metadata["evidence"]}
    except ProviderError as exc:
        code="blocked" if exc.state=="blocked" else "unavailable"
        raise DownloadError(code,str(exc)) from None
    except DownloadError:
        raise
    except (OSError,ValueError):
        raise DownloadError("unavailable","타오바오 상품 상세 또는 영상 파일을 확인하지 못했습니다") from None


def size(path):
    try:
        return path.stat().st_size
    except FileNotFoundError:
        return 0
