"""Read the LAB master matrix, reconcile WordPress, and prepare Qwen review drafts."""

import argparse
import base64
from collections import Counter, defaultdict
from datetime import datetime, timezone
from hashlib import sha256
from html import unescape
from itertools import zip_longest
import json
import os
from pathlib import Path
import re
import unicodedata
from urllib.parse import urlencode, unquote, urlsplit
from urllib.request import build_opener, HTTPRedirectHandler, Request

from openpyxl import load_workbook

MATRIX = Path("matrix/LAB-PSEO-MASTER-13420.xlsx")
LAB = "https://lab.thuexemaynguyentu.com"
QWEN = "http://127.0.0.1:8080/v1/chat/completions"
STATUSES = ("publish", "draft", "pending", "future", "private", "trash")
REQUIRED = ("ID", "Tỉnh/thành", "Địa danh", "Phương tiện", "Từ khóa chính",
            "Tiêu đề SEO", "Slug đề xuất", "Danh mục WP", "Trạng thái",
            "Từ tối thiểu", "Từ tối đa", "URL thực tế", "Post ID")


def plain(value):
    return unescape(re.sub(r"<[^>]+>", "", str(value or ""))).strip()


def normalized(value):
    folded = unicodedata.normalize("NFKD", plain(value).casefold()).replace("đ", "d")
    return " ".join(re.findall(r"[a-z0-9]+", "".join(c for c in folded if not unicodedata.combining(c))))


def slug_key(value):
    return normalized(unquote(str(value or "")))


def lab_path(value):
    parsed = urlsplit(str(value or ""))
    if parsed.scheme == "https" and parsed.netloc == urlsplit(LAB).netloc:
        return unquote(parsed.path).strip("/").casefold()
    return ""


def word_limit(book, cells, value):
    if isinstance(value, str) and value.startswith("="):
        match = re.fullmatch(r"='([A-Z_]+)'!\$?([A-Z]+)\$?(\d+)", value)
        if not match:
            raise ValueError(f"Công thức giới hạn từ không được hỗ trợ: {value}")
        sheet, column, row = match.groups()
        key = (sheet, column + row)
        if key not in cells:
            cells[key] = book[sheet][key[1]].value
        value = cells[key]
    if type(value) is not int or value < 1:
        raise ValueError(f"Giới hạn từ không hợp lệ: {value}")
    return value


def load_matrix(path):
    book = load_workbook(path, read_only=True)
    try:
        rows, limit_cells = [], {}
        tabs = [(source, sheet, count) for source, _, _, sheet, role, count
                in book["INDEX"].iter_rows(min_row=2, max_col=6, values_only=True) if role == "MASTER"]
        if len(tabs) != 34 or len({t[1] for t in tabs}) != 34:
            raise ValueError("INDEX phải chỉ rõ 34 sheet Master riêng biệt")
        for source, sheet, expected in tabs:
            values = iter(book[sheet].values)
            columns = next(values)
            if not set(REQUIRED).issubset(columns) or len(columns) != len(set(columns)):
                raise ValueError(f"Header Matrix không hợp lệ: {sheet}")
            count = 0
            for number, cells in enumerate(values, 2):
                if not any(cell is not None for cell in cells):
                    continue
                row = dict(zip_longest(columns, cells))
                if not isinstance(row["ID"], str) or not row["ID"].strip():
                    raise ValueError(f"Thiếu ID ở {sheet}!{number}")
                row["_source"] = f"{source}:{sheet}!{number}"
                if row["Trạng thái"] == "CHỜ QA":
                    row["_min"] = word_limit(book, limit_cells, row["Từ tối thiểu"])
                    row["_max"] = word_limit(book, limit_cells, row["Từ tối đa"])
                    if row["_min"] > row["_max"]:
                        raise ValueError(f"Giới hạn từ đảo ngược ở {sheet}!{number}")
                rows.append(row)
                count += 1
            if count != expected:
                raise ValueError(f"Số dòng sai ở {sheet}: {count} / {expected}")
        if len(rows) != 13_420:
            raise ValueError(f"Cần 13.420 dòng, đọc được {len(rows)}")
        return rows
    finally:
        book.close()


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


HTTP = build_opener(NoRedirect())


