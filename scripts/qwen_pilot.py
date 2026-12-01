"""One isolated Matrix article benchmark; never writes to WordPress."""
import json
import os
import time
from pathlib import Path
from auto_writer import MATRIX, QWEN, load_matrix, classify, row_id, source_urls, request_json, qa, save_json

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
prompt = """Viết một bài SEO tiếng Việt hoàn chỉnh theo brief. Trả duy nhất JSON gồm meta (140–155 ký tự, có địa danh và loại xe), sections (ít nhất 3 mục, mỗi mục gồm heading và paragraphs là mảng chuỗi), faq (3–5 mục gồm question và answer). Hướng tới số từ tối thiểu trong brief, không vượt tối đa. Mỗi đoạn là văn bản thuần, không xuống dòng, không HTML, URL hay Markdown. Trả lời trực tiếp nhu cầu ngay đầu, hướng dẫn thực tế, không lặp ý, không nhồi từ khóa. Không bịa giá, luật, địa chỉ, tuyến đường, nguồn cung, dịch vụ hay app đang hoạt động. Nguồn trong brief chưa được đọc, không khẳng định đã xác minh. Nếu thiếu căn cứ, trả {"hold":true}. /no_think
Brief: """ + json.dumps(brief, ensure_ascii=False)
start = time.monotonic()
summary = {"id": row["ID"], "title": row["Tiêu đề SEO"], "matrix_check": "PASS", "wordpress": "NOT_CHECKED", "editorial": "NOT_CHECKED", "sources": "NOT_VERIFIED", "publish": "DISABLED", "status": "FAIL"}
try:
    response, _ = request_json(QWEN, headers={"Content-Type": "application/json"}, payload={
        "model":"local","messages":[{"role":"user","content":prompt}],
        "max_tokens":4500,"temperature":0.3,"chat_template_kwargs":{"enable_thinking":False},
        "response_format":{"type":"json_object"}}, timeout=780)
    choice = response["choices"][0]
    raw = choice["message"].get("content") or ""
    (out / "raw.txt").write_text(raw, encoding="utf-8")
    summary.update(usage=response.get("usage"), finish_reason=choice.get("finish_reason"))
    article = json.loads(raw)
    save_json(out / "article.json", article)
    if isinstance(article, dict) and isinstance(article.get("sections"), list):
        lines = ["# " + row["Tiêu đề SEO"], "", str(article.get("meta", "")), ""]
        for section in article["sections"]:
            if isinstance(section, dict):
                lines.extend(["## " + str(section.get("heading", "")), ""])
                lines.extend(str(p) + "\n" for p in section.get("paragraphs", []) if isinstance(p,str))
        if isinstance(article.get("faq"), list):
            lines.extend(["## FAQ", ""])
            for item in article["faq"]:
                if isinstance(item, dict):
                    lines.extend(["### " + str(item.get("question","")), "", str(item.get("answer","")), ""])
        (out / "article.md").write_text("\n".join(lines), encoding="utf-8")
    if article == {"hold": True}:
        summary.update(status="HOLD", reason="Model reported insufficient evidence")
    else:
        if choice.get("finish_reason") != "stop":
            raise ValueError("Incomplete model output")
        count, _ = qa(row, article)
        summary.update(status="STRUCTURE_PASS_REVIEW_ONLY", word_count=count)
except Exception as exc:
    summary["reason"] = str(exc)
finally:
    summary["seconds"] = round(time.monotonic()-start,2)
    save_json(out / "qa.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"],"a",encoding="utf-8") as f:
            f.write("## Matrix pilot — review only\n\n" + "\n".join(f"- {k}: {v}" for k,v in summary.items()) + "\n")
if summary["status"] == "FAIL":
    raise SystemExit(1)
