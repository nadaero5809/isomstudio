"""Generate the original background music used by the default shorts presets."""
import math
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import wave
from array import array

TRACKS = {
    "animal": ("soft-steps", "가벼운 발걸음", 105, (60, 64, 67, 69, 67, 64, 62, 67)),
    "funny": ("playful-hop", "통통 튀는 장면", 124, (60, 67, 64, 72, 65, 69, 62, 67)),
    "viral": ("bright-motion", "경쾌한 움직임", 115, (62, 66, 69, 74, 71, 69, 66, 64)),
}
EXTENSIONS={".mp3",".wav",".m4a"}
DEFAULT={"mode":"default","track":"","volume":.24}


def options(data):
    if not isinstance(data,dict) or data.get("mode") not in ("default","random","track","none"):
        raise ValueError("배경음악 방식을 선택하세요.")
    track=data.get("track","")
    volume=data.get("volume",.24)
    if not isinstance(track,str) or not re.fullmatch(r"(?:[a-f0-9]{20})?",track):
        raise ValueError("배경음악을 다시 선택하세요.")
    if type(volume) not in (int,float) or not 0<=volume<=1:
        raise ValueError("배경음악 볼륨은 0~100%입니다.")
    return {"mode":data["mode"],"track":track,"volume":volume}


def entries(folder):
    folder.mkdir(parents=True,exist_ok=True)
    return {hashlib.sha256(file.name.encode()).hexdigest()[:20]:file
            for file in sorted(folder.iterdir()) if file.is_file() and file.suffix.lower() in EXTENSIONS
            and file.resolve().parent==folder.resolve()}


def probe(file,ffprobe):
    result=subprocess.run([ffprobe,"-v","error","-select_streams","a:0","-show_entries",
        "stream=codec_type:format=duration","-of","json",str(file)],capture_output=True,timeout=12,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name=="nt" else 0)
    try:
        data=json.loads(result.stdout)
        duration=float(data["format"]["duration"])
        if result.returncode or not data["streams"] or not 0<duration<=7200:raise ValueError()
        return round(duration,2)
    except (KeyError,TypeError,ValueError):
        raise ValueError("재생 가능한 MP3, WAV, M4A 파일을 선택하세요.") from None


def library(folder,ffprobe):
    tracks=[]
    for key,file in list(entries(folder).items())[:150]:
        try:duration=probe(file,ffprobe)
        except (ValueError,OSError,subprocess.SubprocessError):continue
        tracks.append({"id":key,"name":file.stem,"duration":duration})
    return tracks


def select(project,folder,ffprobe,category,settings,previous=None):
    mode=settings["mode"]
    if mode=="none":return None,None
    if mode=="track" and previous and settings["track"]==previous.get("id") and (project/previous["path"]).is_file():
        return {**previous,"volume":settings["volume"]},None
    fallback=None
    if mode in ("track","random"):
        candidates=entries(folder)
        track=settings["track"] if mode=="track" else secrets.choice(list(candidates)) if candidates else ""
        file=candidates.get(track)
        if file:
            try:
                probe(file,ffprobe)
                with file.open("rb") as stream:
                    digest=hashlib.file_digest(stream,"sha256").hexdigest()[:20]
                relative=f"media/bgm-{digest}{file.suffix.lower()}"
                target=project/relative
                target.parent.mkdir(exist_ok=True)
                if not target.is_file():
                    temporary=target.with_suffix(".part")
                    try:
                        shutil.copyfile(file,temporary)
                        os.replace(temporary,target)
                    finally:temporary.unlink(missing_ok=True)
                return {"id":track,"title":file.stem,"path":relative,"volume":settings["volume"]},None
            except (OSError,ValueError,subprocess.SubprocessError):pass
        fallback="선택한 BGM을 사용할 수 없어 기본 음악을 사용합니다."
    return {**prepare(project,category),"volume":settings["volume"]},fallback


def apply(timeline,music):
    tracks=timeline["tracks"]
    tracks[:]=[track for track in tracks if track["id"]!="music"]
    if music:
        tracks.append({"id":"music","kind":"audio","index":len(tracks),"clips":[
            {"id":"bgm","kind":"audio","start":0,"duration":timeline["duration"],"enabled":True,
             "source":{"path":music["path"]},"volume":music["volume"]}]})


def prepare(project_dir, category):
    track_id, title, bpm, notes = TRACKS.get(category, TRACKS["animal"])
    relative = f"media/bgm-{track_id}-1.wav"
    destination = project_dir / relative
    if not destination.is_file():
        destination.parent.mkdir(exist_ok=True)
        temporary = destination.with_suffix(".tmp")
        rate = 24000
        beat = int(rate * 60 / bpm)
        samples = array("h")
        for index, note in enumerate(notes):
            frequency = 440 * 2 ** ((note - 69) / 12)
            bass = 440 * 2 ** ((notes[index // 2 * 2] - 24 - 69) / 12)
            for sample in range(beat):
                t = sample / rate
                envelope = min(1, t * 70, (beat - sample) / (rate * .035)) * math.exp(-t * 5)
                melody = math.sin(2 * math.pi * frequency * t) + .19 * math.sin(4 * math.pi * frequency * t)
                low = math.sin(2 * math.pi * bass * t)
                samples.append(round((melody * .45 + low * .28) * envelope * 24000))
        try:
            with wave.open(str(temporary), "wb") as output:
                output.setparams((1, 2, rate, 0, "NONE", "not compressed"))
                output.writeframes(samples.tobytes())
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
    return {"id":track_id,"title":title,"path":relative,"source":"Isom Studio 기본 합성음","volume":.24}