def request_json(url, *, headers=None, payload=None, timeout=60):
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode()
    request = Request(url, data=data, headers=headers or {})
    with HTTP.open(request, timeout=timeout) as response:
        return json.load(response), response.headers


def wp_pages(resource, params, headers):
    records = []
    expected = None
    page = 1
    while True:
        query = urlencode(dict(params, page=page, per_page=100, orderby="id", order="asc"))
        batch, response_headers = request_json(f"{LAB}/wp-json/wp/v2/{resource}?{query}", headers=headers)
        total = int(response_headers["X-WP-Total"])
        pages = int(response_headers["X-WP-TotalPages"])
        if expected is None:
            expected = (total, pages)
        if not isinstance(batch, list) or expected != (total, pages):
            raise ValueError(f"Dữ liệu WordPress thay đổi trong lúc đọc {resource}")
        records.extend(batch)
        if page >= pages:
            break
        page += 1
    if len(records) != total or len({item["id"] for item in records}) != total:
        raise ValueError(f"Phân trang WordPress không đầy đủ: {resource}")
    return records


def wp_inventory(public_only):
    headers = {"User-Agent": "LAB-Auto-Writer/1.0"}
    if not public_only:
        user, password = os.environ.get("WP_LAB_USER"), os.environ.get("WP_LAB_APP_PASSWORD")
        if not user or not password:
            raise ValueError("Cần WP_LAB_USER và WP_LAB_APP_PASSWORD để đọc toàn bộ trạng thái")
        token = base64.b64encode(f"{user}:{password}".encode()).decode()
        headers["Authorization"] = f"Basic {token}"
        account, _ = request_json(f"{LAB}/wp-json/wp/v2/users/me?context=edit&_fields=capabilities",
                                  headers=headers)
        capabilities = account.get("capabilities", {})
        for name in ("edit_others_posts", "read_private_posts"):
            if not capabilities.get(name):
                raise ValueError(f"Tài khoản WordPress thiếu quyền {name}")
    posts = []
    for status in ("publish",) if public_only else STATUSES:
        params = {"status": status, "_fields": "id,slug,link,title,status,categories,generated_slug"}
        if not public_only:
            params["context"] = "edit"
        posts.extend(wp_pages("posts", params, headers))
    if len({post["id"] for post in posts}) != len(posts):
        raise ValueError("Một Post ID xuất hiện ở nhiều trạng thái trong lần đối chiếu WordPress")
    categories = wp_pages("categories", {"_fields": "id,name,parent", "hide_empty": "false"}, headers)
    return posts, categories


class Inventory:
    def __init__(self, posts, categories):
        self.keys = defaultdict(set)
        self.published = defaultdict(list)
        self.category_ids = defaultdict(list)
        self.province_categories = defaultdict(list)
        by_id = {category["id"]: category for category in categories}

        def category_path(category):
            segments, seen = [], set()
            while category:
                ident = category["id"]
                if ident in seen:
                    raise ValueError(f"Danh mục WordPress có vòng lặp: {ident}")
                seen.add(ident)
                segments.append(normalized(category["name"]))
                parent = category["parent"]
                category = by_id[parent] if parent else None
            return tuple(reversed(segments))

        for category in categories:
            path = category_path(category)
            self.category_ids[path].append(category["id"])
            if len(path) == 2 and path[0].startswith("app cho thue "):
                self.province_categories[path[1]].append(category["id"])

        for post in posts:
            for kind, value in (
                ("id", str(post["id"])),
                ("slug", slug_key(post.get("slug"))),
                ("slug", slug_key(post.get("generated_slug"))),
                ("path", lab_path(post.get("link"))),
                ("title", normalized(post["title"].get("raw") or post["title"].get("rendered"))),
            ):
                if value:
                    self.keys[kind, value].add(post["id"])
            if post["status"] == "publish" and lab_path(post.get("link")):
                for category_id in post["categories"]:
                    self.published[category_id].append(post)

    def match(self, row):
        matches = set()
        for key in (("slug", slug_key(row["Slug đề xuất"])),
                    ("path", lab_path(row["URL thực tế"])),
                    ("title", normalized(row["Tiêu đề SEO"])),
                    ("id", str(row["Post ID"] or ""))):
            matches.update(self.keys.get(key, ()))
        return sorted(matches)

    def related(self, row):
        key = tuple(normalized(part) for part in str(row["Danh mục WP"] or "").split(">"))
        category_ids = self.category_ids.get(key, [])
        if len(category_ids) != 1:
            return None, []
        category_id = category_ids[0]
        locality = set(normalized(row["Địa danh"]).split())
        if not self.published[category_id]:
            return category_id, []
        # Most provinces have one pillar per vehicle. Prefer the exact category,
        # then related vehicle rental pillars in the same province.
        nearby = [post for sibling in self.province_categories[key[-1]]
                  for post in self.published[sibling]]
        posts = sorted(self.published[category_id] + nearby, key=lambda post: (
            category_id not in post["categories"],
            -len(locality.intersection(slug_key(post["slug"]).split())), post["id"]))
        links = []
        paths = set()
        for post in posts:
            link = post["link"]
            path = lab_path(link)
            if path in paths:
                continue
            paths.add(path)
            links.append({"title": plain(post["title"].get("raw") or post["title"].get("rendered")), "url": link})
            if len(links) == 3:
                break
        return category_id, links


