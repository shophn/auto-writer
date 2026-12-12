"""Offline regression tests. No model, credentials or external requests."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import auto_writer as w


class WriterTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.row = {"ID":"TEST-002-1", "Trạng thái":"CHỜ QA", "Địa danh":"Kiên Hải",
                    "Phương tiện":"xe máy", "Tiêu đề SEO":"App thuê xe máy Kiên Hải",
                    "Nguồn địa danh":"https://example.org/", "Slug đề xuất":"app-thue-xe",
                    "_min":1000, "_max":1500}
        self.calls = []

    def response(self, url, **kwargs):
        self.assertEqual(url, w.QWEN)
        task = kwargs["payload"]["messages"][0]["content"].splitlines()[-1]
        self.calls.append(task)
        n = 55 if "FAQ" in task else 165
        if len(self.calls) == 2:
            n = 45
        if task.startswith("Bổ sung"):
            n = 130
        body = "Xe máy Kiên Hải "+str(len(self.calls))+" hướng dẫn"*(n//2)
        return {"usage":{"completion_tokens":n}, "choices":[
            {"finish_reason":"stop","message":{"content":body}}]}, {}

    def article(self):
        self.metrics = {}
        with patch.object(w, "request_json", self.response):
            return w.generate(self.row, self.metrics, self.root)

    def test_targeted_repair_and_resume(self):
        article = self.article()
        self.assertEqual(self.metrics["repairs"], 1)
        self.assertIn(article["sections"][1]["heading"], self.calls[-1])
        self.assertEqual(len(self.metrics["parts"]), 6)
        self.assertEqual(w.qa(self.row, article)[0], self.metrics["words"])
        self.assertEqual(self.article(), article)
        self.assertEqual(self.metrics["calls"], 0)
        with self.assertRaises(ValueError):
            w.qa(dict(self.row, _min=1200), article)

    def test_benchmark_blocks(self):
        self.assertTrue({"ag-002-1","cm-002-1","ct-002-1"} <= w.benchmark_blocks())

    def test_protected_rows(self):
        for status in ["HOLD", "PUBLISHED"]:
            with self.assertRaises(ValueError):
                w.generate(dict(self.row, **{"Trạng thái":status}))
        args = SimpleNamespace(id="TEST-002-1", checkpoint=self.root)
        path = self.root/"checkpoint.json"
        for status in ("hold", "published", "pending_editorial_qa"):
            state = {"test-002-1":{"result":status}}
            w.save_json(path, state)
            self.assertEqual(w.make_draft(args, [(self.row, 1, [])], self.root), [])
            self.assertEqual(json.loads(path.read_text()), state)

    def test_same_intent_other_id(self):
        self.row.update({"Tỉnh/thành":"An Giang", "Góc nội dung":"Hỏi thuê trên đảo"})
        state = {"old":{"result":"pending_editorial_qa", "intent_hash":w.intent_key(self.row)}}
        w.save_json(self.root/"checkpoint.json", state)
        args = SimpleNamespace(id=None, checkpoint=self.root)
        with patch.object(w, "generate") as generate:
            self.assertEqual(w.make_draft(args, [(self.row, 1, [])], self.root), [])
            generate.assert_not_called()

    def test_links_and_markup(self):
        links = [dict(url=w.LAB+"/"+str(i), title="<script>test</script>") for i in range(3)]
        article = self.article()
        preview = w.wordpress_preview(self.row, article, links)
        self.assertEqual(preview["status"], "draft")
        self.assertEqual(preview["content"].count("<a "), 3)
        self.assertNotIn("<script>", preview["content"])
        for p in preview["content"].split("</p>"):
            self.assertLessEqual(p.count("<a "), 1)
        links[0]["url"] = "https://example.org/"
        with self.assertRaises(ValueError):
            w.wordpress_preview(self.row, article, links)

    def test_gates_and_duplicate(self):
        article = self.article()
        seen = set()
        w.review_gates(self.row, article, self.metrics, seen)
        self.assertEqual(len(self.metrics["gates"]), 10)
        self.assertEqual(self.metrics["gates"]["G10"], "RELEASE_BLOCKED")
        with self.assertRaises(ValueError):
            w.review_gates(self.row, article, self.metrics, seen)
        self.assertEqual(self.metrics["gates"]["G09"], "FAIL_DUPLICATE")

    def test_hold_and_truncation(self):
        for reason, body in [("stop","HOLD"), ("length","unfinished")]:
            payload = {"choices":[dict(finish_reason=reason, message=dict(content=body))]}
            with patch.object(w, "request_json", return_value=(payload, {})) as mock:
                with self.assertRaises(ValueError):
                    w.generate(self.row)
                mock.assert_called_once()


if __name__ == "__main__":
    unittest.main()
