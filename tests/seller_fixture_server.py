"""Isolated integration transport. Never loaded by the release server."""
import hashlib
import hmac
import io
import os
import sys
from email.parser import BytesParser
from email.policy import default
from email.message import Message
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parent))
from api_key_fixture import use_test_dpapi_if_requested
os.environ["ISOM_CREDENTIALS_DIR"]=str(Path(os.environ["ISOM_DATA_DIR"])/"fixture-api-keys")
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"sidecar"/"app"))
use_test_dpapi_if_requested()
import main
from collect.aliexpress_affiliate import ENV_FIELDS
from collect.coupang_partners import ENV_FIELDS as COUPANG_ENV_FIELDS
from collect.providers import ProviderError
from collect import providers
from collect.seller_pages import product_url
for name in (*ENV_FIELDS, *COUPANG_ENV_FIELDS, "ISOM_AE_IMAGE_APP_SIGNATURE"):
    os.environ.pop(name, None)
class FixtureTransport:
    def fetch_page(self,url):
        platform,src,ident=product_url(url)
        if platform=="1688":raise ProviderError("blocked","테스트 접근 제한")
        if platform=="아마존":return "<title>Fixture product with no video</title>"
        if platform=="타오바오":return '<title>Fixture seller product</title><video src="https://video.alicdn.com/fixture-a.mp4"></video><video src="https://video.alicdn.com/fixture-b.mp4"></video>'
        if ident=="1005001234567896":return "<title>Fixture product with no video</title>"
        if ident=="1005001234567897":raise ProviderError("blocked","테스트 접근 제한")
        return '<title>Fixture Ali product</title><meta property="og:video" content="https://video.aliexpress-media.com/fixture-c.mp4">'
    def download(self,url,platform,dest,progress):
        path=Path(os.environ["ISOM_FIXTURE_VIDEO"])
        raw=path.read_bytes() if "invalid" not in url else b"<html>Not a video</html>"
        dest.write_bytes(raw);progress(len(raw),len(raw));return len(raw)
main.SELLER.transport=FixtureTransport()

def affiliate_fixture(params):
    fields = {key: value for key, value in params.items() if key != "sign"}
    message = "".join(key + fields[key] for key in sorted(fields))
    signature = hmac.new(b"fixture-secret", message.encode(), hashlib.sha256).hexdigest().upper()
    assert params["sign"] == signature and params["sign_method"] == "sha256"
    assert params["method"] == "aliexpress.affiliate.product.query"
    assert params["app_key"] == "fixture-key" and params["tracking_id"] == "fixture-tracking"
    assert "fixture-secret" not in fields.values()
    if params["keywords"] == "fixture permission":
        return {"error_response": {"code": "IncompleteSignature", "msg": "fixture-secret"}}
    if params["keywords"] == "fixture limit":
        return {"error_response": {"code": "ApiCallLimit", "msg": "fixture-secret"}}
    products = [
        {"product_id": 1005001234567895, "product_title": "Cordless vacuum cleaner",
         "product_video_url": "https://video.aliexpress-media.com/live-fixture.mp4"},
        {"product_id": "1005001234567896", "product_title": "Spare filter",
         "product_video_url": "https://ae01.alicdn.com/cover.jpg"},
        {"product_id": "1005001234567897", "product_title": "Portable tool",
         "product_video_url": "https://video.aliexpress-media.com/token.mp4?token=example"},
        {"product_id": "bad-url", "product_title": "Invalid product"},
    ]
    if params["keywords"] == "fixture empty":
        products = []
    return {
        "aliexpress_affiliate_product_query_response": {
            "resp_result": {"resp_code": 200, "result": {
                "current_record_count": len(products), "products": {"product": products},
            }},
        },
    }

main.AFFILIATE.transport = affiliate_fixture


def coupang_fixture(request):
    url = urlsplit(request.full_url)
    scheme, credentials = request.get_header("Authorization").split(" ", 1)
    fields = dict(field.split("=", 1) for field in credentials.split(", "))
    assert url.netloc == "api-gateway.coupang.com"
    assert url.path == "/v2/providers/affiliate_open_api/apis/openapi/products/search"
    assert scheme == "CEA" and fields["algorithm"] == "HmacSHA256" and fields["access-key"] == "fixture-coupang"
    message = fields["signed-date"] + "GET" + url.path + url.query
    assert hmac.compare_digest(fields["signature"], hmac.new(b"fixture-secret", message.encode(), hashlib.sha256).hexdigest())
    params = parse_qs(url.query)
    assert params["limit"] == ["10"]
    if params["keyword"] == ["조회 오류"]:
        return {"rCode": "1", "rMessage": "fixture-secret"}
    if params["keyword"] == ["결과 없음"]:
        return {"rCode": "0", "data": {"productData": []}}
    assert params["keyword"] == ["무선 청소기 & 패키지"]
    item = {"productId": 12345678, "productName": "판매자 영상 UI 테스트", "brand": "Acme",
            "productUrl": "https://www.coupang.com/vp/products/12345678?itemId=123&vendorItemId=456&tracking=hidden"}
    return {"rCode": "0", "data": {"productData": [
        item, item, {"productId": "22334455", "productName": "다른 상품", "productUrl": "https://untrusted.example/x"},
        {"productId": "invalid", "productName": "제외"},
    ]}}


