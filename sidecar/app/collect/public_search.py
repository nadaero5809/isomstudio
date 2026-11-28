"""Public HTML search and import of user-visible browser results."""
import re
from html.parser import HTMLParser
from urllib.parse import parse_qs, urljoin

from .providers import PUBLIC_SEARCH_PLATFORMS, ProviderError, search_link
from .seller_pages import PublicTransport, parsed_url, product_url

MAX_HTML = 2 * 1024 * 1024
MAX_RESULTS = 30
SEARCH_HOSTS = {"더우인": "www.douyin.com", "샤오홍슈": "www.xiaohongshu.com", "타오바오": "s.taobao.com"}
BROWSER_IMPORT_PLATFORMS = (*PUBLIC_SEARCH_PLATFORMS, "틱톡", "인스타", "유튜브")
SHORT_HOSTS = {"더우인": {"v.douyin.com"}, "샤오홍슈": {"xhslink.com", "www.xhslink.com"},
               "타오바오": {"e.tb.cn", "m.tb.cn"}, "틱톡": {"vm.tiktok.com", "vt.tiktok.com"}}
GATES = {"验证码", "访问受限", "安全验证", "访问验证", "滑动验证", "captcha", "verify to continue"}
LOGIN_TITLES = {"登录", "请登录", "账号登录", "login", "sign in"}
URL_PATTERN = re.compile(r"https://[^\s<>\"'，。！？、【】]+", re.IGNORECASE)


def normalize_link(platform, value, allow_short=False):
    try:
        url, host = parsed_url(value)
        path = url.path.rstrip("/")
        if allow_short and host in SHORT_HOSTS.get(platform, ()) and re.fullmatch(r"/(?:a/)?[A-Za-z0-9_.-]{2,64}", path):
            return ("https://" + host + path + "/", None, "외부에서 열어 확인")
        if platform == "더우인":
            match = re.fullmatch(r"/(video|note)/(\d{5,24})", path)
            if host in ("www.douyin.com", "douyin.com") and match:
                return f"https://www.douyin.com/{match[1]}/{match[2]}", match[2], "더우인 게시물"
        if platform == "샤오홍슈":
            match = re.fullmatch(r"/(?:explore|discovery/item|search_result)/([a-fA-F0-9]{24})", path)
            if host in ("www.xiaohongshu.com", "xiaohongshu.com") and match:
                ident = match[1].lower()
                return f"https://www.xiaohongshu.com/explore/{ident}", ident, "샤오홍슈 게시물"
        if platform == "타오바오":
            source, canonical, ident = product_url(value)
            if source == platform:
                return canonical, ident, "타오바오 상품"
        if platform == "틱톡" and host in ("www.tiktok.com", "tiktok.com", "m.tiktok.com"):
            match = re.fullmatch(r"/(@[A-Za-z0-9._]{1,40})/video/(\d{5,24})", path)
            if match:
                return f"https://www.tiktok.com/{match[1]}/video/{match[2]}", match[2], "틱톡 영상"
        if platform == "인스타" and host in ("www.instagram.com", "instagram.com", "m.instagram.com"):
            match = re.fullmatch(r"/(?:reels?|p|tv)/([A-Za-z0-9_-]{5,32})", path)
            if match:
                section = path.split("/")[1]
                section = "reel" if section == "reels" else section
                return f"https://www.instagram.com/{section}/{match[1]}/", match[1], "인스타 게시물"
        if platform == "유튜브" and host in ("www.youtube.com", "youtube.com", "m.youtube.com", "youtu.be"):
            if host == "youtu.be":
                ident = path.removeprefix("/")
            elif path == "/watch":
                ids = parse_qs(url.query).get("v", [])
                ident = ids[0] if len(ids) == 1 else ""
            else:
                match = re.fullmatch(r"/(?:shorts|live|embed)/([A-Za-z0-9_-]{11})", path)
                ident = match[1] if match else ""
            if re.fullmatch(r"[A-Za-z0-9_-]{11}", ident):
                return "https://www.youtube.com/watch?v=" + ident, ident, "유튜브 영상"
    except ValueError:
        pass
    return None


def trim_title(value):
    return " ".join(value.split())[:160]


