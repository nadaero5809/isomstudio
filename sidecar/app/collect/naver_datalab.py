"""Naver Shopping Insight rankings from the public homepage or a user paste."""
import re
import threading
from html.parser import HTMLParser

from .seller_pages import PublicTransport

HOME = "https://datalab.naver.com/index.naver"
CATEGORIES = {
    "50000000": "패션의류", "50000001": "패션잡화", "50000002": "화장품/미용",
    "50000003": "디지털/가전", "50000004": "가구/인테리어", "50000005": "출산/육아",
    "50000006": "식품", "50000007": "스포츠/레저", "50000008": "생활/건강",
    "50000009": "여가/생활편의", "50000010": "면세점", "50005542": "도서",
}
PERIODS = {"date": "일간", "week": "주간", "month": "월간"}
DEFAULT_CATEGORY = next(iter(CATEGORIES))
DATE_LABEL = re.compile(r"^\d{4}[.\-/ ]+\d{1,2}(?:[.\-/일주월 ]|$)")
ROW = re.compile(r"^(10|[1-9])[.)]?\s+(.+)$")


class HomepageRanks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks = []
        self.block = None
        self.depth = 0
        self.capture = None
        self.rank = None
        self.category = None

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        classes = (attributes.get("class") or "").split()
        if "data-default-cid" in attributes:
            self.category = attributes["data-default-cid"]
        if tag == "div":
            if self.block is not None:
                self.depth += 1
            elif "keyword_rank" in classes:
                self.block = {"date": "", "rows": []}
                self.depth = 1
        if self.block is not None:
            for field, expected_tag, expected_class in (
                ("date", "span", "title_cell"), ("rank", "em", "num"), ("keyword", "span", "title"),
            ):
                if tag == expected_tag and expected_class in classes:
                    self.capture = (tag, field, [])
                    break

    def handle_data(self, text):
        if self.capture:
            self.capture[2].append(text)

    def handle_endtag(self, tag):
        if self.capture and self.capture[0] == tag:
            _, field, parts = self.capture
            value = " ".join("".join(parts).split())
            if field == "date":
                self.block["date"] = value
            elif field == "rank":
                self.rank = int(value) if re.fullmatch(r"10|[1-9]", value) else None
            elif self.rank is not None and value and len(value) <= 120:
                self.block["rows"].append({"rank": self.rank, "keyword": value})
                self.rank = None
            self.capture = None
        if tag == "div" and self.block is not None:
            self.depth -= 1
            if not self.depth:
                if DATE_LABEL.match(self.block["date"]) and [row["rank"] for row in self.block["rows"]] == list(range(1, 11)):
                    self.blocks.append(self.block)
                self.block = None
                self.capture = None
                self.rank = None


def homepage_rank(html):
    parser = HomepageRanks()
    parser.feed(html)
    parser.close()
    if parser.category != DEFAULT_CATEGORY or not parser.blocks:
        raise ValueError("네이버 데이터랩 공개 홈에서 순위를 읽지 못했습니다.")
    return {**parser.blocks[-1], "source": "naver"}

def browser_rank(result):
    date = result.get("date")
    rows = result.get("rows")
    if (not isinstance(date, str) or len(date) > 100 or not DATE_LABEL.match(date)
            or not isinstance(rows, list) or len(rows) != 10):
        raise ValueError("데이터랩에서 유효한 순위 10개를 확인하지 못했습니다.")
    for rank, row in enumerate(rows, 1):
        if (not isinstance(row, dict) or row.get("rank") != rank
                or not isinstance(row.get("keyword"), str) or not 0 < len(row["keyword"].strip()) <= 120):
            raise ValueError("데이터랩 검색어 순위 형식이 바뀌었습니다.")
    return {"date": date, "rows": rows, "source": "naver"}


def pasted_rank(text):
    if not isinstance(text, str) or len(text) > 12000:
        raise ValueError("데이터랩 순위 텍스트를 12,000자 이내로 붙여넣으세요.")
    # A user may copy one date column or several columns from the homepage.
    candidates, rows = [], []
    date = ""
    pending_rank = None
    for raw in text.splitlines():
        line = " ".join(raw.split())
        if not line:
            continue
        if DATE_LABEL.match(line) and len(line) <= 80:
            if rows:
                candidates.append({"date": date, "rows": rows})
            date, rows, pending_rank = line, [], None
            continue
        match = ROW.fullmatch(line)
        if pending_rank is not None:
            rank, keyword = pending_rank, line
        elif match:
            rank, keyword = int(match[1]), match[2]
        elif re.fullmatch(r"10|[1-9]", line):
            pending_rank = int(line)
            continue
        else:
            continue
        pending_rank = None
        if rank == 1 and rows:
            candidates.append({"date": date, "rows": rows})
            rows = []
        if rank == len(rows) + 1 and 0 < len(keyword) <= 120:
            rows.append({"rank": rank, "keyword": keyword})
    if rows:
        candidates.append({"date": date, "rows": rows})
    if not candidates:
        raise ValueError("데이터랩에서 검색어와 순위가 함께 보이도록 복사해 붙여넣으세요.")
    latest = max(enumerate(candidates), key=lambda item: (len(item[1]["rows"]), item[0]))[1]
    return {**latest, "source": "paste"}


class Datalab:
    def __init__(self):
        self.transport = PublicTransport()
        self.lock = threading.Lock()

    def latest(self):
        with self.lock:
            def allowed(host):
                return host == "datalab.naver.com"

            self.transport.check_robots(HOME, allowed)
            with self.transport.open(HOME, allowed, "text/html") as response:
                raw = response.read(1024 * 1024 + 1)
                if len(raw) > 1024 * 1024 or "text/html" not in response.headers.get("Content-Type", "").lower():
                    raise ValueError("네이버 데이터랩 공개 페이지 응답을 읽지 못했습니다.")
            return homepage_rank(raw.decode("utf-8", errors="replace"))