main.COUPANG.transport = coupang_fixture


def image_search_fixture(request):
    assert request.full_url == "https://eco.taobao.com/router/rest"
    header = ("Content-Type: " + request.get_header("Content-type") + "\r\n\r\n").encode()
    parts = list(BytesParser(policy=default).parsebytes(header + request.data).iter_parts())
    fields = {}
    image = None
    for part in parts:
        name = part.get_param("name", header="Content-Disposition")
        if name == "image_file_bytes":
            image = part.get_payload(decode=True)
            assert part.get_filename() == "product.jpg"
        else:
            fields[name] = part.get_payload(decode=True).decode()
    assert image is not None and len(image) <= 100_000
    with Image.open(io.BytesIO(image)) as decoded:
        assert decoded.format == "JPEG" and max(decoded.size) <= 640
    signature = fields.pop("sign")
    signed = "".join(key + fields[key] for key in sorted(fields))
    assert signature == hmac.new(b"fixture-secret", signed.encode(), hashlib.md5).hexdigest().upper()
    assert fields["app_signature"] == "fixture-image-signature"
    assert fields["method"] == "aliexpress.affiliate.image.search" and fields["shpt_to"] == "KR"
    products = [
        {"product_id": "1005001234567810", "product_title": "Image result with no video",
         "product_main_image_url": "https://ae01.alicdn.com/kf/image-result.jpg"},
        {"product_id": "1005001234567811", "product_title": "Image result with video",
         "product_video_url": "https://video.aliexpress-media.com/image-fixture.mp4",
         "product_main_image_url": "https://untrusted.example/image.jpg"},
    ]
    return {"aliexpress_affiliate_image_search_response": {
        "result": {"success": True, "data": {"total_record_count": 2, "products": {"product": products}}},
    }}


main.AFFILIATE_IMAGE.transport = image_search_fixture


class PublicSearchTransport:
    def check_robots(self, url, allowed):
        host = urlsplit(url).hostname
        assert allowed(host) and not allowed("untrusted.example")
        if host == "www.xiaohongshu.com":
            raise ProviderError("blocked", "테스트 접근 제한")

    def open(self, url, allowed, accept):
        host = urlsplit(url).hostname
        if host == "www.douyin.com":
            html = '<a href="/video/7100000000000000001">더우인 공개 검색 후보</a>'
        else:
            html = '<a href="https://item.taobao.com/item.htm?id=1234567890&amp;spm=track">타오바오 공개 검색 후보</a>'
        response = io.BytesIO(html.encode())
        response.headers = Message()
        response.headers["Content-Type"] = "text/html; charset=utf-8"
        return response


main.COLLECTOR.public.transport = PublicSearchTransport()


class ReferencePageTransport(PublicSearchTransport):
    def open(self, url, allowed, accept):
        parsed = urlsplit(url)
        assert allowed(parsed.hostname) and not allowed("untrusted.example")
        assert parsed.path == "/vp/products/8822200000" and "tracking" not in parsed.query
        response = io.BytesIO('<title>쿠팡!</title><meta property="og:title" content="미니 무선 청소기 | 쿠팡">'.encode())
        response.headers = Message()
        response.headers["Content-Type"] = "text/html; charset=utf-8"
        return response


main.REFERENCE.transport = ReferencePageTransport()


def identify_fixture(provider, slot, frames):
    assert provider == "gemini" and slot == 1
    assert len(frames) == 3
    for frame in frames:
        with Image.open(frame) as image:
            assert image.format == "JPEG" and max(image.size) <= 896
    return main.text_provider.decode(
        '{"recognized":true,"title":"영상 속 테스트 상품","evidence":"손잡이가 달린 솔",'
        '"ko":"청소용 솔","zh":"测试清洁刷","en":"cleaning brush"}',
        "visual_reference",
    )


