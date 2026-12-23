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
JP_TAIKI = FIX / "jp" / "343AC0000000097.json"
CN_PERMIT = FIX / "cn" / "排污许可管理条例_2021-01-24.json"
CN_LAODONG = LABOR / "cn" / "中华人民共和国劳动合同法_2012-12-28.json"
DBS = REPO / "tests" / "fixtures" / "db-search"
EGOV_HAISHUTSU = DBS / "egov-keyword-排出基準.txt"   # search-keyword.sh --law-type Act 排出基準 500 (e-Gov, 2026-11-30)
FLK_KOUGAI = DBS / "flk-text-所称公害.json"          # flk.py search 所称公害 --scope text --laws-only --limit 50 (2026-11-30)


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

    def test_default_model_and_thresholds(self):
        """The default is a general-purpose multilingual model; the no-counterpart threshold follows the model."""
        import align
        import embed
        self.assertEqual(embed.DEFAULT_MODEL, "intfloat/multilingual-e5-large")
        self.assertEqual(embed.prefix_for(embed.DEFAULT_MODEL), "query: ")
        self.assertEqual(align.sem_threshold(embed.DEFAULT_MODEL), 0.87)
        self.assertEqual(align.sem_threshold(embed.LIGHT_MODEL), 0.62)
        self.assertEqual(align.sem_threshold("test"), align.SEM_THRESHOLD)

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
            self.assertIn(g["schema"], ("jcl-gold/0.1", "jcl-gold/0.2"))
            for k in ("jp", "cn"):
                for f in (g[k] if g["schema"] == "jcl-gold/0.2" else [g[k]]):
                    self.assertTrue((p.parent / f).exists(), p)
            if g["schema"] == "jcl-gold/0.2":  # keys and values are article ids of the listed laws
                self.assertTrue(all(k.startswith("JP:") and all(x.startswith("CN:") for x in v) for k, v in g["gold"].items()))


@unittest.skipUnless(JP_ROKEI.exists() and CN_LAODONG.exists(), "labor fixtures missing")
class Bundles(unittest.TestCase):
    """系統B: 章で絞った束と推定トークン数、モデルの答えの検査と統合。"""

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


