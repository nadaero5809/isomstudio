"""Explicit YouTube uploads using an OAuth access token supplied to the sidecar."""
import json
import os
import re
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

UPLOAD_URL="https://www.googleapis.com/upload/youtube/v3/videos?part=snippet,status&uploadType=resumable"
CHANNEL_URL="https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true&maxResults=2"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


class UploadUncertain(ValueError):
    pass


def token():
    return os.environ.get("ISOM_YOUTUBE_OAUTH_TOKEN","").strip()


def channel(access_token):
    if not access_token:
        raise ValueError("YouTube OAuth 연결이 필요합니다.")
    request=Request(CHANNEL_URL,headers={"Authorization":"Bearer "+access_token})
    try:
        with build_opener(NoRedirect()).open(request,timeout=15) as response:
            data=json.loads(response.read(16384))
        results=data["items"]
        if len(results)==1 and re.fullmatch(r"UC[A-Za-z0-9_-]{22}",results[0]["id"]):
            return {"id":results[0]["id"],"title":str(results[0]["snippet"]["title"])[:120]}
    except (OSError,ValueError,KeyError,TypeError):
        raise ValueError("YouTube 채널을 확인하지 못했습니다. OAuth 만료와 채널 조회 권한을 확인하세요.") from None
    raise ValueError("OAuth 토큰에 연결된 YouTube 채널 한 개를 확인해야 합니다.")


def upload(access_token,file,title,description,publish_at,made_for_kids):
    size=file.stat().st_size
    when=datetime.fromisoformat(publish_at)
    if when<datetime.now(timezone.utc)+timedelta(minutes=20):
        raise ValueError("예약 공개는 현재 시각에서 20분 이상 남아 있어야 합니다. 예약을 다시 정하세요.")
    status={"privacyStatus":"private","publishAt":publish_at,"selfDeclaredMadeForKids":made_for_kids}
    body=json.dumps({"snippet":{"title":title,"description":description},"status":status},ensure_ascii=False).encode()
    auth={"Authorization":"Bearer "+access_token}
    opener=build_opener(NoRedirect())
    request=Request(UPLOAD_URL,data=body,headers={**auth,"Content-Type":"application/json",
                    "X-Upload-Content-Type":"video/mp4","X-Upload-Content-Length":str(size)},method="POST")
    try:
        with opener.open(request,timeout=30) as response:
            target=urlsplit(response.headers.get("Location",""))
    except HTTPError as e:
        raise ValueError(f"YouTube가 업로드 준비를 거절했습니다. HTTP {e.code}") from None
    except (URLError,TimeoutError,ValueError):
        raise ValueError("YouTube 업로드 연결에 실패했습니다.") from None
    if (target.scheme!="https" or target.hostname not in ("www.googleapis.com","youtube.googleapis.com")
            or target.netloc!=target.hostname or target.path!="/upload/youtube/v3/videos"):
        raise ValueError("YouTube 업로드 주소를 확인하지 못했습니다.")
    with file.open("rb") as stream:
        request=Request(target.geturl(),data=stream,headers={**auth,"Content-Type":"video/mp4",
                        "Content-Length":str(size),"Content-Range":f"bytes 0-{size-1}/{size}"},method="PUT")
        try:
            with opener.open(request,timeout=120) as response:
                result=json.loads(response.read(65536))
            ident=result["id"]
            if not re.fullmatch(r"[A-Za-z0-9_-]{11}",ident):
                raise ValueError("invalid video id")
        except (OSError,ValueError,KeyError,TypeError):
            raise UploadUncertain("YouTube 응답을 확인하지 못했습니다. YouTube Studio에서 업로드 결과를 확인하세요.") from None
    received=result.get("status",{}).get("publishAt")
    try:
        confirmed=bool(received) and datetime.fromisoformat(received)==when
    except (ValueError,TypeError):confirmed=False
    return {"videoId":ident,"confirmed":confirmed}
