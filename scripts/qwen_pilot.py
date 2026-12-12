"""Manual review benchmark. Only aggregate measurements leave the runner."""
import json
import re
import time
from pathlib import Path
from auto_writer import (MATRIX, classify, generate, load_matrix, normalized, qa,
                         save_json, Inventory, wp_inventory, HTTP, lab_path)


def main():
    rows = load_matrix(MATRIX)
    report, _ = classify(rows)
    eligible = {r["ID"]: r for r, item in zip(rows, report)
                if item["result"] == "valid_for_preflight"}
    try:
        inventory = Inventory(*wp_inventory(True))
    except Exception:
        inventory = None
    results, seen = [], set()
    for ident in ("AG-002-1", "BN-002-1", "CM-002-1"):
        start = time.monotonic()
        gates = {f"G{i:02}": "REVIEW" for i in range(1, 11)}
        gates.update(G02="PRIVATE_INVENTORY_REQUIRED", G03="SOURCE_REVIEW",
                     G06="UNVERIFIED", G08="NOT_RENDERED", G10="RELEASE_BLOCKED")
        m = dict(id=ident, gates=gates, status="HOLD", publish=False)
        try:
            if ident not in eligible:
                gates["G01"] = "BLOCKED"
                continue
            original = eligible[ident]
            row = dict(original, _min=1000, _max=1500)
            gates["G01"] = "CATEGORY_UNVERIFIED"
            links = []
            if inventory:
                if inventory.match(row):
                    gates["G02"] = "PUBLIC_MATCH"
                    continue
                category, links = inventory.related(row)
                if category is not None:
                    gates["G01"] = "INTENT_REVIEW"
            article = generate(row, m)
            save_json(Path("out/local") / (ident+".json"), dict(article, title=row["Tiêu đề SEO"], links=links))
            m["official_length"] = original["_min"] <= m["words"] <= original["_max"]
            m["trial_length"] = 1000 <= m["words"] <= 1500
            m["meta_chars"] = len(article["meta"])
            m["structure"] = True
            try:
                qa(row, article)
            except ValueError:
                m["structure"] = False
            if not m["structure"]:
                gates["G04"] = "CHECK_STRUCTURE"
            if not m["trial_length"]:
                gates["G05"] = "FAIL_LENGTH"
            intro = normalized(article["sections"][0]["paragraphs"][0])
            if not all(normalized(row[k]) in intro for k in ("Địa danh", "Phương tiện")):
                gates["G07"] = "CHECK_OPENING"
            paragraphs = [normalized(p) for s in article["sections"] for p in s["paragraphs"]]
            paragraphs.extend(normalized(f["answer"]) for f in article["faq"])
            if seen.intersection(paragraphs) or len(set(paragraphs)) != len(paragraphs):
                gates["G09"] = "FAIL_DUPLICATE"
            seen.update(paragraphs)
            m["links_ok"] = 0
            for link in links[:8]:
                try:
                    with HTTP.open(link["url"], timeout=10) as response:
                        if response.status == 200 and lab_path(response.url):
                            m["links_ok"] += 1
                except OSError:
                    pass
            if m["links_ok"] >= 3:
                gates["G06"] = "ANCHOR_REVIEW"
            m["status"] = "REVIEW_ONLY" if m["structure"] else "FAIL"
        except Exception as exc:
            m["error"] = type(exc).__name__
            m["status"] = "HOLD" if str(exc) == "HOLD" else "ERROR"
        finally:
            m["seconds"] = round(time.monotonic()-start, 2)
            if m.get("generation_s"):
                m["tokens_s"] = round(m["tokens"]/m["generation_s"], 2)
                m["generation_s"] = round(m["generation_s"], 2)
            results.append(m)
            save_json(Path("out/pilot/qa.json"), results)
            print(json.dumps(m), flush=True)
    if any(r["status"] != "REVIEW_ONLY" for r in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
