"""Read search seed text from a supported public detail page."""
import json
import re
from html.parser import HTMLParser
from urllib.parse import parse_qs

from .coupang_partners import original_product_url
from .providers import ProviderError
from .public_search import normalize_link
from .seller_pages import PublicTransport, parsed_url, product_url

MAX_HTML = 2 * 1024 * 1024
RESTRICTED = re.compile(r"access denied|captcha|verify to continue|验证码|安全验证|访问受限|접근 제한", re.I)
GENERIC = {"쿠팡", "쿠팡!", "coupang", "taobao", "aliexpress", "amazon", "youtube", "tiktok", "instagram", "tiktok - make your day", "douyin", "小红书", "淘宝网", "登录", "login", "sign in"}
COUPANG_HOSTS = ("coupang.com", "www.coupang.com", "m.coupang.com")


class PageTitle(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.meta = {}
        self.parts = []
        self.in_title = False
        self.heading = []
        self.in_heading = False
        self.in_json = False
        self.product = {}

    def handle_starttag(self, tag, attrs):
        if tag == "title":
            self.in_title = True
        elif tag == "h1" and not self.heading:
            self.in_heading = True
        elif tag == "script":
            self.in_json = dict(attrs).get("type") == "application/ld+json" and not self.product
        elif tag == "meta":
            attrs = dict(attrs)
            key = (attrs.get("property") or attrs.get("name") or "").lower()
            if key in ("og:title", "twitter:title", "og:image") and attrs.get("content"):
                self.meta.setdefault(key, attrs["content"])

    def handle_endtag(self, tag):
        if tag == "title":
            self.in_title = False
        elif tag == "h1":
            self.in_heading = False
        elif tag == "script":
            self.in_json = False

    def handle_data(self, data):
        if self.in_title and len(self.parts) < 10:
            self.parts.append(data[:500])
        if self.in_heading and len(self.heading) < 10:
            self.heading.append(data[:500])
        if self.in_json and len(data) <= 200000:
            try:
                value = json.loads(data)
                for node in value if isinstance(value, list) else (value,):
                    if not isinstance(node, dict):
                        continue
                    children = node.get("@graph")
                    for item in (node, *(children if isinstance(children, list) else ())):
                        if isinstance(item, dict) and (item.get("@type") == "Product"
                            or isinstance(item.get("@type"), list) and "Product" in item["@type"]):
                            if isinstance(item.get("name"), str):
                                self.product = item
                                return
            except (ValueError, RecursionError):
                pass


def detail_url(value):
    url, host = parsed_url(value)
    if host in COUPANG_HOSTS:
        match = re.fullmatch(r"/vp/products/(\d{1,24})/?", url.path)
        if match:
            # Preserve option identifiers only.
            return original_product_url(match[1], url._replace(netloc="www.coupang.com").geturl()), "product"
    try:
        _, address, _ = product_url(value)
        return address, "product"
    except ValueError:
        pass
    for platform in ("더우인", "샤오홍슈", "틱톡", "인스타", "유튜브"):
        post = normalize_link(platform, value)
        if post:
            return post[0], "post"
    raise ProviderError("browser_required", "브라우저에서 원본 링크를 열고 상품명을 복사해 주세요.")


def clean_field(value, limit):
    if not isinstance(value, str):
        return ""
    return " ".join(value.split())[:limit]


def product_reference(address, kind, fields, method):
    title = clean_field(fields.get("title"), 160)
    if not title or title.casefold() in GENERIC or RESTRICTED.search(title) or re.search(r"https?://|www\.", title, re.I):
        raise ProviderError("browser_required", "원본 화면에서 상품명을 확인하지 못했습니다.")
    result = {"title": title, "kind": kind, "resolvedUrl": address, "method": method}
    if kind != "product":
        return result
    url, host = parsed_url(address)
    if host in COUPANG_HOSTS:
        result["productId"] = url.path.rstrip("/").rsplit("/", 1)[-1]
        options = parse_qs(url.query, max_num_fields=100)
        for key in ("itemId", "vendorItemId"):
            value = options.get(key, [""])[0]
            if re.fullmatch(r"\d{1,24}", value):
                result[key] = value
    else:
        try:result["productId"] = product_url(address)[2]
        except ValueError:pass
    for key in ("brand", "model", "gtin"):
        value = clean_field(fields.get(key), 80)
        if value and not re.search(r"https?://|www\.", value, re.I):
            if key != "gtin" or (value.isascii() and value.isdigit() and len(value) in (8, 12, 13, 14)
                and sum(int(ch) * (3 if index % 2 else 1) for index, ch in enumerate(reversed(value))) % 10 == 0):
                result[key] = value
    try:
        image, host = parsed_url(fields.get("image"))
        if not image.query and not image.fragment and "." in host:
            result["image"] = image.geturl()
    except ValueError:
        pass
    return result


def reference_from_html(html, address="", kind="post"):
    parser = PageTitle()
    parser.feed(html)
    parser.close()
    page_title = " ".join(parser.parts).strip()
    if RESTRICTED.search(page_title):
        raise ProviderError("blocked", "원본 페이지에 접근 제한이 표시됐습니다.")
    product = parser.product if kind == "product" else {}
    for raw in (product.get("name"), parser.meta.get("og:title"), parser.meta.get("twitter:title"), " ".join(parser.heading), page_title):
        name = clean_field(raw, 200)
        name = re.sub(r"\s+[-|–]\s+(?:쿠팡!?|AliExpress|YouTube|淘宝网|抖音|小红书)$", "", name, flags=re.I)
        if name and name.casefold() not in GENERIC and not RESTRICTED.search(name) and not re.search(r"https?://|www\.", name, re.I):
            if not address:
                return name[:160]
            image = product.get("image")
            if isinstance(image, list):
                image = image[0] if image else None
            if isinstance(image, dict):
                image = image.get("url") or image.get("contentUrl")
            brand = product.get("brand")
            model = product.get("model")
            return product_reference(address, kind, {
                "title": name,
                "brand": brand.get("name") if isinstance(brand, dict) else brand,
                "model": (model.get("name") if isinstance(model, dict) else model) or product.get("mpn"),
                "gtin": next((product[key] for key in ("gtin", "gtin13", "gtin12", "gtin14", "gtin8") if product.get(key)), ""),
                "image": image or parser.meta.get("og:image"),
            }, "public")
    raise ProviderError("browser_required", "이 페이지에 검색에 사용할 공개 제목이 없습니다.")


def title_from_html(html):
    return reference_from_html(html)


class ReferencePages:
    def __init__(self, transport=None):
        self.transport = transport or PublicTransport()

    def lookup(self, value):
        address, kind = detail_url(value)
        _, host = parsed_url(address)
        allowed = lambda name: name == host
        self.transport.check_robots(address, allowed)
        with self.transport.open(address, allowed, "text/html,application/xhtml+xml") as response:
            if response.headers.get_content_type() not in ("text/html", "application/xhtml+xml"):
                raise ProviderError("browser_required", "원본 링크가 공개 HTML 페이지가 아닙니다.")
            raw = response.read(MAX_HTML + 1)
            if len(raw) > MAX_HTML:
                raise ProviderError("browser_required", "원본 페이지가 자동 확인 크기 제한을 넘었습니다.")
            charset = response.headers.get_content_charset() or "utf-8"
        try:
            html = raw.decode(charset, "replace")
        except LookupError:
            html = raw.decode("utf-8", "replace")
        return reference_from_html(html, address, kind)