def row_id(row):
    return unicodedata.normalize("NFKC", row["ID"]).strip().casefold()


def source_urls(row):
    urls = []
    for key in ("Nguồn địa danh", "Nguồn địa giới", "Nguồn bổ sung"):
        urls.extend(re.findall(r'https://[^\s;<>"]+', str(row.get(key) or "")))
    return list(dict.fromkeys(urls))


def classify(rows, inventory=None):
    ids = Counter(row_id(row) for row in rows)
    slugs = Counter(slug_key(row["Slug đề xuất"]) for row in rows if row["Slug đề xuất"])
    titles = Counter(normalized(row["Tiêu đề SEO"]) for row in rows if row["Tiêu đề SEO"])
    report, candidates = [], []
    for row in rows:
        status = str(row["Trạng thái"] or "").strip().upper()
        ident = row_id(row)
        title, slug = row["Tiêu đề SEO"], row["Slug đề xuất"]
        entry = {"id": row["ID"], "source": row["_source"], "matrix_status": row["Trạng thái"],
                 "keyword": row["Từ khóa chính"], "intent": row.get("Góc nội dung"), "slug": slug}
        report.append(entry)
        if ids[ident] > 1:
            entry["duplicate_id"] = True
        if status == "HOLD":
            entry["result"] = "hold"
            continue
        matches = inventory.match(row) if inventory else []
        if matches:
            entry["wp_ids"] = matches
        if status == "PUBLISHED":
            entry["result"] = "published" if matches or not inventory else "published_unconfirmed"
        elif status != "CHỜ QA":
            entry["result"] = "status_blocked"
        elif ids[ident] > 1:
            entry["result"] = "duplicate_id"
        elif matches or row["Post ID"] or row["URL thực tế"]:
            entry["result"] = "already_on_wp" if matches else "existing_matrix_reference"
        elif slugs[slug_key(slug)] > 1 or titles[normalized(title)] > 1:
            entry["result"] = "duplicate_slug_or_title"
        elif (not title or len(title) > 65 or not re.match(r"^app (cho )?thue\b", normalized(title))
              or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", str(slug or ""))
              or not row["Địa danh"] or not row["Phương tiện"] or not source_urls(row)):
            entry["result"] = "needs_input_qa"
        elif inventory is None:
            entry["result"] = "valid_for_preflight"
        else:
            category_id, links = inventory.related(row)
            if category_id is None or len(links) < 3:
                entry["result"] = "needs_category_or_links"
                continue
            entry["result"] = "candidate"
            entry["category_id"] = category_id
            candidates.append((row, category_id, links))
    return report, candidates


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def word_count(value):
    return len(re.findall(r"\b\w+\b", value))


def article_text(value):
    return (isinstance(value, str) and bool(value.strip()) and "\n" not in value and
            not re.search(r"https?://|www\.|<[^>]*>|\]\(|^\s*#", value, re.I))


