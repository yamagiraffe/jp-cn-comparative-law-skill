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
LABOR = REPO / "tests" / "fixtures" / "labor"
JP_ROKEI = LABOR / "jp" / "419AC0000000128.json"
CN_LAODONG = LABOR / "cn" / "中华人民共和国劳动合同法_2012-12-28.json"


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
            self.assertIn("bundle.py", r.stderr)  # without embeddings: points to the model-judgement route
            c = json.loads((Path(t) / "c.json").read_text(encoding="utf-8"))
            self.assertEqual(c["mode"], "form_only")
            self.assertEqual(c["mutual_best"], [])
            row = next(x for x in c["jp_to_cn"] if x["label"] == "第三条")
            self.assertIsNone(row["no_clear_counterpart"])  # not judged without embeddings
            self.assertNotIn("dimensions", row)  # no field-specific dictionaries any more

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


@unittest.skipUnless(JP_KIHON.exists() and CN_CODE.exists(), "fixtures missing")
class Approaches(unittest.TestCase):
    def _verify(self, comp):
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "c.json"
            src.write_text(json.dumps(comp, ensure_ascii=False), encoding="utf-8")
            return run(SKILL / "scripts" / "verify.py", src)

    def _base(self):
        comp = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        for s in ("JP", "CN"):
            comp["laws"][s]["file"] = str((EXAMPLE.parent / comp["laws"][s]["file"]).resolve())
        return comp

    def test_missing_approach_is_error(self):
        comp = self._base()
        comp.pop("approach")
        r = self._verify(comp)
        self.assertEqual(r.returncode, 1)
        self.assertIn("V10", r.stderr)

    def test_structural_requires_outline(self):
        comp = self._base()
        comp["approach"] = {"primary": "structural", "chosen_by": "user", "user_request": "構造を比べて",
                            "reason": "ユーザーの指定"}
        r = self._verify(comp)
        self.assertEqual(r.returncode, 1)
        self.assertIn("structure.JP", r.stderr)
        comp["structure"] = {"JP": "単行の基本法(3章46条)", "CN": "法典(総則編ほか)"}
        self.assertEqual(self._verify(comp).returncode, 0)

    def test_textual_requires_both_sides(self):
        comp = self._base()
        comp["approach"] = {"primary": "textual", "chosen_by": "agent", "reason": "文言の違いを問う質問"}
        r = self._verify(comp)  # P13 cites only the CN article although both sides are paired
        self.assertEqual(r.returncode, 1)
        self.assertIn("V10 P13", r.stderr)
        self.assertNotIn("V10 P08", r.stderr)  # P08 has both sides across its differences

    def test_absence_needs_equivalents(self):
        comp = self._base()
        comp["absences"][0].pop("equivalents_considered")
        comp["pairs"][2].pop("equivalents_considered")  # P03, cn_only
        r = self._verify(comp)
        self.assertEqual(r.returncode, 1)  # functional approach: error
        self.assertIn("V11 absences[0]", r.stderr)
        self.assertIn("V11 P03", r.stderr)
        comp["approach"]["primary"] = "stringency"  # other approaches: warning only
        r = self._verify(comp)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("[warn] V11", r.stderr)

    def test_false_friend_warning(self):
        comp = self._base()
        p = next(x for x in comp["pairs"] if x["pair_id"] == "P07")  # 地方政府の責務
        p["relation"] = "equivalent"
        r = self._verify(comp)
        self.assertIn("V12 P07", r.stderr)
        self.assertIn("地方公共団体", r.stderr)

    def test_purpose_and_emphasis(self):
        comp = self._base()
        comp["approach"].pop("purpose")
        comp["approach"]["emphasis"] = "どちらでも"
        r = self._verify(comp)
        self.assertEqual(r.returncode, 1)
        self.assertIn("purpose", r.stderr)
        self.assertIn("emphasis", r.stderr)

    def test_align_with_embeddings(self):
        """Synthetic vectors: JP art10 and CN art15 identical, everything else orthogonal-ish."""
        import embed
        from jcl_common import load_law
        jp, cn = load_law(JP_KIHON), load_law(CN_CODE)
        with tempfile.TemporaryDirectory() as t:
            def write(law, path, special):
                vecs = {}
                for i, a in enumerate(a for a in law["articles"] if a.get("id")):
                    v = [0.0] * 8
                    v[i % 7] = 1.0
                    if a["id"] == special:
                        v = [0.0] * 7 + [1.0]
                    vecs[a["id"]] = {"sha": "x", "v": v}
                Path(path).write_text(json.dumps({"schema": embed.SCHEMA, "model": "test", "law": {
                    "jurisdiction": law["jurisdiction"]}, "vectors": vecs}), encoding="utf-8")
            jid, cid = "JP:405AC0000000091:art10", "CN:96630961659b4d87a65b7b1c595097fa:art15"
            write(jp, Path(t) / "j.json", jid)
            write(cn, Path(t) / "c.json", cid)
            r = run(SKILL / "scripts" / "align.py", JP_KIHON, CN_CODE, "--chapter-cn", "总则",
                    "--embeddings", Path(t) / "j.json", Path(t) / "c.json", "-o", Path(t) / "out.json")
            self.assertEqual(r.returncode, 0, r.stderr)
            out = json.loads((Path(t) / "out.json").read_text(encoding="utf-8"))
            row = next(x for x in out["jp_to_cn"] if x["id"] == jid)
            self.assertEqual(row["candidates"][0]["id"], cid)
            self.assertEqual(row["candidates"][0]["detail"]["semantic"], 1.0)
            self.assertEqual(out["embedding_model"], "test")
            self.assertEqual(out["mode"], "embedding")
            self.assertIn((jid, cid), {(m["jp"], m["cn"]) for m in out["mutual_best"]})
            self.assertFalse(row["no_clear_counterpart"])

    def test_embed_check_without_backend(self):
        import importlib.util as u
        if u.find_spec("fastembed") or u.find_spec("sentence_transformers"):
            self.skipTest("embedding backend installed")
        r = run(SKILL / "scripts" / "embed.py", "--check")
        self.assertEqual(r.returncode, 1, r.stderr)
        out = json.loads(r.stdout)
        self.assertIs(out["ready"], False)
        self.assertEqual(out["recommend"], "bundle")
        self.assertIsNone(out["backend"])
        self.assertIsNone(out["hub_reachable"])  # no network attempt without a backend
        self.assertTrue(out["note"])

    def test_embed_requires_laws_without_check(self):
        self.assertNotEqual(run(SKILL / "scripts" / "embed.py").returncode, 0)
        self.assertEqual(run(SKILL / "scripts" / "embed.py", "--check", JP_KIHON).returncode, 2)  # not silently ignored

    def test_embed_model_cached_looks_at_files_only(self):
        import embed
        m = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            self.assertFalse(embed.model_cached(m, [root, root / "missing"]))
            d = root / "models--qdrant--paraphrase-multilingual-MiniLM-L12-v2-onnx-Q" / "snapshots" / "x"
            d.mkdir(parents=True)
            self.assertFalse(embed.model_cached(m, [root]))  # folder without weights = interrupted download
            (d / "model_optimized.onnx").write_bytes(b"")
            self.assertTrue(embed.model_cached(m, [root]))
            self.assertFalse(embed.model_cached("intfloat/multilingual-e5-large", [root]))

    def test_zscores(self):
        import align
        z = align.zscores([1.0, 2.0, 3.0])
        self.assertAlmostEqual(sum(z), 0.0)
        self.assertEqual(align.zscores([5.0, 5.0]), [0.0, 0.0])

    def test_structural_align_outline(self):
        with tempfile.TemporaryDirectory() as t:
            r = run(SKILL / "scripts" / "align.py", JP_KIHON, CN_CODE, "--approach", "structural",
                    "-o", Path(t) / "c.json")
            self.assertEqual(r.returncode, 0, r.stderr)
            c = json.loads((Path(t) / "c.json").read_text(encoding="utf-8"))
            self.assertIn("structure_outline", c)
            self.assertEqual(c["structure_outline"]["CN"][0]["first"], "第一条")