class ResultLinks(HTMLParser):
    def __init__(self, platform, base, allow_short):
        super().__init__(convert_charrefs=True)
        self.platform, self.base, self.allow_short = platform, base, allow_short
        self.rows = {}
        self.anchor = None
        self.ignored = None
        self.in_title = False
        self.page_title = []

    def handle_starttag(self, tag, attributes):
        if self.ignored:
            return
        if tag in ("script", "style", "template", "noscript", "iframe"):
            self.ignored = tag
        elif tag == "title":
            self.in_title = True
        elif tag == "a":
            self.finish_anchor()
            attrs = dict(attributes)
            raw = attrs.get("href")
            if raw and len(raw) <= 4096:
                try:
                    link = normalize_link(self.platform, urljoin(self.base, raw), self.allow_short)
                except ValueError:
                    link = None
                if link:
                    self.anchor = (link, attrs.get("title") or attrs.get("aria-label") or "", [])
        elif tag == "img" and self.anchor and not self.anchor[1]:
            alt = dict(attributes).get("alt")
            if alt:
                self.anchor[2].append(alt[:160])

    def handle_startendtag(self, tag, attributes):
        self.handle_starttag(tag, attributes)
        self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if self.ignored:
            if tag == self.ignored:
                self.ignored = None
            return
        if tag == "title":
            self.in_title = False
        if tag == "a":
            self.finish_anchor()

    def handle_data(self, data):
        if self.ignored:
            return
        if self.in_title:
            self.page_title.append(data[:160])
        if self.anchor and len(self.anchor[2]) < 80:
            self.anchor[2].append(data[:160])

    def finish_anchor(self):
        if self.anchor:
            link, label, chunks = self.anchor
            add_row(self.rows, link, label or " ".join(chunks))
            self.anchor = None


def add_row(rows, link, label):
    url, ident, fallback = link
    title = trim_title(label)
    previous = rows.get(url)
    if previous and previous["title"] != fallback:
        return
    if previous or len(rows) < MAX_RESULTS:
        rows[url] = {"title": title or fallback, "url": url, "external_id": ident, "short": not ident}


def parse_search(platform, html, base, allow_short=False):
    parser = ResultLinks(platform, base, allow_short)
    try:
        parser.feed(html)
        parser.close()
    except (ValueError, AssertionError):
        raise ValueError("HTML 검색 결과 형식을 확인할 수 없습니다.") from None
    parser.finish_anchor()
    title = trim_title(" ".join(parser.page_title)).casefold()
    if any(word in title for word in GATES) or title in LOGIN_TITLES:
        raise ProviderError("blocked", "로그인 또는 접근 확인 페이지입니다. 브라우저에서 직접 확인하세요.")
    return list(parser.rows.values())


class PublicSearch:
    def __init__(self, transport=None):
        self.transport = transport or PublicTransport()

    def search(self, platform, query):
        url = search_link(platform, query)
        allowed = lambda host: host == SEARCH_HOSTS[platform]
        self.transport.check_robots(url, allowed)
        with self.transport.open(url, allowed, "text/html,application/xhtml+xml") as response:
            if response.headers.get_content_type() not in ("text/html", "application/xhtml+xml"):
                raise ProviderError("browser_required", "검색 결과 HTML을 제공하지 않습니다. 브라우저에서 직접 여세요.")
            data = response.read(MAX_HTML + 1)
            if len(data) > MAX_HTML:
                raise ProviderError("browser_required", "검색 페이지가 너무 큽니다. 브라우저에서 직접 여세요.")
            charset = response.headers.get_content_charset() or "utf-8"
        try:
            html = data.decode(charset, "replace")
        except LookupError:
            html = data.decode("utf-8", "replace")
        rows = parse_search(platform, html, url)
        if not rows:
            raise ProviderError("browser_required", "공개 HTML에 상품·게시물 링크가 없습니다. 브라우저 검색 후 결과를 가져오세요.")
        return rows

    def import_results(self, platform, html, text):
        if platform not in (*BROWSER_IMPORT_PLATFORMS, "auto"):
            raise ValueError("가져올 사이트 또는 자동 분류를 선택하세요.")
        if not isinstance(html, str) or not isinstance(text, str) or not (html.strip() or text.strip()):
            raise ValueError("복사한 검색 결과, 공유 링크 또는 HTML 파일을 넣으세요.")
        if len(html.encode("utf-8")) > MAX_HTML or len(text.encode("utf-8")) > MAX_HTML:
            raise ValueError("가져올 자료는 최대 2MB입니다.")
        platforms = BROWSER_IMPORT_PLATFORMS if platform == "auto" else (platform,)
        groups = {}
        blocked = None
        for name in platforms:
            try:
                rows = self._import_platform(name, html, text)
            except ProviderError as exc:
                blocked = str(exc)
                continue
            if rows:
                groups[name] = rows
        if not groups:
            raise ValueError(blocked or "선택한 플랫폼의 상품·게시물 주소를 찾지 못했습니다.")
        return groups

    def _import_platform(self, platform, html, text):
        rows = {}
        if html.strip():
            try:
                rows = {row["url"]: row for row in parse_search(platform, html, search_link(platform, ""), True)}
            except ProviderError:
                if not text.strip():
                    raise
        for line in text.splitlines():
            for match in URL_PATTERN.finditer(line):
                url = match[0].rstrip("),.;]}")
                link = normalize_link(platform, url, allow_short=True)
                if link and link[0] not in rows:
                    label = line[:match.start()].strip(" \t-|「」《》") if line.count("https://") == 1 else ""
                    add_row(rows, link, label)
            if len(rows) >= MAX_RESULTS:
                break
        return list(rows.values())