@unittest.skipUnless(JP_KIHON.exists() and JP_TAIKI.exists() and CN_CODE.exists(), "fixtures missing")
class LawSets(unittest.TestCase):
    """jcl-comparison/0.2: several laws per side (one-to-many, many-to-many)."""

    TAIKI3 = "JP:343AC0000000097:art3"

    def _base(self):
        comp = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        comp["schema"] = "jcl-comparison/0.2"
        comp["laws"] = {
            "JP": [{"file": str(JP_KIHON), "role": "primary", "selected_by": "user"},
                   {"file": str(JP_TAIKI), "role": "related", "selected_by": "suggested",
                    "reason": "環境基本法の公害防止の規制を具体化する個別法"}],
            "CN": [{"file": str(CN_CODE), "role": "primary", "selected_by": "user"}]}
        comp["omission_check"] = {"method": "lawset.py cited と e-Gov の法令名検索(大気)",
                                  "candidates": [{"side": "JP", "title": "大気汚染防止法", "decision": "added"},
                                                 {"side": "JP", "title": "水質汚濁防止法", "decision": "declined"}]}
        # the example's JP absence claims were checked against 環境基本法 only; 大気汚染防止法 now hits some terms
        comp["absences"] = [a for a in comp["absences"] if a["side"] == "CN"]
        comp["scope"]["JP"] = [{"law": "環境基本法", "chapter": "総則", "label": "環境基本法 第一章"}]
        return comp

    def _verify(self, comp, t):
        src = Path(t) / "c.json"
        src.write_text(json.dumps(comp, ensure_ascii=False), encoding="utf-8")
        r = run(SKILL / "scripts" / "verify.py", src)
        return r, Path(t) / "c.verified.json"

    ABSENCE = {"side": "JP", "claim": "日本には排出基準の規定がない", "search_terms": ["排出基準"],
               "equivalents_considered": "テスト"}

    def test_absence_is_searched_in_every_law_of_the_set(self):
        """The bug a law set fixes: an absence claim passed because only one law was searched."""
        with tempfile.TemporaryDirectory() as t:
            one = json.loads(EXAMPLE.read_text(encoding="utf-8"))
            for s in ("JP", "CN"):
                one["laws"][s]["file"] = str((EXAMPLE.parent / one["laws"][s]["file"]).resolve())
            one["absences"].append(dict(self.ABSENCE))
            r, _ = self._verify(one, t)
            self.assertEqual(r.returncode, 0, r.stderr)  # 環境基本法 alone has no 排出基準
            comp = self._base()
            comp["absences"].append(dict(self.ABSENCE))
            r, out = self._verify(comp, t)
            self.assertEqual(r.returncode, 1)
            self.assertIn("V7", r.stderr)
            ab = json.loads(out.read_text(encoding="utf-8"))["absences"][-1]
            self.assertEqual(ab["searched_laws"], ["環境基本法", "大気汚染防止法"])
            self.assertTrue(any(h["article"] == self.TAIKI3 and h["law"] == "大気汚染防止法" for h in ab["search_hits"]))

    def test_pairs_across_laws_verify_and_report(self):
        comp = self._base()
        comp["pairs"].append({
            "pair_id": "P99", "topic": "排出基準", "jp_articles": [self.TAIKI3],
            "cn_articles": ["CN:96630961659b4d87a65b7b1c595097fa:art4"], "relation": "partial",
            "alignment_confidence": 0.95, "summary": "テスト",
            "differences": [{"diff_id": "P99-D1", "type": "共通", "summary": "テスト", "confidence": 0.95,
                             "evidence": [{"article": self.TAIKI3, "quote": "ばい煙に係る排出基準は"},
                                          {"article": "CN:96630961659b4d87a65b7b1c595097fa:art1",
                                           "quote": "为了保护生态环境", "translation": "生態環境を保護するため"}]}]})
        comp["law_map"] = [{"jp": ["環境基本法"], "cn": ["生态环境法典:总则"]},
                           {"jp": ["343AC0000000097"], "cn": ["生态环境法典:大气污染防治"], "note": "テスト"}]
        with tempfile.TemporaryDirectory() as t:
            r, out = self._verify(comp, t)
            self.assertEqual(r.returncode, 0, r.stderr)
            v = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual([m["title"] for m in v["laws"]["JP"]], ["環境基本法", "大気汚染防止法"])
            self.assertIn("by_law", v["coverage"]["JP"])
            md = Path(t) / "r.md"
            r = run(SKILL / "scripts" / "report.py", out, "-o", md)
            self.assertEqual(r.returncode, 0, r.stderr)
            text = md.read_text(encoding="utf-8")
            self.assertIn("大気汚染防止法 第三条", text)
            self.assertIn("| 日本 | 大気汚染防止法(関連) |", text)
            self.assertIn("比較対象の法令の選び方と漏れの確認", text)
            self.assertIn("水質汚濁防止法: ユーザーの判断で加えない", text)
            self.assertIn("法令・章の対応", text)

    def test_law_set_checks(self):
        with tempfile.TemporaryDirectory() as t:
            comp = self._base()
            comp["laws"]["JP"].append({"file": str(FIX / "jp" / "405AC0000000091_2020-01-01.json"), "selected_by": "user"})
            r, _ = self._verify(comp, t)
            self.assertIn("同じ法令です", r.stderr)  # an older version of a law already in the set
            comp = self._base()
            comp["schema"] = "jcl-comparison/0.1"
            r, _ = self._verify(comp, t)
            self.assertIn("jcl-comparison/0.2 にする", r.stderr)
            comp = self._base()
            comp["laws"]["JP"][1].pop("selected_by")
            comp["omission_check"]["candidates"][1]["decision"] = "pending"
            comp["law_map"] = [{"jp": ["水質汚濁防止法:第二章"], "cn": ["总则"]}]
            comp["pairs"][0]["jp_articles"] = ["JP:345AC0000000138:art1"]
            r, _ = self._verify(comp, t)
            self.assertIn("[warn] V14 laws.JP[1]: selected_by", r.stderr)
            self.assertIn("pending", r.stderr)
            self.assertIn("[error] V14 law_map[0].jp", r.stderr)
            self.assertIn("その法令は laws にありません", r.stderr)
            comp = self._base()
            comp.pop("omission_check")
            if CN_PERMIT.exists():
                comp["laws"]["CN"].append({"file": str(CN_PERMIT), "selected_by": "user"})
            r, _ = self._verify(comp, t)
            self.assertEqual(r.returncode, 0, r.stderr)  # warnings only
            self.assertIn("[warn] V14 omission_check", r.stderr)
            if CN_PERMIT.exists():
                self.assertIn("下位法令", r.stderr)
            self.assertIn("[info] V14 laws.JP: 大気汚染防止法 の条文はどの組", r.stderr)

    def test_selectors(self):
        from jcl_common import law_of_key, load_law, select_articles, unknown_law_keys
        laws = [load_law(JP_KIHON), load_law(JP_TAIKI)]
        self.assertIs(law_of_key("大気汚染防止法:第二章", laws)[0], laws[1])
        self.assertEqual(law_of_key("343AC0000000097", laws)[1], "")
        self.assertIsNone(law_of_key("総則", laws)[0])
        nums = lambda ks: {a["id"] for a in select_articles(laws, ks)}  # noqa: E731
        self.assertEqual(nums(["大気汚染防止法:3"]), {self.TAIKI3})
        self.assertEqual(nums(["3"]), {"JP:405AC0000000091:art3", self.TAIKI3})  # no law: every law of the side
        self.assertEqual(len(nums(["環境基本法"])), sum(1 for a in laws[0]["articles"] if not a.get("deleted")))
        self.assertEqual(unknown_law_keys(["水質汚濁防止法:第二章", "第二章", "30:31"], laws), ["水質汚濁防止法:第二章"])
        # a chapter number names that chapter only (not 第二章の二 … of 大気汚染防止法)
        ch2 = [a for a in select_articles(laws, ["大気汚染防止法:第二章"])]
        self.assertTrue(ch2 and all(a["path"][0]["title"].replace("　", " ").startswith("第二章 ") for a in ch2), ch2[:1])

    MAP = {"groups": [{"jp": ["環境基本法"], "cn": ["生态环境法典:基本规定"]},
                      {"jp": ["大気汚染防止法:1-5"], "cn": ["大气污染防治"]}]}

    def _make(self, t, *extra, mp=MAP):
        f = Path(t) / "map.json"
        f.write_text(json.dumps(mp, ensure_ascii=False), encoding="utf-8")
        return run(SKILL / "scripts" / "bundle.py", "make", JP_KIHON, CN_CODE, JP_TAIKI, "--map", f,
                   "--chapter-jp", "総則", "--out-dir", Path(t) / "b", *extra)

    def test_bundles_for_a_law_set(self):
        with tempfile.TemporaryDirectory() as t:
            r = run(SKILL / "scripts" / "bundle.py", "make", JP_KIHON, JP_TAIKI, CN_CODE, "--out-dir", Path(t) / "b")
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("map が必要", r.stderr)
            r = run(SKILL / "scripts" / "bundle.py", "outline", JP_KIHON, JP_TAIKI, CN_CODE)
            self.assertIn("| 日本 | 大気汚染防止法 | 343AC0000000097 |", r.stdout)
            r = self._make(t, "--warn-tokens", "5000")
            self.assertEqual(r.returncode, 0, r.stderr)
            out = json.loads(r.stdout)
            man = json.loads((Path(t) / "b" / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual([u["id"] for u in out["units"]], ["405AC0000000091", "343AC0000000097"])
            self.assertEqual(man["split"], "law")
            self.assertEqual([e["law_id"] for e in man["jp"]], ["405AC0000000091", "343AC0000000097"])
            for b in man["bundles"]:
                pool = {c.rsplit("art", 1)[1] for c in b["cn_pool"]}
                if b["unit"] == "343AC0000000097":
                    self.assertTrue(all(j.startswith("JP:343AC0000000097:") for j in b["jp"]))
                    # 大气污染防治 (分编) and the 大气污染防治 section of 法律责任, not 总则
                    self.assertTrue(all(186 <= int(n) <= 265 or 1113 <= int(n) <= 1134 for n in pool), pool)
                else:
                    self.assertEqual({int(n) for n in pool}, set(range(1, 16)))
            self.assertTrue(any("さらに章で分ける" in w for w in out["warnings"]))
            self.assertIn("トークンが多すぎます", r.stderr)
            text = (Path(t) / "b" / "bundle_01.md").read_text(encoding="utf-8")
            self.assertIn("### 環境基本法 第一条", text)
            # split runs: merge one unit while the other is still unanswered
            unit = [b for b in man["bundles"] if b["unit"] == "343AC0000000097"]
            for b in unit:
                ans = [{"jp": j, "candidates": [{"cn": b["cn_pool"][0], "confidence": 0.6, "why": "テスト"}]} for j in b["jp"]]
                (Path(t) / "b" / b["answer"]).write_text(json.dumps({"bundle": b["name"], "answers": ans}), encoding="utf-8")
            self.assertNotEqual(run(SKILL / "scripts" / "bundle.py", "merge", Path(t) / "b", "-o", Path(t) / "c.json").returncode, 0)
            r = run(SKILL / "scripts" / "bundle.py", "merge", Path(t) / "b", "--unit", "大気汚染防止法", "-o", Path(t) / "c.json")
            self.assertEqual(r.returncode, 0, r.stderr)
            c = json.loads((Path(t) / "c.json").read_text(encoding="utf-8"))
            self.assertEqual(len(c["jp_to_cn"]), sum(len(b["jp"]) for b in unit))
            self.assertEqual(len(c["jp"]["files"]), 1)  # only the unit's law
            self.assertEqual(c["unit"], "343AC0000000097")
            self.assertTrue(all(r["no_clear_counterpart"] is None for r in c["cn_to_jp"]))  # other units not seen
            self.assertTrue(c["jp_to_cn"][0]["label"].startswith("大気汚染防止法 "))
            bad = {"groups": [{"jp": ["水質汚濁防止法"], "cn": ["总则"]}]}
            r = self._make(t, mp=bad)
            self.assertIn("指定した日本の法令にない法令", r.stderr)

    def test_align_for_a_law_set(self):
        import embed
        from jcl_common import load_law
        with tempfile.TemporaryDirectory() as t:
            special = {"JP:343AC0000000097:art3": 7, "CN:96630961659b4d87a65b7b1c595097fa:art200": 7}
            paths = []
            for k, f in enumerate((JP_KIHON, JP_TAIKI, CN_CODE)):
                law = load_law(f)
                vecs = {}
                for i, a in enumerate(a for a in law["articles"] if a.get("id")):
                    v = [0.0] * 8
                    v[special.get(a["id"], i % 7)] = 1.0
                    vecs[a["id"]] = {"sha": "x", "v": v}
                p = Path(t) / f"e{k}.json"
                p.write_text(json.dumps({"schema": embed.SCHEMA, "model": "test", "law": {
                    "jurisdiction": law["jurisdiction"]}, "vectors": vecs}), encoding="utf-8")
                paths.append(p)
            mp = Path(t) / "map.json"
            mp.write_text(json.dumps({"groups": [{"jp": ["大気汚染防止法"], "cn": ["大气污染防治"]}]}, ensure_ascii=False),
                          encoding="utf-8")
            r = run(SKILL / "scripts" / "align.py", JP_KIHON, JP_TAIKI, CN_CODE, "--map", mp,
                    "--embeddings", *paths, "-o", Path(t) / "out.json")
            self.assertNotEqual(r.returncode, 0)   # flow A never narrows with a map
            self.assertIn("系統B", r.stderr)
            r = run(SKILL / "scripts" / "align.py", JP_KIHON, JP_TAIKI, CN_CODE, "--embeddings", *paths,
                    "-o", Path(t) / "out.json", "--md-dir", Path(t) / "md")
            self.assertEqual(r.returncode, 0, r.stderr)
            out = json.loads((Path(t) / "out.json").read_text(encoding="utf-8"))
            self.assertEqual(out["flow"], "embedding")
            row = next(x for x in out["jp_to_cn"] if x["id"] == "JP:343AC0000000097:art3")
            self.assertEqual(row["candidates"][0]["id"], "CN:96630961659b4d87a65b7b1c595097fa:art200")
            self.assertTrue(row["label"].startswith("大気汚染防止法 "))
            n_cn = sum(1 for a in load_law(CN_CODE)["articles"] if not a.get("deleted"))
            ex_cn = [x for x in out["excluded"] if x["id"].startswith("CN:")]  # fixed rules, recorded
            self.assertEqual(len(out["cn_to_jp"]) + len(ex_cn), n_cn)   # every CN article is compared or listed
            ch = next(x for x in out["chapter_map"] if x["jp"] == "大気汚染防止法:第一章")
            self.assertEqual(ch["jp_display"], "大気汚染防止法 第一章 総則")
            self.assertTrue(all(c["chapter"].startswith("生态环境法典") for c in ch["cn"]))
            self.assertTrue(out["law_map_draft"] and all("下書き" in g["note"] for g in out["law_map_draft"]))
            files = sorted(p.name for p in (Path(t) / "md").iterdir())
            self.assertEqual(files, ["chapter_map.md", "cn_to_jp.md", "jp_343AC0000000097.md", "jp_405AC0000000091.md"])
            self.assertIn("大気汚染防止法 第三条", (Path(t) / "md" / "jp_343AC0000000097.md").read_text(encoding="utf-8"))
            self.assertNotIn("環境基本法 第三条", (Path(t) / "md" / "jp_343AC0000000097.md").read_text(encoding="utf-8"))
            self.assertIn("jp_343AC0000000097.md: 約", r.stderr)

    def test_chapter_units_and_unmapped_chapters(self):
        from jcl_common import chapter_unit, load_law, unmapped_units
        code, taiki = load_law(CN_CODE), load_law(JP_TAIKI)
        a = next(x for x in code["articles"] if x["num"] == "300")
        self.assertEqual(chapter_unit(a, code)[0], "生态环境法典:第二编/第三分编/第八章")   # 节 folded into its chapter
        b = next(x for x in taiki["articles"] if x.get("path") and x["path"][0]["title"].startswith("第二章の二"))
        self.assertEqual(chapter_unit(b, taiki)[0], "大気汚染防止法:第二章の二")
        arts = [x for x in code["articles"] if not x.get("deleted")]
        groups = [{"jp": ["x"], "cn": ["生态环境法典:总则", "大气污染防治"]},
                  {"jp": [], "cn": ["生态环境法典:第三编"], "note": "問いの外"}]
        unmapped, excluded = unmapped_units([code], arts, groups)
        sels = [u["chapter"] for u in unmapped]
        self.assertIn("生态环境法典:第四编", sels)                      # a whole part is shown once
        self.assertIn("生态环境法典:第二编/第三分编", sels)              # a whole subpart is shown once
        self.assertNotIn("生态环境法典:第二编", sels)                    # 第二分编 (大气) is mapped
        self.assertFalse(any(s.startswith("生态环境法典:第三编") for s in sels))
        self.assertTrue(excluded and all(e["note"] == "問いの外" for e in excluded))
        unmapped, _ = unmapped_units([code], arts, groups[:1] + [{"jp": [], "cn": ["生态环境法典:第三编"]}])
        self.assertTrue(any(u["chapter"].startswith("生态环境法典:第三编") for u in unmapped))  # no note: not left out

    def test_bundle_make_warns_about_unmapped_chapters_and_rescue(self):
        with tempfile.TemporaryDirectory() as t:
            mp = {"groups": [{"jp": ["環境基本法"], "cn": ["生态环境法典:基本规定"]},
                             {"jp": ["大気汚染防止法:1-5"], "cn": ["大气污染防治"]},
                             {"jp": [], "cn": ["生态环境法典:第三编"], "note": "生態保護は問いの外"}]}
            r = self._make(t, mp=mp)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("map のどの組にも入っていない中国の編・章", r.stderr)
            self.assertIn("生态环境法典:第四编", r.stderr)
            self.assertIn("拾い直し(bundle.py rescue)の上限", r.stderr)
            man = json.loads((Path(t) / "b" / "manifest.json").read_text(encoding="utf-8"))
            self.assertTrue(man["excluded_cn"] and man["unmapped_cn"])
            self.assertGreater(man["rescue"]["upper_bound"]["tier3_input_tokens"], 0)
            for b in man["bundles"]:   # every JP article weak except the first of each bundle
                ans = [{"jp": j, "candidates": [{"cn": b["cn_pool"][0], "confidence": 0.9 if i == 0 else 0.2, "why": "t"}]}
                       for i, j in enumerate(b["jp"])]
                (Path(t) / "b" / b["answer"]).write_text(json.dumps({"bundle": b["name"], "answers": ans}), encoding="utf-8")
            c = Path(t) / "c.json"
            r = run(SKILL / "scripts" / "bundle.py", "merge", Path(t) / "b", "--reader", "self", "-o", c)
            self.assertEqual(r.returncode, 0, r.stderr)
            cand = json.loads(c.read_text(encoding="utf-8"))
            self.assertEqual((cand["flow"], cand["reader"], cand["rescue"]), ("llm", "self", None))
            r = run(SKILL / "scripts" / "bundle.py", "rescue", Path(t) / "b", "--candidates", c, "--out-dir", Path(t) / "b")
            self.assertIn("別にしてください", r.stderr)
            r = run(SKILL / "scripts" / "bundle.py", "rescue", Path(t) / "b", "--candidates", c, "--out-dir", Path(t) / "r")
            self.assertEqual(r.returncode, 0, r.stderr)
            rm = json.loads((Path(t) / "r" / "manifest.json").read_text(encoding="utf-8"))
            weak = {j for b in man["bundles"] for j in b["jp"][1:]}
            self.assertEqual(set(rm["weak_jp"]), weak)
            pools = {j: set(b["cn_pool"]) for b in man["bundles"] for j in b["jp"]}
            for b in rm["bundles"]:
                for j in b["jp"]:
                    self.assertFalse(set(b["cn_pool"]) & pools[j])   # only CN articles outside the pool
            text = (Path(t) / "r" / rm["bundles"][0]["file"]).read_text(encoding="utf-8")
            self.assertIn("冒頭だけ", text)
            self.assertIn("#### 生态环境法典 第三编", text)   # chapters left out with a note are re-checked too
            b0 = rm["bundles"][0]
            ans = [{"jp": j, "candidates": [{"cn": b0["cn_pool"][0], "confidence": 0.4, "why": "r"}]} for j in b0["jp"]]
            for b in rm["bundles"]:
                a = ans if b is b0 else [{"jp": j, "candidates": []} for j in b["jp"]]
                (Path(t) / "r" / b["answer"]).write_text(json.dumps({"bundle": b["name"], "answers": a}), encoding="utf-8")
            bad = Path(t) / "r" / b0["answer"]
            keep = bad.read_text(encoding="utf-8")
            bad.write_text(json.dumps({"bundle": b0["name"], "answers": [
                {"jp": j, "candidates": [{"cn": next(iter(pools[j])), "confidence": 0.4, "why": "x"}]} for j in b0["jp"]]}),
                encoding="utf-8")
            self.assertNotEqual(run(SKILL / "scripts" / "bundle.py", "merge", Path(t) / "r", "-o", c).returncode, 0)
            bad.write_text(keep, encoding="utf-8")
            r = run(SKILL / "scripts" / "bundle.py", "merge", Path(t) / "r", "--md", Path(t) / "c.md")
            self.assertEqual(r.returncode, 0, r.stderr)   # without -o: written back to the candidates file
            cand = json.loads(c.read_text(encoding="utf-8"))
            self.assertEqual(cand["rescue"]["added_candidates"], len(b0["jp"]))
            self.assertIn("拾い直し", (Path(t) / "c.md").read_text(encoding="utf-8"))
            self.assertEqual(cand["cn"]["articles"], len(cand["cn_to_jp"]))
            hit = next(x for x in cand["cn_to_jp"] if x["id"] == b0["cn_pool"][0])
            self.assertEqual([c_["score"] for c_ in hit["candidates"]],
                             sorted((c_["score"] for c_ in hit["candidates"]), reverse=True))
            other = Path(t) / "other.json"
            other.write_text(c.read_text(encoding="utf-8"), encoding="utf-8")
            r = run(SKILL / "scripts" / "bundle.py", "rescue", Path(t) / "b", "--candidates", other, "--out-dir", Path(t) / "r")
            self.assertIn("別の候補ファイル", r.stderr)   # one rescue folder per candidates file (per unit)
            row = next(x for x in cand["jp_to_cn"] if x["id"] == b0["jp"][0])
            self.assertEqual(row["candidates"][0]["id"], b0["cn_pool"][0])   # 0.4 rescued ranks above 0.2
            self.assertTrue(row["candidates"][0]["rescued"])

    def test_evaluate_measures_the_map_pool_recall(self):
        r = run(SKILL / "scripts" / "evaluate.py", SKILL / "references" / "gold" / "kihon_suidaku_x_code.json")
        self.assertEqual(r.returncode, 0, r.stderr)
        res = json.loads(r.stdout)["results"]["kihon_suidaku_x_code"]
        self.assertGreaterEqual(res["pool_recall"], 0.9)
        self.assertIn("形の近さ、map で絞った場合", res)   # rankings themselves compare every article (flow A)
        self.assertIn("map のプール再現率", r.stderr)

    def test_candidate_search_check_and_report(self):
        with tempfile.TemporaryDirectory() as t:
            comp = self._base()
            comp["scope"].pop("CN", None)   # the whole code is in scope: chapters the law map leaves out matter
            r, _ = self._verify(comp, t)
            self.assertIn("[warn] V15 candidate_search", r.stderr)
            comp["candidate_search"] = {"flow": "llm", "reader": "self", "rescue": False}
            r, _ = self._verify(comp, t)
            self.assertIn("[error] V15 law_map", r.stderr)
            comp["law_map"] = [{"jp": ["環境基本法"], "cn": ["生态环境法典:总则"]},
                               {"jp": ["大気汚染防止法"], "cn": ["生态环境法典:大气污染防治"]}]
            r, out = self._verify(comp, t)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("[warn] V15 law_map", r.stderr)
            self.assertIn("生态环境法典:第四编", r.stderr)
            self.assertIn("[info] V15 candidate_search", r.stderr)
            md = Path(t) / "r.md"
            run(SKILL / "scripts" / "report.py", out, "-o", md)
            self.assertIn("エージェント自身が条文を読んで判定した", md.read_text(encoding="utf-8"))
            self.assertIn("範囲の外は拾い直していない", md.read_text(encoding="utf-8"))
            comp["candidate_search"] = {"flow": "embedding", "model": "intfloat/multilingual-e5-large"}
            r, out = self._verify(comp, t)
            self.assertNotIn("[warn] V15", r.stderr)
            self.assertIn("[info] V15 law_map", r.stderr)
            run(SKILL / "scripts" / "report.py", out, "-o", md)
            self.assertIn("全条文と中国の全条文を多言語埋め込み(intfloat/multilingual-e5-large)", md.read_text(encoding="utf-8"))
            comp["candidate_search"] = {"flow": "dictionary"}
            r, _ = self._verify(comp, t)
            self.assertIn("[error] V15 candidate_search", r.stderr)
            comp["candidate_search"] = {"flow": "llm", "reader": "haiku"}
            r, _ = self._verify(comp, t)
            self.assertIn("[error] V15 candidate_search.reader", r.stderr)
            comp["candidate_search"] = {"flow": "embedding"}
            comp["law_map"][0]["note"] = "align.py の最上位候補から自動で作った下書き(日本 3 条の最上位候補の置き場所)。条文を読んで直すこと"
            r, _ = self._verify(comp, t)
            self.assertIn("下書きのまま", r.stderr)
            # one law per side, flow B without a map: the report does not claim any narrowing
            one = json.loads(EXAMPLE.read_text(encoding="utf-8"))
            for s_ in ("JP", "CN"):
                one["laws"][s_]["file"] = str((EXAMPLE.parent / one["laws"][s_]["file"]).resolve())
            one["candidate_search"] = {"flow": "llm", "reader": "subagent"}
            r, out = self._verify(one, t)
            self.assertEqual(r.returncode, 0, r.stderr)
            run(SKILL / "scripts" / "report.py", out, "-o", md)
            text = md.read_text(encoding="utf-8")
            self.assertIn("軽量モデルのサブエージェントが条文を読んで判定した(中国側は対象範囲の全条", text)
            self.assertNotIn("対応表で絞った", text)

    def test_narrowed_ranking_ignores_answers_outside_the_pool(self):
        import evaluate
        rows = [{"gold": {"c2"}, "cands": [("c1", {"s": 0.9, "in_pool": True}), ("c2", {"s": 0.1, "in_pool": False})]}]
        self.assertEqual(evaluate.ranking_metrics(rows, lambda x: x["s"])["R@3"], 1.0)
        self.assertEqual(evaluate.ranking_metrics(rows, lambda x: x["s"], keep=lambda x: x["in_pool"])["R@3"], 0.0)

    def test_cited_laws_for_the_omission_check(self):
        r = run(SKILL / "scripts" / "lawset.py", "cited", JP_ROKEI, CN_LAODONG)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        row = next(x for x in out["cited"] if x["title"] == "労働基準法")
        self.assertEqual(row["kind"], "statute")
        self.assertEqual(row["law_number"], "昭和二十二年法律第四十九号")
        oc = next(c for c in out["omission_check"]["candidates"] if c["title"] == "労働基準法")
        self.assertEqual(oc["decision"], "pending")
        r = run(SKILL / "scripts" / "lawset.py", "cited", JP_KIHON, JP_TAIKI, CN_CODE)
        titles = {x["title"] for x in json.loads(r.stdout)["cited"]}
        self.assertIn("鉱山保安法", titles)     # "又は鉱山保安法（…）": words before the title are cut
        self.assertIn("中华人民共和国森林法", titles)
        self.assertNotIn("環境基本法", titles)  # in the set


    def test_db_search_hits_sorted_into_the_set_and_outside(self):
        r = run(SKILL / "scripts" / "lawset.py", "hits", JP_KIHON, JP_TAIKI, CN_CODE,
                "--search", f"JP:排出基準={EGOV_HAISHUTSU}", "--search", f"CN:所称公害={FLK_KOUGAI}")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        jp, cn = out["db_search"]
        self.assertEqual(jp["in_set"], ["大気汚染防止法"])
        self.assertIn("ダイオキシン類対策特別措置法", [x["title"] for x in jp["outside_set"]])
        self.assertTrue(all(x["kind"] == "statute" and x["snippet"] for x in jp["outside_set"]))
        self.assertFalse(jp["truncated"])
        self.assertTrue(cn["truncated"])                      # 283 hits: too many to list
        self.assertIn("中华人民共和国生态环境法典", cn["in_set"])
        cands = out["omission_check"]["candidates"]
        self.assertTrue(cands and all(c["side"] == "JP" and c["decision"] == "pending" for c in cands))
        self.assertIn("warn", r.stderr)                       # the truncated CN search is not turned into candidates

    def test_db_search_in_absences_verify_and_report(self):
        with tempfile.TemporaryDirectory() as t:
            one = json.loads(EXAMPLE.read_text(encoding="utf-8"))
            for s in ("JP", "CN"):
                one["laws"][s]["file"] = str((EXAMPLE.parent / one["laws"][s]["file"]).resolve())
            one["absences"].append(dict(self.ABSENCE))
            src, withdb = Path(t) / "c0.json", Path(t) / "c.json"
            src.write_text(json.dumps(one, ensure_ascii=False), encoding="utf-8")
            r = run(SKILL / "scripts" / "lawset.py", "hits",
                    "--search", f"JP:排出基準={EGOV_HAISHUTSU}", "--comparison", src, "-o", withdb)
            self.assertEqual(r.returncode, 0, r.stderr)
            comp = json.loads(withdb.read_text(encoding="utf-8"))
            ab = comp["absences"][-1]
            self.assertEqual(ab["db_search"][0]["query"], "排出基準")
            self.assertIn("大気汚染防止法", [c["title"] for c in comp["omission_check"]["candidates"]])
            r, out = self._verify(comp, t)
            self.assertEqual(r.returncode, 0, r.stderr)   # outside the set is a warning, not an error
            v = json.loads(out.read_text(encoding="utf-8"))
            w = [x for x in v["verification"]["results"] if x["check"] == "V7" and x["level"] == "warn"]
            self.assertTrue(any("大気汚染防止法" in x["message"] for x in w), w)
            md = Path(t) / "r.md"
            run(SKILL / "scripts" / "report.py", out, "-o", md)
            self.assertIn("比較対象の外の法律 4 本", md.read_text(encoding="utf-8"))
            r = run(SKILL / "scripts" / "lawset.py", "hits",      # re-run: reasons are replaced, not appended
                    "--search", f"JP:排出基準={EGOV_HAISHUTSU}", "--comparison", withdb, "-o", withdb)
            again = json.loads(withdb.read_text(encoding="utf-8"))
            self.assertEqual(again["omission_check"], comp["omission_check"])
            for c in comp["omission_check"]["candidates"]:
                c["decision"] = "declined"
            r, out = self._verify(comp, t)
            v = json.loads(out.read_text(encoding="utf-8"))
            self.assertFalse([x for x in v["verification"]["results"]
                              if x["check"] == "V7" and x["level"] == "warn" and "外の法律" in x["message"]])


    def test_db_search_keeps_relative_paths_and_skips_old_versions(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "sub" / "c.json"
            r = run(SKILL / "scripts" / "lawset.py", "hits", "--search", f"CN:所称公害={FLK_KOUGAI}",
                    "--comparison", EXAMPLE, "-o", out)
            self.assertEqual(r.returncode, 0, r.stderr)
            comp = json.loads(out.read_text(encoding="utf-8"))
            self.assertFalse(Path(comp["laws"]["JP"]["file"]).is_absolute())
            r = run(SKILL / "scripts" / "verify.py", out)
            self.assertEqual(r.returncode, 0, r.stderr)      # the law files are still found from the new place
            flk = Path(t) / "flk.json"
            flk.write_text(json.dumps({"total": 2, "rows": [
                {"law_id": "x1", "title": "中华人民共和国水法", "law_type": "法律", "status": "amended"},
                {"law_id": "x2", "title": "中华人民共和国森林法", "law_type": "法律", "status": "in_force"}]},
                ensure_ascii=False), encoding="utf-8")
            r = run(SKILL / "scripts" / "lawset.py", "hits", JP_KIHON, CN_CODE, "--search", f"CN:某语={flk}")
            e = json.loads(r.stdout)["db_search"][0]
            self.assertEqual([x["title"] for x in e["outside_set"]], ["中华人民共和国森林法"])
            self.assertEqual(e["not_current_skipped"], 1)
            bad = Path(t) / "bad.json"
            bad.write_text("{oops", encoding="utf-8")
            r = run(SKILL / "scripts" / "lawset.py", "hits", JP_KIHON, CN_CODE, "--search", f"CN:某语={bad}")
            self.assertNotEqual(r.returncode, 0)
            self.assertNotIn("Traceback", r.stderr)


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
        self.assertEqual([d.name for d in dirs], ["jcl-cite-check", "jcl-cite-list", "jcl-compare", "jcl-fetch-cn", "jcl-fetch-jp"])
        for d in dirs:
            fm = (d / "SKILL.md").read_text(encoding="utf-8").split("---", 2)[1]
            name = re.search(r"^name:\s*(\S+)", fm, re.M).group(1)
            desc = re.search(r"^description:\s*(.+)$", fm, re.M).group(1)
            self.assertEqual(name, d.name)
            self.assertRegex(name, r"^[a-z0-9]+(-[a-z0-9]+)*$")
            self.assertLessEqual(len(name), 64)
            self.assertNotIn(desc.strip(), (">", "|", ">-", "|-"))  # 1行で書く(複数行だと長さを測れない)
            self.assertLessEqual(len(desc), 1024)

    def test_trial_zip(self):
        """試用zip(trial/build_zip.py): jcl-plugin/ 1つに、ローカルの marketplace と導入手順が入る。"""
        import importlib.util, tempfile, zipfile
        spec = importlib.util.spec_from_file_location("build_zip", REPO / "trial" / "build_zip.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        version = json.loads((REPO / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
        with tempfile.TemporaryDirectory() as td:
            dest = mod.build(Path(td))
            self.assertEqual(dest.name, f"jcl-trial-{version}.zip")
            with zipfile.ZipFile(dest) as z:
                names = z.namelist()
                self.assertTrue(all(n.startswith("jcl-plugin/") for n in names))
                for d in ("jcl-fetch-jp", "jcl-fetch-cn", "jcl-compare", "jcl-cite-check", "jcl-cite-list"):
                    self.assertIn(f"jcl-plugin/skills/{d}/SKILL.md", names)
                self.assertFalse([n for n in names if "/tests/" in n or "__pycache__" in n or n.endswith(".emb.json")])
                market = json.loads(z.read("jcl-plugin/.claude-plugin/marketplace.json"))
                self.assertEqual([p["source"] for p in market["plugins"]], ["./"])
                self.assertEqual(market["name"], "jcl")
                install = z.read("jcl-plugin/INSTALL.md").decode("utf-8")
                self.assertIn(version, install)
                self.assertNotIn("{version}", install)
        for h in sorted((REPO / "trial").glob("handout.*.html")):  # 配布用の手順書の版と zip 名
            self.assertIn(f"jcl-trial-{version}.zip", h.read_text(encoding="utf-8"), h.name)


class InstallDocs(unittest.TestCase):
    """利用者向け手順書の導入コマンドが正本 docs/install-commands.json と一致すること(公式との照合は週1の Action)。"""

    @classmethod
    def setUpClass(cls):
        sys.path.insert(0, str(REPO / "docs"))
        import check_install
        cls.ci = check_install
        cls.spec = check_install.load_spec()

    def test_docs_match_spec(self):
        self.assertEqual(self.ci.check_docs(self.spec), [])

    def test_spec_is_consistent(self):
        ids = [c["id"] for c in self.spec["commands"]] + [f["id"] for f in self.spec["facts"]]
        self.assertEqual(len(ids), len(set(ids)))
        for c in self.spec["commands"]:
            self.assertIn(c["official"]["source"], self.spec["sources"], c["id"])
            self.assertTrue(c["docs"], c["id"])
        for f in self.spec["facts"]:
            self.assertIn(f["source"], self.spec["sources"], f["id"])
        for rel in self.spec["docs"]:
            self.assertTrue((REPO / rel).exists(), rel)

    def test_detects_unregistered_command(self):
        spec = copy.deepcopy(self.spec)
        c = next(c for c in spec["commands"] if c["id"] == "claude-marketplace-add")
        c["text"] = c["text"].replace("yamagiraffe/jp-cn-comparative-law-skill", "example/other-repo")
        problems = self.ci.check_docs(spec)
        self.assertTrue(any("がない" in p for p in problems), problems)
        self.assertTrue(any("正本にない" in p for p in problems), problems)

    def test_official_check_with_fake_pages(self):
        pages = {url: "" for url in self.spec["sources"].values()}
        for c in self.spec["commands"]:
            exp = c["official"].get("expect", c["text"])
            pages[self.spec["sources"][c["official"]["source"]]] += "\n" + "\n".join(exp if isinstance(exp, list) else [exp])
        for f in self.spec["facts"]:
            pages[self.spec["sources"][f["source"]]] += "\n" + "\n".join(f["expect"] if isinstance(f["expect"], list) else [f["expect"]])
        drift, unreachable = self.ci.check_official(self.spec, fetcher=lambda u: (200, pages[u]))
        self.assertEqual((drift, unreachable), ([], []))
        plans = self.spec["sources"]["claude-setup"]
        pages[plans] = pages[plans].replace("Pro, Max, Ultra", "Pro, Max")
        drift, _ = self.ci.check_official(self.spec, fetcher=lambda u: (200, pages[u]))
        self.assertTrue(any("claude-plans" in d for d in drift), drift)
        drift, unreachable = self.ci.check_official(self.spec, fetcher=lambda u: (503, ""))
        self.assertEqual(drift, [])
        self.assertEqual(len(unreachable), len(self.spec["sources"]))
        drift, unreachable = self.ci.check_official(self.spec, fetcher=lambda u: (404, ""))
        self.assertEqual(len(drift), len(self.spec["sources"]))  # 出典の移転はずれとして知らせる
        self.assertEqual(unreachable, [])

    def test_extended_command_is_not_covered(self):
        base = "curl -fsSL https://claude.ai/install.sh | bash"
        self.assertEqual(self.ci._occurrences(base + " -s stable", base), [])
        self.assertEqual(self.ci._occurrences(f"`{base}`(Windows", base), [(1, 1 + len(base))])
        self.assertEqual(self.ci._occurrences(base + "   # macOS", base), [(0, len(base))])

    def test_command_outside_its_docs(self):
        spec = copy.deepcopy(self.spec)
        c = next(c for c in spec["commands"] if c["id"] == "gemini-extension-install")
        c["docs"] = ["README.md"]
        problems = self.ci.check_docs(spec)
        self.assertTrue(any("README.ja.md" in p and "docs に" in p for p in problems), problems)

    def test_link_skip(self):
        skip = ["github.com/yamagiraffe/jp-cn-comparative-law-skill", "huggingface.co"]
        self.assertTrue(self.ci._skipped("https://github.com/yamagiraffe/jp-cn-comparative-law-skill/issues", skip))
        self.assertFalse(self.ci._skipped("https://github.com/yamagiraffe/jp-cn-comparative-law-skill-x", skip))
        self.assertTrue(self.ci._skipped("https://cdn-lfs.huggingface.co/x", skip))
        self.assertFalse(self.ci._skipped("https://github.com/openai/codex", skip))



@unittest.skipUnless(JP_TAIKI.exists() and CN_CODE.exists(), "fixtures missing")
class Narrowing(unittest.TestCase):
    """Fixes from the 大気汚染防止法 × 生态环境法典 evaluation (references/evaluation.md)."""

    def test_fixed_exclusion_rules(self):
        with tempfile.TemporaryDirectory() as t:
            r = run(SKILL / "scripts" / "align.py", JP_TAIKI, CN_CODE, "-o", Path(t) / "o.json")
            self.assertEqual(r.returncode, 0, r.stderr)
            out = json.loads((Path(t) / "o.json").read_text(encoding="utf-8"))
            ex = {x["id"].rsplit(":art", 1)[1]: x["rule"] for x in out["excluded"]}
            self.assertEqual(ex.get("1242"), "cn-effective-date")
            self.assertEqual(ex.get("30-2"), "jp-order-transitional")
            self.assertNotIn("1239", ex)  # 附则 as a chapter is not excluded
            self.assertNotIn("1242", {c["id"].rsplit(":art", 1)[1] for x in out["jp_to_cn"] for c in x["candidates"]})
            r = run(SKILL / "scripts" / "align.py", JP_TAIKI, CN_CODE, "--no-exclude", "-o", Path(t) / "o.json")
            self.assertEqual(json.loads((Path(t) / "o.json").read_text(encoding="utf-8"))["excluded"], [])

    def test_rejected_candidates_ids_are_checked(self):
        comp = json.loads(EXAMPLE.read_text(encoding="utf-8"))
        for s in ("JP", "CN"):
            comp["laws"][s]["file"] = str((EXAMPLE.parent / comp["laws"][s]["file"]).resolve())
        jid = comp["pairs"][0]["jp_articles"][0]
        comp["rejected_candidates"] = [{"jp": jid, "cn": "CN:96630961659b4d87a65b7b1c595097fa:art99999", "reason": "x"}]
        with tempfile.TemporaryDirectory() as t:
            src = Path(t) / "c.json"
            src.write_text(json.dumps(comp, ensure_ascii=False), encoding="utf-8")
            r = run(SKILL / "scripts" / "verify.py", src)
            self.assertEqual(r.returncode, 1)
            self.assertIn("rejected_candidates[0]", r.stderr)

    def test_agreement_between_runs(self):
        import evaluate
        with tempfile.TemporaryDirectory() as t:
            a, b = Path(t) / "a.json", Path(t) / "b.json"
            a.write_text(json.dumps({"pairs": [{"jp_articles": ["J1", "J2"], "cn_articles": ["C1", "C2"]}]}))
            b.write_text(json.dumps({"pairs": [{"jp_articles": ["J1"], "cn_articles": ["C1"]}]}))
            m = evaluate.agreement([a, b])
            self.assertEqual(m["per_article"], {"J2": 0.0, "J1": 0.5})
            self.assertEqual((m["paired_in_all"], m["paired_in_any"]), (1, 2))

    def test_chapter_similarity_uses_chapter_means(self):
        import align
        j1, j2, j3 = "JP:A:art1", "JP:A:art2", "JP:B:art1"  # j3: same chapter name in another law
        c1, c2, c3 = "CN:X:art1", "CN:X:art2", "CN:X:art3"
        J = [{"id": j1, "chapter": "罰則"}, {"id": j2, "chapter": "罰則"}, {"id": j3, "chapter": "罰則"}]
        C = [{"id": c1, "chapter": "法律责任"}, {"id": c2, "chapter": "通则"}, {"id": c3, "chapter": ""}]
        cj = align.chapter_vectors(J, {j1: [1.0, 0.0], j2: [0.6, 0.8], j3: [0.0, 1.0]})
        cc = align.chapter_vectors(C, {c1: [0.8, 0.6], c2: [0.0, 1.0]})  # c3 has no embedding
        self.assertAlmostEqual(align.chapter_sim(cj, cc, j1, c1), align.chapter_sim(cj, cc, j2, c1))
        self.assertGreater(align.chapter_sim(cj, cc, j1, c1), align.chapter_sim(cj, cc, j1, c2))
        self.assertAlmostEqual(align.chapter_sim(cj, cc, j3, c2), 1.0)  # not merged with law A's 罰則
        self.assertEqual(align.chapter_sim(cj, cc, j1, c3), 0.0)


if __name__ == "__main__":
    unittest.main()
