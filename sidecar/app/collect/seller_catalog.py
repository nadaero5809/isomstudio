"""Match products against local catalogs and official supplier search results."""
from collections import OrderedDict
import csv
import io
import re
import threading
import time
import unicodedata

from .providers import search_link
from .seller_pages import PAGE_HOSTS, media_url, product_url

MAX_ROWS = 500
MAX_BYTES = 384 * 1024
MAX_MATCHES = 30
MAX_SELECTED = 12
FIELDS = ("title", "brand", "model", "gtin")
OPTIONAL_COLUMNS = {"brand", "model", "gtin", "mediaurl"}


def text(value, limit):
    return " ".join(value.split())[:limit] if isinstance(value, str) else ""


def normalized(value):
    return unicodedata.normalize("NFKC", value).casefold()


def identifier(value):
    return "".join(ch for ch in normalized(value) if ch.isalnum())


def gtin(value):
    code = re.sub(r"[\s-]", "", normalized(value))
    if not code:
        return ""
    if not re.fullmatch(r"(?:[0-9]{8}|[0-9]{12,14})", code):
        raise ValueError("GTIN은 8·12·13·14자리 숫자여야 합니다.")
    checksum = sum(int(ch) * (3 if i % 2 else 1) for i, ch in enumerate(reversed(code)))
    if checksum % 10 or not int(code):
        raise ValueError("GTIN의 검증 숫자가 맞지 않습니다.")
    return code.zfill(14)


def title_tokens(value):
    tokens = set()
    for word in re.findall(r"[\u3400-\u9fff]+|[^\W_]+", normalized(value)):
        if re.fullmatch(r"[\u3400-\u9fff]+", word):
            tokens.update(word[i:i + 2] for i in range(len(word) - 1))
        elif len(word) >= 2:
            tokens.add(word)
    return tokens


def catalog_rows(raw):
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("판매자·제휴 상품 카탈로그를 선택하세요.")
    if len(raw.encode("utf-8")) > MAX_BYTES:
        raise ValueError("카탈로그는 최대 384KB입니다.")
    source = io.StringIO(raw.lstrip("\ufeff"), newline="")
    first = next((line for line in source if line.strip()), "")
    source.seek(0)
    reader = csv.reader(source, delimiter="\t" if "\t" in first else ",", strict=True)
    rows, warnings = [], []
    try:
        header = next((row for row in reader if any(cell.strip() for cell in row)), [])
        columns = [cell.strip().casefold() for cell in header]
        required = {"producturl", "title"}
        if not required.issubset(columns) or len(columns) != len(set(columns)) or not set(columns) <= required | OPTIONAL_COLUMNS:
            raise ValueError("헤더는 productUrl,title 및 선택 열 brand,model,gtin,mediaUrl을 사용하세요.")
        count = 0
        for row in reader:
            if not any(cell.strip() for cell in row):
                continue
            count += 1
            if count > MAX_ROWS:
                raise ValueError("카탈로그는 최대 500행입니다.")
            line = reader.line_num
            try:
                if len(row) != len(columns):
                    raise ValueError("헤더와 열 개수가 다릅니다.")
                cells = dict(zip(columns, (cell.strip() for cell in row)))
                platform, url, product_id = product_url(cells["producturl"])
                title = text(cells["title"], 160)
                if not title:
                    raise ValueError("상품명이 비어 있습니다.")
                code = gtin(cells.get("gtin", ""))
                video = cells.get("mediaurl")
                safe_video = media_url(video, url, platform)
                if video and not safe_video:
                    warnings.append({"line": line, "message": "직접 영상 주소를 사용할 수 없어 상품 상세 링크만 등록했습니다."})
                rows.append({
                    "platform": platform, "productUrl": url, "productId": product_id, "title": title,
                    "brand": text(cells.get("brand"), 80), "model": text(cells.get("model"), 80),
                    "gtin": code, "mediaUrl": safe_video,
                })
            except ValueError as exc:
                warnings.append({"line": line, "message": str(exc)})
    except csv.Error:
        raise ValueError(f"카탈로그 {reader.line_num}행의 따옴표나 구분자를 확인하세요.") from None
    if not rows:
        detail = f" {warnings[0]['line']}행: {warnings[0]['message']}" if warnings else ""
        raise ValueError("유효한 상품 행이 없습니다." + detail)
    return rows, warnings


