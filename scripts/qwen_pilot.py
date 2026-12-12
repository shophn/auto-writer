"""Manual review benchmark. Only aggregate measurements leave the runner."""
import json
import os
import time
from pathlib import Path
from auto_writer import (MATRIX, benchmark_blocks, classify, generate, load_matrix, review_gates, save_json)


def main():
    rows = load_matrix(MATRIX)
    report, _ = classify(rows)
    eligible = {r["ID"]: r for r, item in zip(rows, report)
                if item["result"] == "valid_for_preflight"}
    results, seen = [], set()
    for ident in ("BN-002-1", "DL-002-1", "CB-002-1"):
        start = time.monotonic()
        gates = {f"G{i:02}": "REVIEW" for i in range(1, 11)}
        gates.update(G02="PRIVATE_INVENTORY_REQUIRED", G03="SOURCE_REVIEW",
                     G06="UNVERIFIED", G08="NOT_RENDERED", G10="RELEASE_BLOCKED")
        m = dict(id=ident, gates=gates, status="HOLD", publish=False)
        try:
            if ident not in eligible or ident.casefold() in benchmark_blocks():
                gates["G01"] = "BLOCKED"
                continue
            original = eligible[ident]
            row = dict(original, _min=1000, _max=1500)
            gates["G01"] = "CATEGORY_UNVERIFIED"
            m["model_b"] = os.getenv("QWEN_SIZE", "1.7")
            article = generate(row, m, Path("out/local/sections"))
            save_json(Path("out/local") / (ident+".json"), dict(article, title=row["Tiêu đề SEO"]))
            m["official_length"] = original["_min"] <= m["words"] <= original["_max"]
            m["trial_length"] = 1000 <= m["words"] <= 1500
            review_gates(row, article, m, seen)
            m["status"] = "REVIEW_ONLY"
        except Exception as exc:
            m["error"] = "TRUNCATED" if str(exc) == "Incomplete section" else type(exc).__name__
            m["status"] = "HOLD" if str(exc) == "HOLD" else "FAIL"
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