@unittest.skipUnless(JP_KIHON.exists() and CN_CODE.exists(), "fixtures missing")
class ReportLanguage(unittest.TestCase):
    """報告はユーザーが質問に使った言語(report_language)で出し、引用は原文のまま。"""

    def _base(self, lang=None):
        comp = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        for s in ("JP", "CN"):
            comp["laws"][s]["file"] = str((EXAMPLE.parent / comp["laws"][s]["file"]).resolve())
        if lang is None:
            comp.pop("report_language", None)
        else:
            comp["report_language"] = lang
        return comp

    def _run(self, comp):
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "c.json"
            src.write_text(json.dumps(comp, ensure_ascii=False), encoding="utf-8")
            v = run(SKILL / "scripts" / "verify.py", src)
            r = run(SKILL / "scripts" / "report.py", Path(t) / "c.verified.json", "-o", Path(t) / "r.md")
            md = (Path(t) / "r.md").read_text(encoding="utf-8") if r.returncode == 0 else ""
            return v, r, md

    def test_japanese_report(self):
        v, r, md = self._run(self._base("ja"))
        self.assertEqual(v.returncode, 0, v.stderr)
        self.assertNotIn("V13", v.stderr)
        self.assertNotIn("V4", v.stderr)          # CN quotes carry translations; JP quotes need none
        for s in ("## 対応表", "## 留意事項", "参考訳(非公式)", "中国法の日本語訳はすべて参考訳(非公式)"):
            self.assertIn(s, md)

    def test_english_report(self):
        comp = self._base("en")
        quote = comp["pairs"][0]["differences"][0]["evidence"][0]["quote"]
        v, r, md = self._run(comp)
        self.assertEqual(v.returncode, 0, v.stderr)
        self.assertRegex(v.stderr, r"V4.*JP:")    # JP quotes now need an English translation
        self.assertRegex(v.stderr, r"V4.*CN:")    # a Japanese translation_ja does not count
        self.assertRegex(v.stderr, r"V13.*translation_ja")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("Reference translation (unofficial)", md)   # translation_ja is not shown
        for ev in comp["pairs"][0]["differences"][0]["evidence"]:
            ev["translation"] = "An English reference translation"
        v, r, md = self._run(comp)
        for s in ("## Correspondence table", "## Notes", "Reference translation (unofficial): An English", "Functional comparison"):
            self.assertIn(s, md)
        for s in ("## 対応表", "## 留意事項", "原文照合済", "日本語訳"):
            self.assertNotIn(s, md)
        self.assertIn(quote, md)                  # quotes stay in the original

    def test_chinese_report(self):
        comp = self._base("zh-CN")
        for p in comp["pairs"]:                   # translations are written in the report language
            for d in p["differences"]:
                for ev in d["evidence"]:
                    ev.pop("translation_ja", None)
                    if ev["article"].startswith("JP:"):
                        ev["translation"] = "参考译文"
        v, r, md = self._run(comp)
        self.assertEqual(v.returncode, 0, v.stderr)
        self.assertNotIn("V4", v.stderr)          # CN quotes need no translation in a Chinese report
        for s in ("## 对照表", "## 注意事项", "参考译文(非官方)", "功能比较"):
            self.assertIn(s, md)
        self.assertNotIn("## 対応表", md)

    def test_missing_language_warns_and_defaults_to_japanese(self):
        v, r, md = self._run(self._base(None))
        self.assertEqual(v.returncode, 0, v.stderr)
        self.assertIn("V13", v.stderr)
        self.assertIn("## 対応表", md)

    def test_invalid_language_is_error(self):
        v, r, md = self._run(self._base("日本語"))
        self.assertEqual(v.returncode, 1)
        self.assertIn("V13", v.stderr)

    def test_other_language_falls_back_to_english_labels(self):
        for lang in ("ko", "zh-TW", "zh-Hant"):
            v, r, md = self._run(self._base(lang))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("## Correspondence table", md, lang)
            self.assertIn("Translate the headings", r.stderr, lang)

    def test_reserved_label_keys_are_not_languages(self):
        with tempfile.TemporaryDirectory() as t:
            comp = self._base("fallback")
            src = Path(t) / "c.json"
            src.write_text(json.dumps(comp, ensure_ascii=False), encoding="utf-8")
            run(SKILL / "scripts" / "verify.py", src)
            r = run(SKILL / "scripts" / "report.py", Path(t) / "c.verified.json", "--draft", "-o", Path(t) / "r.md")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("## Correspondence table", (Path(t) / "r.md").read_text(encoding="utf-8"))

    def test_new_field_names(self):
        comp = self._base("ja")
        p = comp["pairs"][0]
        p["topic"], p["summary"] = p.pop("topic_ja"), p.pop("summary_ja")
        d = p["differences"][0]
        d["summary"] = d.pop("summary_ja")
        v, r, md = self._run(comp)
        self.assertEqual(v.returncode, 0, v.stderr)
        self.assertIn(f"### P01 {p['topic']}", md)
        self.assertIn(d["summary"], md)

    def test_labels_complete(self):
        labels = json.loads((SKILL / "references" / "report_labels.json").read_text(encoding="utf-8"))
        approaches = json.loads((SKILL / "references" / "approaches.json").read_text(encoding="utf-8"))
        import verify
        for lang in ("en", "zh"):
            T = labels[lang]
            self.assertEqual(set(T), set(labels["ja"]) | {"axes", "approaches"}, lang)
            self.assertEqual(set(T["approaches"]), {a["id"] for a in approaches["approaches"]}, lang)
            for a in T["approaches"].values():
                self.assertEqual(set(a), {"name", "summary", "unit", "limits"}, lang)
            self.assertEqual(set(T["diff_type"]), verify.DIFF_TYPES, lang)
            self.assertEqual(set(T["purpose"]), set(approaches["purposes"]), lang)
            self.assertEqual(set(T["emphasis"]), set(approaches["emphasis"]), lang)
            axis_values = {v for ax in approaches["axes"].values() for v in ax["values"]}
            self.assertEqual(set(T["axes"]), axis_values, lang)


