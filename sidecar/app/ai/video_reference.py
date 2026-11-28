"""Sample local product video frames for a user-requested visual search."""
import math
import os
import subprocess
import tempfile
from pathlib import Path

FRAME_LIMIT = 1024 * 1024


def identify_from_video(ffmpeg, video, duration, identify):
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("분석할 영상의 재생 길이를 확인할 수 없습니다.")
    offsets = sorted({round(duration * fraction, 3) for fraction in (0.10, 0.40, 0.75)})
    with tempfile.TemporaryDirectory(prefix="isom-video-reference-") as directory:
        frames = []
        for index, offset in enumerate(offsets):
            path = Path(directory) / f"frame-{index}.jpg"
            command = [
                ffmpeg, "-nostdin", "-v", "error", "-protocol_whitelist", "file",
                "-format_whitelist", "mov,matroska,webm", "-ss", str(offset), "-i", str(video),
                "-map", "0:v:0", "-frames:v", "1", "-vf",
                "scale=896:896:force_original_aspect_ratio=decrease,setsar=1", "-q:v", "4", str(path),
            ]
            try:
                run = subprocess.run(command, capture_output=True, timeout=12,
                                     creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
            except (OSError, subprocess.TimeoutExpired):
                raise ValueError("영상에서 분석용 장면을 읽지 못했습니다.") from None
            if not run.returncode and path.is_file() and 0 < path.stat().st_size <= FRAME_LIMIT:
                frames.append(path)
        if not frames:
            raise ValueError("분석할 영상 장면을 읽지 못했습니다. 다른 파일이나 상품명을 사용하세요.")
        return {**identify(frames), "frameCount":len(frames)}
