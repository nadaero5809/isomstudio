"""AliExpress affiliate image search over the documented TOP multipart endpoint."""
import base64
import binascii
import hashlib
import hmac
import io
import os
import re
import secrets
import threading
from datetime import datetime, timedelta, timezone
from urllib.request import Request

from PIL import Image, ImageOps

from .aliexpress_affiliate import PAGE_SIZE, product_rows, read_response, response_error
from .providers import ProviderError

ENDPOINT = "https://eco.taobao.com/router/rest"
METHOD = "aliexpress.affiliate.image.search"
MAX_UPLOAD = 1024 * 1024
MAX_API_IMAGE = 100_000
MAX_PIXELS = 16_000_000


def prepare_image(encoded):
    if not isinstance(encoded, str) or not encoded:
        raise ValueError("상품 이미지 파일을 선택하세요.")
    if len(encoded) > 4 * ((MAX_UPLOAD + 2) // 3):
        raise ValueError("상품 이미지는 최대 1MB입니다.")
    try:
        raw = base64.b64decode(encoded, validate=True)
        if len(raw) > MAX_UPLOAD:
            raise ValueError("상품 이미지는 최대 1MB입니다.")
        with Image.open(io.BytesIO(raw)) as source:
            if source.format not in ("JPEG", "PNG", "WEBP") or getattr(source, "is_animated", False):
                raise ValueError("JPG, PNG 또는 정지 WebP 이미지를 선택하세요.")
            if source.width * source.height > MAX_PIXELS:
                raise ValueError("이미지 해상도는 최대 1,600만 픽셀입니다.")
            image = ImageOps.exif_transpose(source).convert("RGBA")
        image.thumbnail((640, 640))
        rgb = Image.new("RGB", image.size, "white")
        rgb.paste(image, mask=image.getchannel("A"))
        for dimension, quality in ((640, 82), (640, 64), (480, 60), (320, 50), (224, 45)):
            rgb.thumbnail((dimension, dimension))
            with io.BytesIO() as output:
                rgb.save(output, format="JPEG", quality=quality, optimize=True)
                if output.tell() <= MAX_API_IMAGE:
                    return output.getvalue()
    except (binascii.Error, OSError, SyntaxError, Image.DecompressionBombError):
        raise ValueError("상품 이미지 파일을 읽을 수 없습니다.") from None
    raise ValueError("이미지 검색용 파일을 100KB 이하로 변환하지 못했습니다.")


def multipart_request(image, keys, app_signature, timestamp):
    app_key, secret, tracking_id = keys
    fields = {
        "app_key": app_key, "app_signature": app_signature, "format": "json", "method": METHOD,
        "sign_method": "hmac", "timestamp": timestamp, "v": "2.0",
        "fields": "product_id,product_title,product_main_image_url,product_video_url",
        "tracking_id": tracking_id, "product_cnt": str(PAGE_SIZE), "shpt_to": "KR", "target_language": "en",
    }
    message = "".join(key + fields[key] for key in sorted(fields))
    # The TOP hmac variant is HMAC-MD5. File fields are excluded from the signature.
    fields["sign"] = hmac.new(secret.encode(), message.encode(), hashlib.md5).hexdigest().upper()
    boundary = "isom-" + secrets.token_hex(18)
    parts = [f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode()
             for key, value in fields.items()]
    parts.extend([
        f'--{boundary}\r\nContent-Disposition: form-data; name="image_file_bytes"; filename="product.jpg"\r\nContent-Type: image/jpeg\r\n\r\n'.encode(),
        image, f"\r\n--{boundary}--\r\n".encode(),
    ])
    return Request(ENDPOINT, data=b"".join(parts), headers={
        "Content-Type": f"multipart/form-data; boundary={boundary}", "Accept": "application/json",
    })


def normalize_response(payload):
    if not isinstance(payload, dict):
        raise ProviderError("error", "알리 이미지 검색 응답을 확인할 수 없습니다.")
    if isinstance(payload.get("error_response"), dict):
        raise response_error(payload["error_response"])
    outer = payload.get("aliexpress_affiliate_image_search_response")
    result = outer.get("result") if isinstance(outer, dict) else None
    if not isinstance(result, dict) or str(result.get("success")).lower() != "true":
        raise response_error(result if isinstance(result, dict) else payload)
    data = result.get("data")
    if not isinstance(data, dict):
        raise ProviderError("error", "알리 이미지 검색 상품 목록을 확인할 수 없습니다.")
    products = data.get("products")
    if isinstance(products, dict):
        products = products.get("product")
    if products is None and str(data.get("total_record_count")) == "0":
        products = []
    return product_rows(products)


class AliExpressImageSearch:
    def __init__(self, credentials, transport=read_response):
        self.credentials = credentials
        self.transport = transport
        self.lock = threading.Lock()
        self.request_lock = threading.Lock()
        self.session_signature = ""

    def _signature(self):
        with self.lock:
            return self.session_signature or os.environ.get("ISOM_AE_IMAGE_APP_SIGNATURE", "").strip()

    def status(self):
        with self.lock:
            has_session = bool(self.session_signature)
        return {"configured": bool(self._signature()), "session": has_session}

    def configure(self, body):
        signature = body.get("appSignature")
        if body.get("clear") is True:
            signature = ""
        elif not isinstance(signature, str) or not re.fullmatch(r"[!-~]{1,320}", signature.strip()):
            raise ValueError("이미지 API용 app_signature를 입력하세요.")
        with self.lock:
            self.session_signature = signature.strip()
        return self.status()

    def search(self, encoded):
        keys, _ = self.credentials()
        signature = self._signature()
        if not keys or not signature:
            raise ValueError("알리 API 키와 이미지 API용 app_signature를 설정하세요.")
        if not self.request_lock.acquire(blocking=False):
            raise ValueError("다른 알리 이미지 검색이 진행 중입니다.")
        try:
            image = prepare_image(encoded)
            timestamp = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d %H:%M:%S")
            return normalize_response(self.transport(multipart_request(image, keys, signature, timestamp)))
        finally:
            self.request_lock.release()
