"""One isolated Matrix article benchmark, Markdown output; never writes to WordPress."""
import json
import os
import re
import time
from pathlib import Path
from auto_writer import MATRIX, QWEN, load_matrix, classify, row_id, source_urls, request_json, save_json, normalized, word_count

out = Path("out/pilot")
out.mkdir(parents=True, exist_ok=True)
rows = load_matrix(MATRIX)
report, _ = classify(rows)
eligible = [row for row, item in zip(rows, report) if item["result"] == "valid_for_preflight"]
if not eligible:
    raise RuntimeError("No eligible Matrix rows")
row = min(eligible, key=lambda x: (abs(x["_min"] - 1200), str(x.get("Ưu tiên") or "P9"), row_id(x)))
brief = {k: row[k] for k in ("ID", "Tỉnh/thành", "Địa danh", "Cấp địa danh", "Phương tiện", "Từ khóa chính", "Tiêu đề SEO", "Góc nội dung") if row.get(k)}
brief["source_urls_not_verified"] = source_urls(row)
brief["min_words"] = row["_min"]
brief["max_words"] = row["_max"]
save_json(out / "brief.json", brief)
prompt = f"""Bạn là biên tập viên tiếng Việt. Viết bài hướng dẫn thực tế theo chủ đề: {row['Tiêu đề SEO']}.
Địa danh: {row['Địa danh']}; tỉnh/thành theo Matrix: {row['Tỉnh/thành']}; phương tiện: {row['Phương tiện']}.
Mục tiêu: {row['_min']}–{row['_max']} từ. Hãy phân bổ số từ cho từng phần, viết đủ nội dung thực tế trước khi kết thúc. Viết trực tiếp bằng Markdown, không JSON, không khối code, không H1.
Dòng đầu: META: mô tả 140–155 ký tự, chứa địa danh và loại xe.
Sau đó trả lời nhanh, rồi ít nhất 3 mục có tiêu đề ##, mỗi mục nhiều đoạn văn cụ thể. Cuối bài thêm ## FAQ và 3–5 câu hỏi có tiêu đề ### kèm trả lời.
Nêu cách tìm, hỏi và xác minh dịch vụ; tránh nhắc lại ý. Không bịa giá, nguồn cung, địa chỉ, luật, đường đi hay tính năng app. Không khẳng định đã kiểm chứng địa phương hoặc đã đọc nguồn. Không chèn link. Nếu không đủ căn cứ cho bài hữu ích, chỉ trả HOLD. /no_think"""
start = time.monotonic()
summary = {"id": row["ID"], "title": row["Tiêu đề SEO"], "matrix_check": "PASS",
           "wordpress": "NOT_CHECKED", "editorial": "NOT_CHECKED", "sources": "NOT_VERIFIED",
           "internal_links": "NOT_CHECKED", "publish": "DISABLED", "status": "FAIL",
           "format": "markdown", "attempts": []}

def inspect(raw, finish_reason):
    meta_match = re.match(r"^(?:\*\*)?META(?:\*\*)?\s*:\s*(.+)$", raw.splitlines()[0] if raw else "", re.I)
    meta = meta_match.group(1).strip("* ") if meta_match else ""
    body = "\n".join(raw.splitlines()[1:]) if meta_match else raw
    count = word_count(body)
    h2 = re.findall(r"^##\s+(.+)$", body, re.M)
    h3 = re.findall(r"^###\s+(.+)$", body, re.M)
    prose = re.sub(r"^#{1,6}\s+.*$", "", body, flags=re.M)
    paragraphs = [normalized(p) for p in re.split(r"\n\s*\n", prose) if normalized(p)]
    checks = {
        "complete": finish_reason == "stop",
        "word_count": row["_min"] <= count <= row["_max"],
        "meta_length": 140 <= len(meta) <= 155,
        "meta_entity": bool(meta) and normalized(row["Địa danh"]) in normalized(meta) and normalized(row["Phương tiện"]) in normalized(meta),
        "headings": len(h2) >= 4 and len(set(map(normalized, h2))) == len(h2) and not re.search(r"^#\s+", body, re.M),
        "faq": any(normalized(h) == "faq" for h in h2) and 3 <= len(h3) <= 5,
        "no_duplicate_paragraphs": len(paragraphs) == len(set(paragraphs)),
        "no_unverified_prices": not re.search(r"\b\d[\d., ]*\s*(?:₫|vnđ|vnd|đồng|k\b)", body, re.I),
        "no_html_or_links": not re.search(r"https?://|www\.|<[^>]+>", body, re.I),
    }
    failed = [key for key, ok in checks.items() if not ok]
    return {"word_count": count, "meta_length": len(meta), "h2_count": len(h2),
            "h3_count": len(h3), "checks": checks, "failed": failed,
            "status": "FAIL" if failed else "STRUCTURE_PASS_REVIEW_ONLY"}