def qa(row, article):
    if not isinstance(article, dict) or set(article) != {"meta", "sections", "faq"}:
        raise ValueError("JSON bài viết không khớp cấu trúc")
    meta, sections, faq = article["meta"], article["sections"], article["faq"]
    if not article_text(meta) or not 140 <= len(meta.strip()) <= 155:
        raise ValueError("Meta ngoài 140–155 ký tự hoặc có định dạng sai")
    if not isinstance(sections, list) or len(sections) < 3 or not isinstance(faq, list) or not 3 <= len(faq) <= 5:
        raise ValueError("Cần ít nhất 3 mục nội dung và 3–5 câu FAQ")
    headings, paragraphs = [], []
    for section in sections:
        if (not isinstance(section, dict) or set(section) != {"heading", "paragraphs"}
                or not article_text(section["heading"]) or not isinstance(section["paragraphs"], list)
                or not section["paragraphs"] or not all(map(article_text, section["paragraphs"]))):
            raise ValueError("Mục nội dung phải có tiêu đề và các đoạn văn bản thuần")
        headings.append(section["heading"])
        paragraphs.extend(section["paragraphs"])
    for item in faq:
        if not isinstance(item, dict) or set(item) != {"question", "answer"} or not all(map(article_text, item.values())):
            raise ValueError("FAQ phải có câu hỏi và câu trả lời bằng văn bản thuần")
        headings.append(item["question"])
        paragraphs.append(item["answer"])
    for items in (headings, paragraphs):
        unique = {normalized(item) for item in items}
        if "" in unique or len(unique) != len(items):
            raise ValueError("Bài viết lặp tiêu đề, câu hỏi hoặc đoạn văn")
    count = word_count(" ".join(headings + paragraphs))
    if not row["_min"] <= count <= row["_max"]:
        raise ValueError(f"Số từ {count} nằm ngoài khoảng {row['_min']}–{row['_max']}")
    locality = normalized(row["Địa danh"])
    vehicle = normalized(row["Phương tiện"])
    if locality not in normalized(meta) or vehicle not in normalized(meta):
        raise ValueError("Meta thiếu địa danh hoặc loại xe")
    if re.search(r"\b\d[\d., ]*\s*(?:₫|vnđ|vnd|đồng|k\b)", " ".join(paragraphs), re.I):
        raise ValueError("Nội dung có mức giá cụ thể cần xác minh")
    return count, sha256(" ".join(map(normalized, paragraphs)).encode()).hexdigest()


def research_outline(row):
    """Use Matrix evidence only. URLs are leads, never treated as verified citations."""
    if row["Trạng thái"] != "CHỜ QA" or row.get("Post ID") or row.get("URL thực tế"):
        raise ValueError("HOLD")
    sources = source_urls(row)
    if not sources:
        raise ValueError("HOLD")
    place, vehicle = row["Địa danh"], row["Phương tiện"]
    angle = str(row.get("Góc nội dung") or row["Tiêu đề SEO"]).strip()
    plan = [f"Cách tìm {vehicle} tại {place} phù hợp với chuyến đi",
            "Thống nhất điểm giao và giờ trả xe",
            "So sánh chi phí và điều kiện đặt cọc",
            "Kiểm tra tình trạng xe khi bàn giao",
            "Xử lý sự cố và lưu bằng chứng khi trả xe"]
    return dict(intent=angle, sources=sources, verified=False, headings=plan)


def wordpress_preview(row, article, links):
    """Offline adapter. The theme renders title as H1. Never send a request."""
    from html import escape
    if not 3 <= len(links) <= 8:
        raise ValueError("Cần 3–8 liên kết")
    paths = [lab_path(item["url"]) for item in links]
    if not all(paths) or len(set(paths)) != len(paths):
        raise ValueError("Liên kết ngoài LAB hoặc trùng")
    content = []
    for section in article["sections"]:
        content.append("<h2>"+escape(section["heading"])+"</h2>")
        content.extend("<p>"+escape(p)+"</p>" for p in section["paragraphs"])
    content.append("<h2>FAQ</h2>")
    for item in article["faq"]:
        content.extend(["<h3>"+escape(item["question"])+"</h3>", "<p>"+escape(item["answer"])+"</p>"])
    for item in links:
        if not plain(item["title"]):
            raise ValueError("Thiếu anchor")
        content.append('<p><a href="'+escape(item["url"])+'">'+escape(item["title"])+'</a></p>')
    return dict(title=row["Tiêu đề SEO"], slug=row["Slug đề xuất"], content="\n".join(content),
                meta_description=article["meta"], status="draft")