class Assemble(unittest.TestCase):
    def test_parts_roundtrip(self):
        ex = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        head = {k: v for k, v in ex.items() if k not in ("pairs", "absences", "conclusions", "limitations")}
        pairs = ex["pairs"]
        parts = {"00_head.json": head,
                 "10_a.json": {"pairs": pairs[:2]},
                 "20_b.json": {"pairs": pairs[2:]},
                 "90_tail.json": {k: ex[k] for k in ("absences", "conclusions", "limitations") if k in ex}}
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "parts"
            d.mkdir()
            for n, v in parts.items():
                (d / n).write_text(json.dumps(v, ensure_ascii=False), encoding="utf-8")
            out = EXAMPLE.parent / "_assembled_test.json"
            try:
                r = run(SKILL / "scripts" / "assemble.py", d, "-o", out)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(json.loads(out.read_text(encoding="utf-8")), ex)
                # duplicate pair_id is rejected
                (d / "30_dup.json").write_text(json.dumps({"pairs": pairs[:1]}), encoding="utf-8")
                self.assertNotEqual(run(SKILL / "scripts" / "assemble.py", d, "-o", out).returncode, 0)
            finally:
                out.unlink(missing_ok=True)


class Evaluation(unittest.TestCase):
    def test_candidates_file(self):
        """evaluate.py --candidates scores any candidates file (e.g. bundle.py merge output) by list order."""
        g = SKILL / "references" / "gold" / "rokei_x_laodong_hetong.json"
        gold = json.loads(g.read_text(encoding="utf-8"))["gold"]
        rows = []
        for jn, ok in gold.items():
            cands = [{"id": f"CN:x:art{n}"} for n in (["99"] + ok if jn == "16" else ok or ["98"])]
            rows.append({"id": f"JP:419AC0000000128:art{jn}", "no_clear_counterpart": not ok, "candidates": cands})
        with tempfile.TemporaryDirectory() as t:
            c = Path(t) / "c.json"
            c.write_text(json.dumps({"schema": "jcl-alignment-candidates/0.1", "mode": "llm", "jp_to_cn": rows}),
                         encoding="utf-8")
            r = run(SKILL / "scripts" / "evaluate.py", "--candidates", g, c)
            self.assertEqual(r.returncode, 0, r.stderr)
            res = next(iter(json.loads(r.stdout)["results"].values()))
            n = sum(1 for v in gold.values() if v)
            self.assertAlmostEqual(res["P@1"], (n - 1) / n)  # art16 has a wrong first candidate
            self.assertAlmostEqual(res["R@3"], 1.0)
            self.assertAlmostEqual(res["flag_accuracy"], 1.0)

    def test_metrics(self):
        from evaluate import ranking_metrics
        rows = [{"gold": {"b"}, "cands": [("a", [0.9]), ("b", [0.5])]},
                {"gold": {"a"}, "cands": [("a", [0.8]), ("b", [0.1])]},
                {"gold": set(), "cands": [("a", [0.3])]}]
        m = ranking_metrics(rows, lambda x: x[0])
        self.assertAlmostEqual(m["P@1"], 0.5)
        self.assertAlmostEqual(m["MRR"], 0.75)

    def test_gold_files_valid(self):
        for p in (SKILL / "references" / "gold").glob("*.json"):
            g = json.loads(p.read_text(encoding="utf-8"))
            self.assertEqual(g["schema"], "jcl-gold/0.1")
            self.assertTrue((p.parent / g["jp"]).exists(), p)
            self.assertTrue((p.parent / g["cn"]).exists(), p)


