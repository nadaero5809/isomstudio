"""Find automatically downloadable videos with explicit reuse licenses."""
import html
import json
import re
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

API="https://commons.wikimedia.org/w/api.php"
MAX_BYTES=55*1024*1024
LICENSES={"CC0":"https://creativecommons.org/publicdomain/zero/1.0/",
          "Public domain":"https://creativecommons.org/publicdomain/mark/1.0/",
          "CC BY 4.0":"https://creativecommons.org/licenses/by/4.0/"}
FORMATS={"video/webm":".webm","video/mp4":".mp4"}
USER_AGENT="IsomStudio/0.17 (local video editor; Wikimedia Commons media search)"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


def license_of(metadata):
    label=metadata.get("LicenseShortName",{}).get("value","")
    address=metadata.get("LicenseUrl",{}).get("value","")
    if label=="CC0" and address.rstrip("/") in ("https://creativecommons.org/publicdomain/zero/1.0","http://creativecommons.org/publicdomain/zero/1.0"):
        return label,LICENSES[label]
    if label=="CC BY 4.0" and address.rstrip("/") in ("https://creativecommons.org/licenses/by/4.0","http://creativecommons.org/licenses/by/4.0"):
        return label,LICENSES[label]
    # Some public-domain records have special conditions. Accept only the explicit Public Domain Mark.
    if label=="Public domain" and address.rstrip("/") in ("https://creativecommons.org/publicdomain/mark/1.0","http://creativecommons.org/publicdomain/mark/1.0"):
        return label,LICENSES[label]
    return None


def media_address(url):
    p=urlsplit(url)
    return p.scheme=="https" and p.netloc=="upload.wikimedia.org" and p.path.startswith("/wikipedia/commons/") and not p.query and not p.fragment


def search(query):
    params={"action":"query","generator":"search","gsrsearch":query+" filetype:video","gsrnamespace":6,
            "gsrlimit":24,"prop":"imageinfo","iiprop":"url|mime|size|extmetadata","iiextmetadatalanguage":"en",
            "iiextmetadatafilter":"LicenseShortName|LicenseUrl|Artist|Attribution|Restrictions|Credit","format":"json","formatversion":2}
    opener=build_opener(NoRedirect())
    with opener.open(Request(API+"?"+urlencode(params),headers={"User-Agent":USER_AGENT}),timeout=15) as res:
        raw=res.read(2*1024*1024+1)
    if len(raw)>2*1024*1024:raise ValueError("Commons 검색 응답이 너무 큽니다.")
    data=json.loads(raw)
    if "error" in data:raise ValueError("Commons 검색 요청이 거절됐습니다.")
    pages=sorted(data.get("query",{}).get("pages",[]),key=lambda row:row.get("index",999))
    rows=[]
    for page in pages:
        info=(page.get("imageinfo") or [{}])[0]
        extra=info.get("extmetadata",{})
        url=info.get("url","")
        title=page.get("title","")
        license_info=license_of(extra)
        if (not license_info or info.get("mime") not in FORMATS or not 0<info.get("size",0)<=MAX_BYTES
                or not title.startswith("File:") or not media_address(url)):
            continue
        if extra.get("Restrictions",{}).get("value"):continue
        credit=extra.get("Attribution",{}).get("value") or extra.get("Artist",{}).get("value","")
        author=html.unescape(re.sub(r"<[^>]+>"," ",credit))
        if license_info[0]=="CC BY 4.0" and not author.strip():continue
        rows.append({"title":title[5:][:160],"url":"https://commons.wikimedia.org/wiki/"+quote(title.replace(" ","_"),safe=":"),
                     "download":url,"ext":FORMATS[info["mime"]],"author":" ".join(author.split())[:160],
                     "license":license_info[0],"licenseUrl":license_info[1]})
    return rows


def download(row,target):
    if not media_address(row["download"]):raise ValueError("Commons 파일 주소가 올바르지 않습니다.")
    opener=build_opener(NoRedirect())
    with opener.open(Request(row["download"],headers={"User-Agent":USER_AGENT}),timeout=20) as response, target.open("wb") as file:
        remaining=MAX_BYTES
        while chunk:=response.read(min(1024*1024,remaining+1)):
            remaining-=len(chunk)
            if remaining<0:raise ValueError("영상 파일 크기가 제한을 넘었습니다.")
            file.write(chunk)