def read_reference(incoming):
    if not isinstance(incoming, dict):
        raise ValueError("기준 상품 정보를 입력하세요.")
    reference = {key: text(incoming.get(key), 160 if key == "title" else 80) for key in FIELDS}
    reference["gtin"] = gtin(reference["gtin"])
    if not any(reference[key] for key in ("title", "model", "gtin")):
        raise ValueError("상품명, 모델명 또는 GTIN을 입력하세요.")
    return reference


def rank(reference, rows):
    title = title_tokens(reference["title"])
    brand = identifier(reference["brand"])
    model = identifier(reference["model"])
    code = reference["gtin"]
    candidates = {}
    for row in rows:
        other_brand = identifier(row["brand"])
        other_model = identifier(row["model"])
        other_code = row["gtin"]
        same_code = bool(code and code == other_code)
        if code and other_code and not same_code:
            continue
        if not same_code and ((brand and other_brand and brand != other_brand)
                              or (model and other_model and model != other_model)):
            continue
        other_title = title_tokens(row["title"])
        shared = title & other_title
        overlap = len(shared) / max(1, len(title | other_title))
        same_title = bool(title and title == other_title)
        if row.get("matchMode") == "image":
            level, reason, overlap = 0, "이미지 유사 후보", 0
        elif same_code:
            level, reason = 4, "GTIN 일치"
        elif model and model == other_model and brand and brand == other_brand:
            level, reason = 3, "브랜드·모델 일치"
        elif model and model == other_model:
            level, reason = 2, "모델명 일치"
        elif same_title or (len(shared) >= 2 and overlap >= .25):
            level, reason = 1, "상품명 유사"
        elif row.get("source") == "aliexpress-affiliate":
            level, reason = 0, "API 검색 결과 · 확인 필요"
        else:
            continue
        # Variants of the same listing may carry different videos. Merge only equal identities.
        product_key = (row["platform"], row["productId"])
        identity = (other_code, other_brand, other_model,
                    "" if other_code or other_model else normalized(row["title"]))
        variants = candidates.setdefault(product_key, {})
        group = variants.get(identity)
        if not group:
            group = {"row": row, "order": (level, overlap), "reason": reason, "mediaUrls": []}
            variants[identity] = group
        if (level, overlap) > group["order"]:
            group.update(row=row, order=(level, overlap), reason=reason)
        if row["mediaUrl"] and row["mediaUrl"] not in group["mediaUrls"]:
            group["mediaUrls"].append(row["mediaUrl"])
    winners = [max(variants.values(), key=lambda x: (x["order"], bool(x["mediaUrls"]))) for variants in candidates.values()]
    winners.sort(key=lambda x: (x["order"], x["row"].get("matchMode") != "image" and bool(x["mediaUrls"])), reverse=True)
    return [{
        **{key: value for key, value in group["row"].items() if key != "mediaUrl"},
        "reason": group["reason"], "mediaUrls": group["mediaUrls"][:5],
    } for group in winners[:MAX_MATCHES]], len(winners)