def review_gates(row, article, metrics, seen):
    """Partial checks only. No automatic clearance of editorial or live-site gates."""
    gates = dict(G01="CATEGORY_INTENT_REVIEW", G02="INVENTORY_REVIEW", G03="SOURCE_REVIEW",
                 G04="RENDER_REVIEW", G05="EDITORIAL_REVIEW", G06="UNVERIFIED",
                 G07="EVIDENCE_REVIEW", G08="NOT_RENDERED", G09="SEMANTIC_REVIEW",
                 G10="RELEASE_BLOCKED")
    metrics["gates"] = gates
    sections, faq = article["sections"], article["faq"]
    paragraphs = [normalized(p) for s in sections for p in s["paragraphs"]]
    paragraphs.extend(normalized(f["answer"]) for f in faq)
    if seen.intersection(paragraphs) or len(set(paragraphs)) != len(paragraphs):
        gates["G09"] = "FAIL_DUPLICATE"
    seen.update(paragraphs)
    if not all(normalized(row[k]) in paragraphs[0] for k in ("Địa danh", "Phương tiện")):
        gates["G07"] = "CHECK_OPENING"
    if not row["_min"] <= metrics["words"] <= row["_max"]:
        gates["G05"] = "FAIL_LENGTH"
    metrics["meta_chars"] = len(article["meta"])
    metrics["structure"] = False
    try:
        result = qa(row, article)
    except ValueError as exc:
        reason = str(exc)
        if "giá cụ thể" in reason:
            gates["G03"] = "FAIL_PRICE"
        elif "lặp" in reason:
            gates["G09"] = "FAIL_DUPLICATE"
        elif not reason.startswith("Số từ"):
            gates["G04"] = "FAIL_STRUCTURE"
        raise
    metrics["structure"] = True
    if gates["G09"].startswith("FAIL"):
        raise ValueError("Trùng đoạn với bài khác")
    return result


