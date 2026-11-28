"""Domestic product search through the read-only Coupang Partners API."""
import hashlib
import hmac
import json
import os
import re
import threading
from collections import OrderedDict
from datetime import datetime, timezone
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, build_opener

from .providers import NoRedirect, ProviderError
from .seller_catalog import text

HOST = "https://api-gateway.coupang.com"
PATH = "/v2/providers/affiliate_open_api/apis/openapi/products/search"
ENV_FIELDS = ("ISOM_COUPANG_ACCESS_KEY", "ISOM_COUPANG_SECRET_KEY")
RESULT_LIMIT = 10
MAX_BODY = 1024 * 1024


def signed_request(keyword, keys, timestamp):
    access_key, secret_key = keys
    query = urlencode({"keyword": keyword, "limit": RESULT_LIMIT})
    message = f"{timestamp}GET{PATH}{query}"
    signature = hmac.new(secret_key.encode(), message.encode(), hashlib.sha256).hexdigest()
    authorization = (
        f"CEA algorithm=HmacSHA256, access-key={access_key}, signed-date={timestamp}, signature={signature}"
    )
    return Request(f"{HOST}{PATH}?{query}", headers={"Authorization": authorization, "Accept": "application/json"})


def request_products(request):
    try:
        with build_opener(NoRedirect()).open(request, timeout=12) as response:
            raw = response.read(MAX_BODY + 1)
            if len(raw) > MAX_BODY:
                raise ProviderError("error", "쿠팡 검색 응답 크기 제한을 초과했습니다.")
            return json.loads(raw)
    except HTTPError as exc:
        if exc.code in (401, 403):
            raise ProviderError("blocked", "쿠팡 파트너스 키와 상품 검색 권한을 확인하세요.") from None
        if exc.code == 429:
            raise ProviderError("blocked", "쿠팡 파트너스 API 요청 한도에 도달했습니다.") from None
        raise ProviderError("error", f"쿠팡 상품 검색 HTTP 오류 ({exc.code})") from None
    except (URLError, OSError, ValueError, HTTPException):
        raise ProviderError("error", "쿠팡 파트너스 API 연결 또는 JSON 응답 오류입니다.") from None


def original_product_url(product_id, listed_url):
    base = f"https://www.coupang.com/vp/products/{product_id}"
    if not isinstance(listed_url, str) or len(listed_url) > 4096:
        return base
    try:
        parsed = urlsplit(listed_url)
        if (parsed.scheme != "https" or parsed.hostname not in ("coupang.com", "www.coupang.com")
                or parsed.username or parsed.password or parsed.port not in (None, 443)
                or parsed.path.rstrip("/") != f"/vp/products/{product_id}"):
            return base
        params = parse_qs(parsed.query, max_num_fields=100)
    except ValueError:
        return base
    options = [
        (name, params[name][0]) for name in ("itemId", "vendorItemId")
        if name in params and len(params[name]) == 1 and re.fullmatch(r"[0-9]{1,24}", params[name][0])
    ]
    return f"{base}?{urlencode(options)}" if options else base


def normalize_products(payload):
    if not isinstance(payload, dict) or str(payload.get("rCode")) != "0":
        raise ProviderError("error", "쿠팡에서 상품 검색을 완료하지 못했습니다. 키와 API 권한을 확인하세요.")
    data = payload.get("data")
    products = data.get("productData") if isinstance(data, dict) else None
    if not isinstance(products, list):
        raise ProviderError("error", "쿠팡 상품 검색 결과 형식을 확인할 수 없습니다.")
    rows = {}
    for item in products[:RESULT_LIMIT]:
        if not isinstance(item, dict):
            continue
        product_id = str(item.get("productId", ""))
        title = text(item.get("productName"), 160)
        if not title or not re.fullmatch(r"[0-9]{1,24}", product_id):
            continue
        url = original_product_url(product_id, item.get("productUrl"))
        rows.setdefault(url, {"title": title, "brand": text(item.get("brand"), 80), "productId": product_id, "url": url})
    if products and not rows:
        raise ProviderError("error", "쿠팡 검색 결과에 유효한 상품명과 상품 ID가 없습니다.")
    return list(rows.values())


class CoupangPartners:
    def __init__(self, uid, transport=request_products):
        self.uid = uid
        self.transport = transport
        self.lock = threading.Lock()
        self.request_lock = threading.Lock()
        self.session_keys = None
        self.results = OrderedDict()

    def _keys(self):
        with self.lock:
            if self.session_keys:
                return self.session_keys, "session"
        keys = tuple(os.environ.get(field, "").strip() for field in ENV_FIELDS)
        return (keys, "environment") if all(keys) else (None, "none")

    def status(self):
        _, source = self._keys()
        return {"configured": source != "none", "credentialSource": source}

    def configure(self, body):
        keys = None
        if body.get("clear") is not True:
            access_key, secret_key = body.get("accessKey"), body.get("secretKey")
            if not isinstance(access_key, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,160}", access_key.strip()):
                raise ValueError("쿠팡 파트너스 Access Key를 확인하세요.")
            if not isinstance(secret_key, str) or not re.fullmatch(r"[!-~]{1,160}", secret_key.strip()):
                raise ValueError("쿠팡 파트너스 Secret Key를 확인하세요.")
            keys = (access_key.strip(), secret_key.strip())
        with self.lock:
            self.session_keys = keys
        return self.status()

    def search(self, project_id, keyword):
        keyword = text(keyword, 120)
        if not keyword:
            raise ValueError("쿠팡에서 검색할 상품명을 입력하세요.")
        keys, _ = self._keys()
        if not keys:
            raise ValueError("쿠팡 파트너스 키를 설정하세요.")
        if not self.request_lock.acquire(blocking=False):
            raise ValueError("다른 쿠팡 상품 검색이 진행 중입니다.")
        try:
            timestamp = datetime.now(timezone.utc).strftime("%y%m%dT%H%M%SZ")
            rows = normalize_products(self.transport(signed_request(keyword, keys, timestamp)))
            revision = self.uid("cp")
            with self.lock:
                self.results[project_id] = (revision, rows)
                self.results.move_to_end(project_id)
                if len(self.results) > 32:
                    self.results.popitem(last=False)
            return {"revision": revision, "query": keyword, "products": rows}
        finally:
            self.request_lock.release()

    def selected(self, project_id, selection):
        if not isinstance(selection, dict):
            raise ValueError("쿠팡 상품 선택 정보를 확인하세요.")
        with self.lock:
            result = self.results.get(project_id)
            if not result or selection.get("revision") != result[0]:
                raise ValueError("쿠팡 검색 결과가 변경됐습니다. 상품을 다시 검색하세요.")
            item = next((row for row in result[1] if row["url"] == selection.get("url")), None)
        if item is None:
            raise ValueError("선택한 상품이 이 편의 쿠팡 검색 결과에 없습니다.")
        return item