@unittest.skipUnless(JP_ROKEI.exists() and CN_LAODONG.exists(), "labor fixtures missing")
class Bundles(unittest.TestCase):
    """段階2・3: 章で絞った束と推定トークン数、モデルの答えの検査と統合。"""

    MAP = {"groups": [{"jp": ["期間の定めのある労働契約"], "cn": ["劳动合同的订立", "劳动合同的解除和终止"]},
                      {"jp": ["16"], "cn": ["劳动合同的解除和终止"]}]}

    def _make(self, t):
        mp = Path(t) / "map.json"
        mp.write_text(json.dumps(self.MAP, ensure_ascii=False), encoding="utf-8")
        r = run(SKILL / "scripts" / "bundle.py", "make", JP_ROKEI, CN_LAODONG, "--map", mp,
                "--out-dir", Path(t) / "b", "--size", "10")
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout), json.loads((Path(t) / "b" / "manifest.json").read_text(encoding="utf-8"))

    def test_outline(self):
        r = run(SKILL / "scripts" / "bundle.py", "outline", JP_ROKEI, CN_LAODONG)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("期間の定めのある労働契約", r.stdout)
        self.assertIn("劳动合同的解除和终止", r.stdout)

    @staticmethod
    def _nums(ids):
        return [i.rsplit("art", 1)[1] for i in ids]

    def _bundle_with(self, man, num):
        return next(b for b in man["bundles"] if num in self._nums(b["jp"]))

    def test_make_narrows_and_estimates(self):
        with tempfile.TemporaryDirectory() as t:
            out, man = self._make(t)
            b17 = self._bundle_with(man, "17")
            self.assertEqual(self._nums(b17["jp"]), ["17", "18", "19"])
            pool = {int(c) for c in self._nums(b17["cn_pool"])}
            self.assertEqual(pool, set(range(7, 29)) | set(range(36, 51)))  # 订立 + 解除和终止 only
            self.assertEqual({int(c) for c in self._nums(self._bundle_with(man, "16")["cn_pool"])}, set(range(36, 51)))
            self.assertEqual(len(self._bundle_with(man, "1")["cn_pool"]), 98)  # outside the map: whole CN law
            self.assertEqual(sorted(int(n) for b in man["bundles"] for n in self._nums(b["jp"])), list(range(1, 22)))
            est = out["estimate"]
            self.assertEqual(est["bundles"], len(man["bundles"]))
            self.assertGreater(est["tier2_subagents"]["input_tokens"], est["tier3_self"]["input_tokens"])
            self.assertEqual(est["tier3_self"]["main_context_tokens"],
                             est["tier3_self"]["input_tokens"] + est["tier3_self"]["output_tokens"])
            text = (Path(t) / "b" / b17["file"]).read_text(encoding="utf-8")
            self.assertIn(b17["jp"][0], text)
            self.assertIn(str((Path(t) / "b" / b17["answer"]).resolve()), text)

    def test_map_keys_numbers_and_union(self):
        """CN chapters by number ("第二章"), single article numbers, and a JP article in two groups."""
        self.MAP = {"groups": [{"jp": ["18"], "cn": ["第二章"]},
                               {"jp": ["期間の定めのある労働契約"], "cn": ["第四章"]}]}
        with tempfile.TemporaryDirectory() as t:
            _, man = self._make(t)
            b18 = self._bundle_with(man, "18")
            self.assertEqual(self._nums(b18["jp"]), ["18"])  # its pool differs from 17 and 19
            self.assertEqual({int(c) for c in self._nums(b18["cn_pool"])}, set(range(7, 29)) | set(range(36, 51)))
            self.assertEqual({int(c) for c in self._nums(self._bundle_with(man, "17")["cn_pool"])}, set(range(36, 51)))
            r = run(SKILL / "scripts" / "bundle.py", "outline", JP_ROKEI, CN_LAODONG)
            self.assertIn("第二章 劳动合同的订立", r.stdout)
            self.assertIn("| 7-28 |", r.stdout)

    def test_merge_checks_and_writes_candidates(self):
        with tempfile.TemporaryDirectory() as t:
            _, man = self._make(t)
            d = Path(t) / "b"
            merge = lambda *extra: run(SKILL / "scripts" / "bundle.py", "merge", d, "-o", Path(t) / "c.json", *extra)  # noqa: E731
            r = merge()
            self.assertNotEqual(r.returncode, 0)  # answers missing
            self.assertIn("bundle_01.answer.json がありません", r.stderr)
            for b in man["bundles"]:
                answers = [{"jp": j, "no_counterpart": False,
                            "candidates": [{"cn": b["cn_pool"][0], "confidence": 0.7, "why": "テスト"}]} for j in b["jp"]]
                (d / b["answer"]).write_text(json.dumps({"bundle": b["name"], "answers": answers}), encoding="utf-8")
            b16 = self._bundle_with(man, "16")
            f16 = d / b16["answer"]
            good = json.loads(f16.read_text(encoding="utf-8"))
            c0 = good["answers"][0]["candidates"][0]
            bad = copy.deepcopy(good)
            bad["answers"][0]["candidates"] = [dict(c0), dict(c0),  # duplicate
                                               dict(c0, cn=c0["cn"].rsplit("art", 1)[0] + "art96")]  # not in pool
            f16.write_text(json.dumps(bad), encoding="utf-8")
            r = merge()
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("重複しています", r.stderr)
            self.assertIn("候補プールにありません", r.stderr)
            bad["answers"][0]["candidates"] = [dict(c0, confidence="high")]
            f16.write_text(json.dumps(bad), encoding="utf-8")
            self.assertIn("confidence は 0〜1", merge().stderr)
            bad = copy.deepcopy(good)
            bad["bundle"] = "bundle_99"
            f16.write_text(json.dumps(bad), encoding="utf-8")
            self.assertIn("の答えではない", merge().stderr)
            good["answers"][0]["candidates"] = []
            good["answers"][0]["no_counterpart"] = False  # empty candidates count as no counterpart
            f16.write_text(json.dumps(good), encoding="utf-8")
            r = merge("--md", Path(t) / "c.md")
            self.assertEqual(r.returncode, 0, r.stderr)
            c = json.loads((Path(t) / "c.json").read_text(encoding="utf-8"))
            self.assertEqual(c["schema"], "jcl-alignment-candidates/0.1")
            self.assertEqual(c["mode"], "llm")
            self.assertEqual(len(c["jp_to_cn"]), 21)
            row = next(x for x in c["jp_to_cn"] if x["id"] == b16["jp"][0])
            self.assertTrue(row["no_clear_counterpart"])
            self.assertTrue(any(x["no_clear_counterpart"] for x in c["cn_to_jp"]))  # pooled but never chosen
            self.assertIn("選ばれなかった条", (Path(t) / "c.md").read_text(encoding="utf-8"))
            # re-running make removes answers to the old bundles
            self._make(t)
            self.assertFalse(list(d.glob("*.answer.json")))