def generate(row, metrics=None, resume=None):
    import time
    metrics = metrics if metrics is not None else {}
    metrics.update(tokens=0, calls=0, repairs=0, generation_s=0)
    brief = research_outline(row)
    topic = row["Tiêu đề SEO"]
    entity = f"{row['Phương tiện']} tại {row['Địa danh']}"
    lead = f"Bạn cần thuê {entity}? "
    endings = [
        "Hãy hỏi trước về điểm nhận xe, giấy tờ, chi phí và cách xử lý sự cố để chủ động đối chiếu các phương án trước khi quyết định.",
        "Tìm hiểu cách hỏi về điểm giao nhận, giấy tờ cần mang, chi phí và cách kiểm tra tình trạng xe trước khi ký nhận.",
        "Xem cách xác nhận điểm giao xe, so sánh chi phí và kiểm tra giấy tờ, tình trạng xe trước khi nhận.",
        "Xem cách hỏi về chi phí, kiểm tra xe và thống nhất thời gian giao nhận trước chuyến đi.",
    ]
    meta = next((lead+s for s in endings if 140 <= len(lead+s) <= 155), lead+endings[0])
    base = f"""Viết tiếng Việt cho bài “{topic}”. Góc viết: {brief['intent']}.
Chỉ viết phần được yêu cầu, văn xuôi thuần, không đề mục, danh sách, liên kết hay lời dẫn. Nêu ví dụ giả định cụ thể, không lặp ý.
Không bịa giá, địa chỉ, luật, tuyến đường, nguồn cung, trải nghiệm hay tính năng app. Không nhận đã đọc nguồn. Nếu thiếu căn cứ trả HOLD."""

    def ask(task, limit):
        cache = None
        if resume is not None:
            key = (row_id(row), fingerprint(row), os.getenv("QWEN_SIZE", "1.7"), base, task, limit)
            cache = resume / (sha256(repr(key).encode()).hexdigest()+".json")
            if cache.exists():
                return json.loads(cache.read_text(encoding="utf-8"))
        start = time.monotonic()
        response, _ = request_json(QWEN, headers={"Content-Type":"application/json"}, payload={
            "model":"local", "messages":[{"role":"user","content":base+"\n"+task+" /no_think"}],
            "max_tokens":limit, "temperature":0.35,
            "chat_template_kwargs":{"enable_thinking":False}}, timeout=300)
        metrics["generation_s"] += time.monotonic()-start
        metrics["calls"] += 1
        metrics["tokens"] += response.get("usage", {}).get("completion_tokens", 0)
        choice = response["choices"][0]
        raw = choice["message"]["content"].strip()
        if re.search(r"\bHOLD\b", raw, re.I):
            raise ValueError("HOLD")
        if not raw or choice["finish_reason"] != "stop":
            raise ValueError("Incomplete section")
        parts = [p.strip() for p in raw.splitlines() if p.strip()]
        if cache is not None and all(map(article_text, parts)):
            save_json(cache, parts)
        return parts

    def bounded(paragraphs, budget):
        # Only drop trailing complete sentences, never slice a word or a sentence.
        if word_count(" ".join(paragraphs)) <= budget:
            return paragraphs
        kept = []
        for paragraph in paragraphs:
            sentences = []
            for sentence in re.split(r"(?<=[.!?])\s+", paragraph):
                n = word_count(sentence)
                if n > budget:
                    if sentences:
                        kept.append(" ".join(sentences))
                    return kept or paragraphs
                sentences.append(sentence)
                budget -= n
            kept.append(" ".join(sentences))
        return kept

    plan = brief["headings"]
    target = min(290, max(175, (row["_min"]+50)//6))
    cap = min(300, (row["_max"]-100)//6)
    sections = []
    for i, heading in enumerate(plan):
        task = f"{heading}. Viết 3 đoạn, tổng khoảng {target} từ."
        if not i:
            task += " Trả lời thẳng nhu cầu của người đọc ngay câu đầu, nêu địa danh và loại xe."
        sections.append(dict(heading=heading, paragraphs=bounded(ask(task, 1000), cap)))
    questions = ["Nên hỏi gì nếu chưa biết chắc giờ đến?",
                 "Làm sao xác nhận người giao xe đúng hẹn là bên đã thỏa thuận?",
                 "Cần làm gì nếu muốn kéo dài thời gian thuê?"]
    faq = [dict(question=q, answer=" ".join(bounded(ask(f"Trả lời FAQ sau trong 55 từ: {q}", 500), cap//3))) for q in questions]

    def size(s):
        return word_count(" ".join(s["paragraphs"]))

    def lengths():
        return [size(s) for s in sections]+[word_count(" ".join(a["answer"] for a in faq))]

    overhead = word_count(" ".join(plan+questions))
    for section in sorted(sections, key=size):
        total = overhead+sum(lengths())
        if total >= row["_min"] or size(section) >= cap-20:
            break
        extra = min(cap-size(section), max(65, row["_min"]-total+15))
        task = f"Bổ sung một ví dụ mới khoảng {extra} từ cho mục {section['heading']}. Chỉ trả đoạn thêm, không lặp: "+ " ".join(section["paragraphs"])
        section["paragraphs"].extend(bounded(ask(task, 800), cap-size(section)))
        metrics["repairs"] += 1
    metrics.update(parts=lengths(), words=overhead+sum(lengths()))
    return dict(meta=meta, sections=sections, faq=faq)


def fingerprint(row):
    fields = {key: value for key, value in row.items() if not key.startswith("_")}
    return sha256(json.dumps(fields, sort_keys=True, default=str, ensure_ascii=False).encode()).hexdigest()


def intent_key(row):
    fields = ("Tỉnh/thành", "Địa danh", "Phương tiện", "Góc nội dung")
    values = [normalized(row.get(k)) for k in fields]
    return sha256(json.dumps(values).encode()).hexdigest() if all(values) else None


def benchmark_blocks():
    path = Path(__file__).resolve().parents[1] / "docs" / "benchmark-v2.json"
    return {value.casefold() for value in json.loads(path.read_text(encoding="utf-8"))["blocked"]}


def make_draft(args, candidates, output):
    state_path = args.checkpoint / "checkpoint.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    outcome = []
    previous_hashes = {entry["body_hash"] for entry in state.values() if "body_hash" in entry}
    existing_intents = {entry["intent_hash"] for entry in state.values()
                        if entry.get("intent_hash") and entry.get("result") in
                        ("pending_editorial_qa", "published")}
    blocked = benchmark_blocks()
    candidates.sort(key=lambda item: (str(item[0].get("Ưu tiên") or "P9"), row_id(item[0])))
    for row, category_id, links in candidates:
        ident = row_id(row)
        if ident in blocked:
            continue
        if args.id and ident != args.id.strip().casefold():
            continue
        row_hash = fingerprint(row)
        existing = state.get(ident, {})
        if str(existing.get("result", "")).casefold() in {"pending_editorial_qa", "published", "hold"}:
            continue
        if not args.id and existing.get("row_hash") == row_hash:
            continue
        intent = intent_key(row)
        if intent and intent in existing_intents:
            continue
        entry = {"id": row["ID"], "row_hash": row_hash, "intent_hash": intent,
                 "utc": datetime.now(timezone.utc).isoformat(), "result": "qa_failed"}
        try:
            metrics = entry["metrics"] = {}
            article = generate(row, metrics, args.checkpoint / "sections")
            count, body_hash = review_gates(row, article, metrics, set())
            metrics["gates"]["G02"] = "SEMANTIC_INTENT_REVIEW"
            if body_hash in previous_hashes:
                metrics["gates"]["G09"] = "FAIL_DUPLICATE"
                raise ValueError("Thân bài trùng bản nháp đã có")
            preview = wordpress_preview(row, article, links)
            for item in links:
                # Each URL was taken from published LAB posts in the resolved category.
                with HTTP.open(Request(item["url"], method="GET", headers={"User-Agent": "LAB-Auto-Writer/1.0"}),
                               timeout=30) as response:
                    if response.status != 200 or not lab_path(response.url):
                        raise ValueError("Internal link chưa xác minh được HTTP 200")
            metrics["gates"]["G06"] = "ANCHOR_REVIEW"
            draft = dict(article, preview=preview, id=row["ID"], title=row["Tiêu đề SEO"], slug=row["Slug đề xuất"],
                         category_id=category_id, word_count=count, internal_links=links,
                         source_urls=source_urls(row), result="pending_editorial_qa")
            name = sha256(ident.encode()).hexdigest()[:20] + ".json"
            save_json(args.checkpoint / "drafts" / name, draft)
            save_json(output / "drafts" / name, draft)
            entry.update(result="pending_editorial_qa", body_hash=body_hash, draft=f"drafts/{name}")
            previous_hashes.add(body_hash)
        except (ValueError, OSError) as exc:
            if str(exc) == "HOLD":
                entry["result"] = "hold"
            entry["reason"] = str(exc) if isinstance(exc, ValueError) else type(exc).__name__
        state[ident] = entry
        save_json(state_path, state)
        outcome.append(entry)
        break
    save_json(output / "generation.json", outcome)
    return outcome


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("validate", "audit-public", "preflight", "generate"))
    parser.add_argument("--matrix", type=Path, default=MATRIX)
    parser.add_argument("--output", type=Path, default=Path("out"))
    parser.add_argument("--checkpoint", type=Path)
    parser.add_argument("--id")
    args = parser.parse_args()
    if args.mode == "generate" and args.checkpoint is None:
        parser.error("generate cần --checkpoint")
    rows = load_matrix(args.matrix)
    posts, categories = [], []
    if args.mode != "validate":
        posts, categories = wp_inventory(args.mode == "audit-public")
    inventory = Inventory(posts, categories) if args.mode != "validate" else None
    report, candidates = classify(rows, inventory)
    if args.mode == "audit-public":
        for entry in report:
            if entry["result"] == "candidate":
                entry["result"] = "candidate_public_only"
    duplicate_ids = {row_id(row) for row, entry in zip(rows, report) if entry.get("duplicate_id")}
    summary = {
        "mode": args.mode, "matrix_rows": len(rows),
        "matrix_statuses": Counter(row["Trạng thái"] for row in rows),
        "duplicate_id_groups": len(duplicate_ids),
        "duplicate_id_rows": sum(entry.get("duplicate_id", False) for entry in report),
        "wp_statuses": Counter(post["status"] for post in posts),
        "results": Counter(entry["result"] for entry in report),
    }
    save_json(args.output / "preflight.json", {"summary": summary, "rows": report})
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if args.mode == "generate":
        outcome = make_draft(args, candidates, args.output)
        print(json.dumps(Counter(entry["result"] for entry in outcome), ensure_ascii=False))
        if not outcome and args.id:
            print("ID không đủ điều kiện hoặc đã có checkpoint biên tập.")


if __name__ == "__main__":
    main()
