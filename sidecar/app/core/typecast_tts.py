"""Typecast voice catalog and WAV synthesis for Korean narration."""
import json
import os
import re
import threading
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener

from collect.providers import NoRedirect
from .credential_store import TYPECAST_KEY

ORIGIN = "https://api.typecast.ai"
MODEL = "ssfm-v30"
VOICE_ID = re.compile(r"(?:tc|uc)_[a-zA-Z0-9_-]{1,96}")


def request(key, path, payload=None):
    headers = {"X-API-KEY": key, "Accept": "application/json" if payload is None else "audio/wav"}
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    limit = 4 * 1024**2 if body is None else 24 * 1024**2
    try:
        with build_opener(NoRedirect()).open(Request(ORIGIN + path, data=body, headers=headers), timeout=30) as response:
            raw = response.read(limit + 1)
    except HTTPError as error:
        status = error.code
        error.close()
        messages = {
            401: "타입캐스트 API 키를 확인하세요.",
            402: "타입캐스트 크레딧 또는 이용 요금제를 확인하세요.",
            403: "타입캐스트 API 접근 권한을 확인하세요.",
            404: "타입캐스트에서 선택한 음성을 사용할 수 없습니다.",
            429: "타입캐스트 요청 한도에 도달했습니다. 잠시 뒤 다시 시도하세요.",
        }
        raise ValueError(messages.get(status, f"타입캐스트 요청에 실패했습니다 (HTTP {status}).")) from None
    except (OSError, URLError):
        raise ValueError("타입캐스트 서버에 연결하지 못했습니다.") from None
    if not raw or len(raw) > limit:
        raise ValueError("타입캐스트 응답이 비어 있거나 너무 큽니다.")
    return raw


def load_voices(key):
    try:
        payload = json.loads(request(key, "/v3/voices?model=" + MODEL))
    except (json.JSONDecodeError, UnicodeError):
        raise ValueError("타입캐스트 음성 목록을 읽지 못했습니다.") from None
    if not isinstance(payload, list):
        raise ValueError("타입캐스트 음성 목록을 읽지 못했습니다.")
    voices = {}
    for voice in payload:
        if not isinstance(voice, dict):
            continue
        ident, names, models = voice.get("voice_id"), voice.get("voice_name"), voice.get("models")
        if not isinstance(ident, str) or not VOICE_ID.fullmatch(ident) or not isinstance(names, dict):
            continue
        if not isinstance(models, list) or not any(isinstance(model, dict) and model.get("version") == MODEL for model in models):
            continue
        name = names.get("kor") or names.get("eng")
        if isinstance(name, str) and name.strip():
            voices[ident] = {"id": ident, "name": name.strip()[:80], "model": MODEL}
    if not voices:
        raise ValueError("타입캐스트에서 사용할 수 있는 음성을 찾지 못했습니다.")
    return list(voices.values())


class Typecast:
    def __init__(self, store):
        self.store = store
        self.lock = threading.RLock()
        self.registered = ""
        self.catalog = None

    def restore(self):
        self.registered = self.store.load(TYPECAST_KEY)

    def active_key(self):
        return self.registered or os.environ.get("ISOM_TYPECAST_API_KEY", "").strip()

    def status(self):
        with self.lock:
            key = self.active_key()
            source = ("saved" if self.store.available else "session") if self.registered else "environment" if key else None
            return {"configured": bool(key), "masked": ("••••" + (key[-4:] if len(key) > 8 else "")) if key else "", "source": source}

    def configure(self, value):
        if not isinstance(value, str):
            raise ValueError("타입캐스트 API 키를 입력하세요.")
        key = value.strip()
        if key and (len(key) > 512 or not re.fullmatch(r"[!-~]+", key)):
            raise ValueError("타입캐스트 API 키 형식을 확인하세요.")
        with self.lock:
            voices = load_voices(key) if key else None
            self.store.save(TYPECAST_KEY, key)
            self.registered = key
            self.catalog = (key, time.monotonic(), voices) if voices is not None else None
            return self.status()

    def voices(self, *, refresh=False):
        with self.lock:
            key = self.active_key()
            if not key:
                raise ValueError("설정의 TTS · 타입캐스트에서 API 키를 먼저 연결하세요.")
            if not refresh and self.catalog and self.catalog[0] == key and time.monotonic() - self.catalog[1] < 600:
                return self.catalog[2]
            voices = load_voices(key)
            self.catalog = (key, time.monotonic(), voices)
            return voices

    def voice(self, ident):
        voice = next((entry for entry in self.voices() if entry["id"] == ident), None)
        if not voice:
            raise ValueError("타입캐스트 음성 목록에서 목소리를 다시 선택하세요.")
        return voice

    def synthesize(self, text, voice):
        with self.lock:
            key = self.active_key()
        if not key:
            raise ValueError("타입캐스트 API 키가 해제되었습니다. 설정에서 다시 연결하세요.")
        if not 0 < len(text) <= 2000:
            raise ValueError("타입캐스트 내레이션은 2,000자 이하여야 합니다.")
        raw = request(key, "/v1/text-to-speech", {
            "voice_id": voice["id"], "model": voice["model"], "text": text,
            "language": "kor", "output": {"audio_format": "wav"},
        })
        if len(raw) <= 44 or raw[:4] != b"RIFF" or raw[8:12] != b"WAVE":
            raise ValueError("타입캐스트가 올바른 WAV 음원을 반환하지 않았습니다.")
        return raw