if os.environ.get("ISOM_FIXTURE_VISUAL") == "1":
    main.text_provider.KEYS[1] = "fixture-visual-key-1234"
    main.text_provider.identify_product = identify_fixture

    def gemini_video_fixture(prompt, slot, images=(), youtube_url=None):
        assert slot == 1 and not images and youtube_url == "https://www.youtube.com/watch?v=AbcdeFGH123"
        return '{"recognized":true,"title":"유튜브 장면 테스트 솔","evidence":"긴 손잡이와 솔모","ko":"청소 솔","zh":"清洁刷","en":"cleaning brush"}'

    main.text_provider.gemini = gemini_video_fixture

if os.environ.get("ISOM_FIXTURE_BROWSER"):
    main.BROWSER_SEARCH.worker=Path(__file__).with_name("search-worker-fixture.mjs")
    main.text_provider.KEYS[1]="fixture-key"
    original_gemini=main.text_provider.gemini
    def shopping_fixture(prompt,slot,images=(),youtube_url=None,*,quick=False):
        if quick and os.environ.get("ISOM_FIXTURE_FAMOUS")=="languages":
            return original_gemini(prompt,slot,quick=True)
        if 'Return {"ok":true}.' in prompt and os.environ.get("ISOM_FIXTURE_FAMOUS"):
            return original_gemini(prompt,slot)
        if images:
            assert all(image.is_file() for image in images)
            if "choose the most striking moment" in prompt.lower():
                import json
                assert len(images) in (12,15,18)
                labels=["첫 장면","둘째 장면","셋째 장면","넷째 장면","다섯째 장면","여섯째 장면"]
                return json.dumps({"best":1,"labels":[{"match":True,"label":label,"reason":"테스트 장면"} for label in labels[:len(images)//3]]})
            import json
            return json.dumps({"topic":"우주선 장난감의 생김새","cuts":[
                {"asset":i,"caption":"우주선의 모습을 살펴보세요"} for i in range(len(images),0,-1)
            ]},ensure_ascii=False)
        return '{"ko":"우주선 장난감","zh":"航天飞机玩具","en":"spaceship toy"}'
    main.text_provider.gemini=shopping_fixture
    main.youtube_publish.token=lambda:"test-token"
    main.youtube_publish.channel=lambda access:{"id":"UC"+"a"*22,"title":"테스트 채널"}
    def upload_fixture(access,file,title,description,publish_at,made_for_kids):
        assert access=="test-token" and file.stat().st_size>0 and title and publish_at and made_for_kids is False
        return {"videoId":"testID12345","confirmed":True}
    main.youtube_publish.upload=upload_fixture

if os.environ.get("ISOM_FIXTURE_FAMOUS"):
    famous_fixture=os.environ["ISOM_FIXTURE_FAMOUS"]
    def gemini_fixture(route,key,body=None,**options):
        if route=="models?pageSize=1":
            assert key in ("fixture-key","fixture-quota-key")
            assert body is None and options=={"timeout":5,"retries":0}
            return {"models":[{"name":"models/gemini-3.8-flash"}]}
        if key=="fixture-quota-key":
            import io
            from urllib.error import HTTPError
            raise HTTPError("https://generativelanguage.googleapis.com",429,"",{},io.BytesIO(
                b'{"error":{"details":[{"violations":[{"quotaId":"GenerateRequestsPerDayPerProjectPerModel-FreeTier","quotaValue":"20"}]}]}}'))
        assert key=="fixture-key"
        model="gemini-3.8-flash"
        if route=="models?pageSize=1000":
            return {"models":[{"name":"models/"+name,"supportedGenerationMethods":["generateContent"]}
                              for name in ("gemini-3.5-flash-lite",model)]}
        assert route=="models/"+model+":generateContent" and body
        if famous_fixture=="languages":
            assert '"무선 청소기"' in body["contents"][0]["parts"][0]["text"]
            return {"modelVersion":model,"candidates":[{"content":{"parts":[
                {"text":'{"ko":"무선 청소기","en":"cordless vacuum","zh":"无线吸尘器"}'}]}}]}
        return {"modelVersion":model,"candidates":[{"content":{"parts":[{"text":'{"ok":true}'}]}}]}
    main.text_provider.gemini_json=gemini_fixture
    os.environ.pop("ISOM_YOUTUBE_API_KEY",None)
    if os.environ["ISOM_FIXTURE_FAMOUS"]=="complete":
        from datetime import datetime, timedelta, timezone
        ids={row[2]:[f"YTfixture{i}{j}" for j in range(2)] for i,row in enumerate(main.famous.THEMES["animal"])}
        winner=set(ids["놀라는 고양이 반응"])
        def trend_fixture(endpoint,params,key):
            assert key=="fixture-youtube-key"
            if endpoint=="search":
                if "publishedAfter" not in params:return {"items":[]}
                assert params["order"]=="viewCount" and params["regionCode"]=="KR" and params["maxResults"]==6
                return {"items":[{"id":{"videoId":video_id}} for video_id in ids[params["q"]]]}
            published=(datetime.now(timezone.utc)-timedelta(days=3)).isoformat()
            return {"items":[{"id":i,"snippet":{"title":"테스트 영상","publishedAt":published},
                              "contentDetails":{"duration":"PT25S"},
                              "statistics":{"viewCount":90000 if i in winner else 3000}}
                             for i in params["id"].split(",")]}
        providers._yt_request=trend_fixture
    def commons_fixture(query):
        assert query
        count=4 if os.environ["ISOM_FIXTURE_FAMOUS"]=="complete" else 2
        return [{"url":f"https://commons.wikimedia.org/wiki/File:Test_Animal_{i}.mp4",
                 "title":f"동물 원본 {i}","author":"테스트 영상 제작자","license":"CC BY 4.0",
                 "licenseUrl":"https://creativecommons.org/licenses/by/4.0/","ext":".mp4","index":i}
                for i in range(count)]
    main.commons_video.search=commons_fixture
    main.commons_video.download=lambda row,target:target.write_bytes((main.DATA/f"animal-{row['index']}.mp4").read_bytes())
    def platform_download_fixture(root,ffmpeg,item,directory,cancelled):
        if os.environ["ISOM_FIXTURE_FAMOUS"] in ("platform","cancel","resume"):
            index=int(item["external_id"][-1])
            if os.environ["ISOM_FIXTURE_FAMOUS"]=="cancel":
                import time
                for _ in range(100):
                    if cancelled():
                        raise main.video_download.DownloadError("cancelled","테스트 취소")
                    time.sleep(.05)
            if os.environ["ISOM_FIXTURE_FAMOUS"]=="resume" and index==2:
                import time
                time.sleep(20)
            if index==0:
                raise main.video_download.DownloadError("unavailable","테스트 원본 삭제")
            path=directory/"source.mp4"
            path.write_bytes((main.DATA/f"animal-{index-1}.mp4").read_bytes())
            return path
        raise main.video_download.DownloadError("unavailable","테스트 공개 후보")
    main.video_download.download=platform_download_fixture
    if os.environ["ISOM_FIXTURE_FAMOUS"] in ("platform","cancel","resume"):
        def platform_search_fixture(pid,body,*,query_language=None):
            session=main.COLLECTOR.start(pid,{**body,"browser":True,"force":True},query_language=query_language)
            titles=["1 삭제된 원본","2 세로 원본","3 가로 원본","4 세로 원본","5 세로 원본","6 세로 원본"]
            for index,title in enumerate(titles):
                media_id="741234567890123456"+str(index)
                main.add_item(pid,title,f"https://www.tiktok.com/@fixture/video/{media_id}",platform="틱톡",
                              origin="auto",metadata={"duration":9+index,"shortForm":True},external_id=media_id)
            main.COLLECTOR.save_status(session["id"],"틱톡","ok",len(titles))
            return session
        main.BROWSER_SEARCH.start=platform_search_fixture
        main.commons_video.search=lambda query: []
    if famous_fixture=="languages":
        import json
        os.environ["ISOM_GEMINI_API_KEY_1"]="fixture-key"
        os.environ["ISOM_GEMINI_MODEL"]="gemini-3.8-flash"
        main.subtitle_scan.resources=lambda root:(Path(sys.executable),Path(__file__))
        main.commons_video.search=lambda query: []
        def language_search_fixture(pid,body,*,query_language=None):
            session=main.COLLECTOR.start(pid,{**body,"browser":True,"force":True},query_language=query_language)
            with (main.DATA/"language-searches.jsonl").open("a",encoding="utf-8") as trace:
                trace.write(json.dumps([query_language,[(row["platform"],row["query"],row["searchUrl"])
                                                        for row in session["sources"]]],ensure_ascii=False)+"\n")
            for row in session["sources"]:
                main.COLLECTOR.save_status(session["id"],row["platform"],"empty",0)
            return session
        main.BROWSER_SEARCH.start=language_search_fixture

main.init();main.ThreadingHTTPServer(("127.0.0.1",int(os.environ["SIDECAR_PORT"])),main.Handler).serve_forever()
