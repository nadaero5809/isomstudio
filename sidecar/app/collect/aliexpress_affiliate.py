"""Read-only AliExpress Open Platform product search."""
import hashlib
import hmac
import json
import os
import re
import threading
import time
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, build_opener

from .providers import NoRedirect, ProviderError
from .seller_pages import IMAGE_EXT, media_url, product_url

ENDPOINT = "https://api-sg.aliexpress.com/sync"
METHOD = "aliexpress.affiliate.product.query"
RESPONSE_KEY = METHOD.replace(".", "_") + "_response"
PAGE_SIZE = 20
BODY_LIMIT = 1024 * 1024
ENV_FIELDS = ("ISOM_AE_APP_KEY", "ISOM_AE_APP_SECRET", "ISOM_AE_TRACKING_ID")


def signed_parameters(query, credentials, timestamp):
    app_key, secret, tracking_id = credentials
    params = {
        "app_key": app_key, "method": METHOD, "timestamp": str(timestamp), "sign_method": "sha256",
        "format": "json", "simplify": "false",
        "keywords": query, "tracking_id": tracking_id, "page_no": "1", "page_size": str(PAGE_SIZE),
        "target_language": "EN", "ship_to_country": "KR",
        "fields": "product_id,product_title,product_detail_url,product_video_url",
    }
    message = "".join(key + params[key] for key in sorted(params))
    params["sign"] = hmac.new(secret.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).hexdigest().upper()
    return params


def request_products(params):
    # The sync gateway uses query parameters. Neither these nor raw upstream errors are logged.
    request = Request(ENDPOINT + "?" + urlencode(params), data=b"", headers={"Accept": "application/json"})
    return read_response(request)


def read_response(request):
    try:
        with build_opener(NoRedirect()).open(request, timeout=12) as response:
            content = response.read(BODY_LIMIT + 1)
            if len(content) > BODY_LIMIT:
                raise ProviderError("error", "알리 제휴 API 응답이 너무 큽니다.")
            return json.loads(content)
    except HTTPError as exc:
        if exc.code == 429:
            raise ProviderError("blocked", "알리 제휴 API 요청 한도에 도달했습니다.") from None
        if exc.code in (401, 403):
            raise ProviderError("blocked", "알리 제휴 API 키와 상품 검색 권한을 확인하세요.") from None
        raise ProviderError("error", f"알리 제휴 API HTTP 오류 ({exc.code})") from None
    except (URLError, OSError, ValueError, HTTPException):
        raise ProviderError("error", "알리 제휴 API 연결 또는 JSON 응답 오류입니다.") from None


def response_error(data):
    # Upstream messages may echo the request, so only inspect codes for classification.
    codes = " ".join(str(data.get(key, "")).lower() for key in ("code", "sub_code", "resp_code"))
    if any(tag in codes for tag in ("limit", "throttl", "quota", "429")):
        return ProviderError("blocked", "알리 제휴 API 요청 한도에 도달했습니다.")
    if any(tag in codes for tag in ("sign", "permission", "auth", "appkey", "app-key", "access", "401", "403")):
        return ProviderError("blocked", "알리 제휴 API 키, 서명 또는 상품 검색 권한을 확인하세요.")
    return ProviderError("error", "알리 제휴 API에서 상품 검색을 완료하지 못했습니다.")


def normalize_products(payload):
    if not isinstance(payload, dict):
        raise ProviderError("error", "알리 제휴 API의 응답 형식을 확인할 수 없습니다.")
    if isinstance(payload.get("error_response"), dict):
        raise response_error(payload["error_response"])
    outer = payload.get(RESPONSE_KEY)
    response = outer.get("resp_result") if isinstance(outer, dict) else None
    if not isinstance(response, dict):
        if payload.get("code") not in (0, "0", None):
            raise response_error(payload)
        raise ProviderError("error", "알리 제휴 API의 응답 형식을 확인할 수 없습니다.")
    if str(response.get("resp_code")) != "200":
        raise response_error(response)
    result = response.get("result")
    if not isinstance(result, dict):
        raise ProviderError("error", "알리 제휴 API의 상품 목록을 확인할 수 없습니다.")
    products = result.get("products")
    if isinstance(products, dict):
        products = products.get("product")
    if products is None and str(result.get("current_record_count")) == "0":
        products = []
    return product_rows(products)


def product_rows(products):
    if not isinstance(products, list):
        raise ProviderError("error", "알리 제휴 API의 상품 목록 형식이 변경되었습니다.")
    rows = []
    for product in products[:PAGE_SIZE]:
        if not isinstance(product, dict):
            continue
        title = product.get("product_title")
        product_id = str(product.get("product_id", ""))
        if not isinstance(title, str) or not title.strip() or not re.fullmatch(r"[0-9]{5,24}", product_id):
            continue
        # Build the original detail URL from the official ID rather than following promo redirects.
        platform, url, ident = product_url(f"https://www.aliexpress.com/item/{product_id}.html")
        rows.append({
            "platform": platform, "productUrl": url, "productId": ident,
            "title": " ".join(title.split())[:160], "brand": "", "model": "", "gtin": "",
            "mediaUrl": media_url(product.get("product_video_url"), url, platform),
            "imageUrl": media_url(product.get("product_main_image_url"), url, platform, IMAGE_EXT),
            "source": "aliexpress-affiliate",
        })
    if products and not rows:
        raise ProviderError("error", "알리 제휴 API 응답에 유효한 상품 ID와 상품명이 없습니다.")
    return rows


class AliExpressAffiliate:
    def __init__(self, transport=request_products):
        self.transport = transport
        self._session_keys = None
        self._settings_lock = threading.Lock()
        self._request_lock = threading.Lock()

    def _keys(self):
        with self._settings_lock:
            if self._session_keys:
                return self._session_keys, "session"
            configured = tuple(os.environ.get(field, "").strip() for field in ENV_FIELDS)
            return (configured, "environment") if all(configured) else (None, "none")

    def status(self):
        _, source = self._keys()
        return {"configured": source != "none", "credentialSource": source}

    def configure(self, body):
        if body.get("clear") is True:
            with self._settings_lock:
                self._session_keys = None
        else:
            keys = tuple(body.get(field) for field in ("appKey", "appSecret", "trackingId"))
            if not all(isinstance(value, str) and re.fullmatch(r"[!-~]{1,160}", value.strip()) for value in keys):
                raise ValueError("알리 App Key, App Secret, Tracking ID를 모두 입력하세요.")
            with self._settings_lock:
                self._session_keys = tuple(value.strip() for value in keys)
        return self.status()

    def search(self, query):
        keys, _ = self._keys()
        if keys is None:
            raise ProviderError("not_configured", "알리 제휴 API 키와 Tracking ID를 설정하세요.")
        if not self._request_lock.acquire(blocking=False):
            raise ProviderError("busy", "다른 알리 상품 검색이 진행 중입니다.")
        try:
            params = signed_parameters(query, keys, int(time.time() * 1000))
            return normalize_products(self.transport(params))
        finally:
            self._request_lock.release()