class SellerCatalog:
    def __init__(self, project, project_dir, read, atomic, uid, seller, affiliate, now, image_search):
        self.project = project
        self.project_dir = project_dir
        self.read = read
        self.atomic = atomic
        self.uid = uid
        self.seller = seller
        self.affiliate = affiliate
        self.now = now
        self.image_search = image_search
        self.lock = threading.RLock()
        self.live_results = OrderedDict()

    def _path(self, pid):
        return self.project_dir(pid) / "seller-catalog.json"

    def _check_path(self, pid):
        return self.project_dir(pid) / "aliexpress-search-check.json"

    def check(self, pid):
        self.project(pid)
        with self.lock:
            result = self.read(self._check_path(pid), None)
        if result is None:
            return None
        direct_ids = result.pop("directIds")
        scan_ids = list(result.pop("scanByProduct").values())
        result["selectedProducts"] = len(result["selectedProducts"])
        return {**result, **self.seller.check_outcomes(pid, direct_ids, scan_ids)}

    def _view(self, state):
        reference = state["reference"]
        rows = state.get("rows", [])
        matches, total = rank(reference, rows)
        keyword = reference["model"] or reference["gtin"] or reference["title"]
        return {
            "revision": state.get("revision"), "reference": reference, "rowCount": len(rows),
            "warnings": state.get("warnings", []), "totalMatches": total,
            "query": state.get("query"),
            **({"searchMode": "image"} if state.get("searchMode") == "image" else {}),
            "matches": [
                {**{key: value for key, value in match.items() if key != "mediaUrls"},
                 "videoCount": len(match["mediaUrls"])}
                for match in matches
            ],
            "searchLinks": [
                {"platform": platform, "url": search_link(platform, keyword)}
                for platform in PAGE_HOSTS if keyword
            ],
        }

    def get(self, pid):
        p = self.project(pid)
        initial = {"reference": {**dict.fromkeys(FIELDS, ""), "title": p["title"]}}
        with self.lock:
            view = self._view(self.read(self._path(pid), initial))
            live = self.live_results.get(pid)
        if live:
            view["live"] = self._view(live)
        return view

    def match(self, pid, body):
        self.project(pid)
        reference = read_reference(body.get("reference"))
        with self.lock:
            state = self.read(self._path(pid), {})
            if "catalog" in body:
                state["rows"], state["warnings"] = catalog_rows(body["catalog"])
            state.update(reference=reference, revision=self.uid("cat"))
            self.atomic(self._path(pid), state)
        return self._view(state)

    def set_domestic_reference(self, pid, title, brand):
        reference = read_reference({"title": title, "brand": brand})
        with self.lock:
            state = self.read(self._path(pid), {})
            state.update(reference=reference, revision=self.uid("cat"))
            self.atomic(self._path(pid), state)
            self.live_results.pop(pid, None)

    def search(self, pid, body):
        self.project(pid)
        reference = read_reference(body.get("reference"))
        start = time.monotonic()
        image_mode = "image" in body
        if image_mode:
            query = "이미지 검색"
            rows = [{**row, "matchMode": "image"} for row in self.image_search.search(body["image"])]
        else:
            query = text(body.get("query"), 120) or reference["model"] or reference["gtin"] or reference["title"]
            rows = self.affiliate.search(query)
        elapsed = round((time.monotonic() - start) * 1000)
        state = {"reference": reference, "revision": self.uid("live"), "query": query, "rows": rows}
        if image_mode:
            state["searchMode"] = "image"
        view = self._view(state)
        check = {
            "revision": state["revision"], "query": query, "checkedAt": self.now(),
            "elapsedMs": elapsed, "productCount": view["totalMatches"],
            "productsWithVideo": sum(match["videoCount"] > 0 for match in view["matches"]),
            "directVideoCount": sum(match["videoCount"] for match in view["matches"]),
            "selectedProducts": [], "directIds": [], "scanByProduct": {},
        }
        with self.lock:
            self.atomic(self._check_path(pid), check)
            self.live_results[pid] = state
            self.live_results.move_to_end(pid)
            if len(self.live_results) > 32:
                self.live_results.popitem(last=False)
        return view

    def collect(self, pid, body):
        self.project(pid)
        urls = body.get("urls")
        if (not isinstance(urls, list) or not 1 <= len(urls) <= MAX_SELECTED
                or not all(isinstance(url, str) for url in urls) or len(set(urls)) != len(urls)):
            raise ValueError("상품 후보를 1~12개 선택하세요.")
        with self.lock:
            revision = body.get("revision")
            live = self.live_results.get(pid)
            use_live = bool(live and live["revision"] == revision)
            state = live if use_live else self.read(self._path(pid), {})
            if not state or revision != state["revision"]:
                raise ValueError("검색 결과가 변경됐습니다. 후보를 다시 비교하세요.")
            matches, _ = rank(state["reference"], state.get("rows", []))
        by_url = {match["productUrl"]: match for match in matches}
        if any(url not in by_url for url in urls):
            raise ValueError("현재 검색 결과에 있는 상품만 수집할 수 있습니다.")
        records, scan_urls = [], []
        for url in urls:
            match = by_url[url]
            if match["mediaUrls"]:
                records.extend({"productUrl": url, "mediaUrl": video, "title": match["title"]}
                               for video in match["mediaUrls"])
            else:
                scan_urls.append(url)
        source = "aliexpress-affiliate" if use_live else "seller-provided-feed"
        feed = self.seller.import_feed(pid, records, source=source, discovery=state.get("searchMode")) if records else {"count": 0, "errors": []}
        scan = self.seller.scan(pid, scan_urls) if scan_urls else {"jobs": [], "errors": []}
        if use_live:
            with self.lock:
                check = self.read(self._check_path(pid), None)
                if check and check["revision"] == revision:
                    additions = {
                        "selectedProducts": urls,
                        "directIds": feed.get("itemIds", []),
                    }
                    for key, values in additions.items():
                        check[key] = list(dict.fromkeys([*check[key], *values]))
                    for job in scan["jobs"]:
                        check["scanByProduct"][job["input"]["productUrl"]] = job["id"]
                    self.atomic(self._check_path(pid), check)
        return {"registered": feed["count"], "scans": len(scan["jobs"]), "errors": feed["errors"] + scan["errors"]}
