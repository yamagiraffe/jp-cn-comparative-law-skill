"""Tests for jcl-compare. Run: python3 -m unittest discover -s skills/jcl-compare/tests"""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
REPO = SKILL.parent.parent
sys.path.insert(0, str(SKILL / "scripts"))

from jcl_common import kanji_to_int, label_to_num, norm_text  # noqa: E402
from kanji_map import to_common  # noqa: E402
from normalize import enrich, parse_cn_text  # noqa: E402

FIX = REPO / "tests" / "fixtures" / "env-law"
JP_KIHON = FIX / "jp" / "405AC0000000091.json"
CN_CODE = FIX / "cn" / "中华人民共和国生态环境法典_2026-03-12.json"
EXAMPLE = SKILL / "examples" / "kihon_x_code" / "comparison.json"


def run(*args):
    return subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True)


class Units(unittest.TestCase):
    def test_numerals(self):
        self.assertEqual(kanji_to_int("百二十三"), 123)
        self.assertEqual(kanji_to_int("一千二百四十二"), 1242)
        self.assertEqual(kanji_to_int("十"), 10)
        self.assertEqual(label_to_num("第二条の二"), "2-2")
        self.assertEqual(label_to_num("第一百零八条"), "108")
        self.assertEqual(label_to_num("第十条之一"), "10-1")

    def test_text(self):
        self.assertEqual(norm_text("（定義）　a, b"), "(定義)a、b")
        self.assertEqual(to_common("环境保护"), "環境保護")

    def test_cn_text_parser(self):
        class A:  # minimal argparse stand-in
            title = law_type = endpoint = retrieved_at = promulgation_date = None
            effective_date = status = issuing_body = law_id = None
        text = "\n".join(["测试法", "目录", "第一章 总则", "第二章 附则", "第一章 总则",
                          "第一条 为了测试，制定本法。", "第二条 下列行为禁止：", "（一）甲；", "（二）乙。",
                          "违反的，处罚。", "第二章 附则", "第三条 本法自公布之日起施行。"])
        doc = parse_cn_text(text, A())
        arts = doc["articles"]
        self.assertEqual([a["num"] for a in arts], ["1", "2", "3"])
        self.assertEqual(len(arts[1]["paragraphs"]), 2)
        self.assertEqual(len(arts[1]["paragraphs"][0]["items"]), 2)
        self.assertEqual(arts[2]["path"][0]["title"], "附则")


@unittest.skipUnless(JP_KIHON.exists() and CN_CODE.exists(), "fixtures missing")
class RealData(unittest.TestCase):
    def test_normalize_fixtures(self):
        for f in (JP_KIHON, CN_CODE):
            doc, warnings, errors = enrich(json.loads(f.read_text(encoding="utf-8")))
            self.assertEqual(errors, [], f)
            self.assertTrue(all(a["id"].startswith(doc["jurisdiction"] + ":") for a in doc["articles"]))
        self.assertEqual(len(doc["articles"]), 1242)

    def test_align_runs(self):
        with tempfile.TemporaryDirectory() as t:
            r = run(SKILL / "scripts" / "align.py", JP_KIHON, CN_CODE, "--chapter-cn", "总则", "-o", Path(t) / "c.json")
            self.assertEqual(r.returncode, 0, r.stderr)
            c = json.loads((Path(t) / "c.json").read_text(encoding="utf-8"))
            pairs = {(m["jp_label"], m["cn_label"]) for m in c["mutual_best"]}
            self.assertIn(("第三条", "第四条"), pairs)  # 基本理念 <-> 理念

    def test_example_verifies(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "v.json"
            comp = json.loads(EXAMPLE.read_text(encoding="utf-8"))
            for s in ("JP", "CN"):
                comp["laws"][s]["file"] = str((EXAMPLE.parent / comp["laws"][s]["file"]).resolve())
            src = Path(t) / "c.json"
            src.write_text(json.dumps(comp, ensure_ascii=False), encoding="utf-8")
            r = run(SKILL / "scripts" / "verify.py", src, "-o", out)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = run(SKILL / "scripts" / "report.py", out, "-o", Path(t) / "r.md")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("原文照合済", (Path(t) / "r.md").read_text(encoding="utf-8"))

    def test_verify_catches_errors(self):
        comp = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        for s in ("JP", "CN"):
            comp["laws"][s]["file"] = str((EXAMPLE.parent / comp["laws"][s]["file"]).resolve())
        bad = copy.deepcopy(comp)
        bad["pairs"][0]["differences"][0]["evidence"][1]["quote"] = "保护生态环境，防治污染，保障公众健康"
        bad["pairs"][6]["differences"][0].pop("baseline")
        bad["absences"].append({"side": "CN", "claim": "記念日の規定なし", "search_terms": ["生态日"]})
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "bad.json"
            src.write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
            r = run(SKILL / "scripts" / "verify.py", src)
            self.assertEqual(r.returncode, 1)
            for code in ("V4", "V6", "V7"):
                self.assertIn(code, r.stderr)
            r = run(SKILL / "scripts" / "report.py", Path(t) / "bad.verified.json", "-o", Path(t) / "r.md")
            self.assertNotEqual(r.returncode, 0)  # report refuses unverified comparisons


if __name__ == "__main__":
    unittest.main()