class Packaging(unittest.TestCase):
    """各エージェント向けのマニフェストとスキルが共通仕様に沿い、互いにずれていないこと。"""

    AGENT_PLUGINS_KEYS = {"$schema", "name", "version", "description", "author", "homepage",
                          "repository", "license", "keywords", "extensions"}

    def test_manifests_agree(self):
        claude = json.loads((REPO / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        portable = json.loads((REPO / "plugin.json").read_text(encoding="utf-8"))
        gemini = json.loads((REPO / "gemini-extension.json").read_text(encoding="utf-8"))
        for m in (portable, gemini):
            for k in ("name", "version", "description"):
                self.assertEqual(m[k], claude[k], k)
        self.assertEqual(portable["$schema"], "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json")
        self.assertLessEqual(set(portable), self.AGENT_PLUGINS_KEYS)  # スキーマは additionalProperties: false
        market = json.loads((REPO / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
        self.assertEqual([p["name"] for p in market["plugins"]], [claude["name"]])
        entry = market["plugins"][0]  # Codex が必須とする項目と、直下のプラグインを指す url
        self.assertEqual(entry["source"], {"source": "url", "url": claude["repository"] + ".git"})
        self.assertTrue(entry["category"] and entry["policy"]["installation"] and entry["policy"]["authentication"])

    def test_skills_follow_agent_skills_spec(self):
        import re
        dirs = sorted(p.parent for p in (REPO / "skills").glob("*/SKILL.md"))
        self.assertEqual([d.name for d in dirs], ["jcl-cn", "jcl-compare", "jcl-jp"])
        for d in dirs:
            fm = (d / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[1]
            name = re.search(r"^name:\s*(\S+)", fm, re.M).group(1)
            desc = re.search(r"^description:\s*(.+)$", fm, re.M).group(1)
            self.assertEqual(name, d.name)
            self.assertRegex(name, r"^[a-z0-9]+(-[a-z0-9]+)*$")
            self.assertLessEqual(len(name), 64)
            self.assertNotIn(desc.strip(), (">", "|", ">-", "|-"))  # 1行で書く(複数行だと長さを測れない)
            self.assertLessEqual(len(desc), 1024)


if __name__ == "__main__":
    unittest.main()