try:
    current_prompt = prompt
    for attempt in (1, 2):
        attempt_start = time.monotonic()
        # Leave time for artifact upload; never retry beyond the job budget.
        remaining = int(1000 - (attempt_start - start))
        if remaining < 120:
            summary["reason"] = "Insufficient time for bounded repair"
            break
        response, _ = request_json(QWEN, headers={"Content-Type": "application/json"}, payload={
            "model": "local", "messages": [{"role": "user", "content": current_prompt}],
            "max_tokens": 4500, "temperature": 0.3,
            "chat_template_kwargs": {"enable_thinking": False}}, timeout=min(remaining, 720))
        choice = response["choices"][0]
        raw = (choice["message"].get("content") or "").strip()
        (out / f"attempt-{attempt}.md").write_text("# " + row["Tiêu đề SEO"] + "\n\n" + raw + "\n", encoding="utf-8")
        result = {"attempt": attempt, "usage": response.get("usage"),
                  "finish_reason": choice.get("finish_reason"),
                  "seconds": round(time.monotonic() - attempt_start, 2)}
        if raw.upper().strip(" .!") == "HOLD":
            result.update(status="HOLD", reason="Model reported insufficient evidence")
        else:
            result.update(inspect(raw, choice.get("finish_reason")))
            if result["failed"]:
                result["reason"] = "Failed checks: " + ", ".join(result["failed"])
        summary["attempts"].append(result)
        summary.update(status=result["status"], latest_attempt=attempt)
        summary["reason"] = result.get("reason", "")
        save_json(out / "qa.json", summary)
        print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
        (out / "article.md").write_text("# " + row["Tiêu đề SEO"] + "\n\n" + raw + "\n", encoding="utf-8")
        if result["status"] != "FAIL" or attempt == 2:
            break
        # One complete rewrite using the measured failures; do not override factual safeguards.
        current_prompt = prompt + f"""
Bản nháp trước chưa đạt QA. Viết lại toàn bộ bài bằng Markdown.
Số từ hiện tại: {result['word_count']}; cần {row['_min']}–{row['_max']} từ.
Meta hiện tại: {result['meta_length']} ký tự; cần 140–155 ký tự.
Các lỗi cần sửa: {', '.join(result['failed'])}.
Bổ sung hướng dẫn hữu ích còn thiếu; bỏ đoạn lặp, không bịa dữ liệu. Giữ đầy đủ tiêu đề mục và FAQ.
Bản nháp tham khảo:
{raw}
/no_think"""
except Exception as exc:
    summary["status"] = "FAIL"
    summary["reason"] = str(exc)
finally:
    summary["seconds"] = round(time.monotonic() - start, 2)
    save_json(out / "qa.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write("## Matrix pilot — one bounded repair, review only\n\n" +
                    "\n".join(f"- Attempt {x['attempt']}: {x['status']} — {x.get('word_count', 0)} words — {x.get('reason', '')}" for x in summary["attempts"]) +
                    f"\n\nFinal status: {summary['status']}; WordPress publication disabled.\n")
if summary["status"] == "FAIL":
    raise SystemExit(1)
