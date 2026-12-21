"""Tests for cite.py (jcl-cite-check / jcl-cite-list). Offline, uses the repo fixtures.

  python3 -m unittest discover -s skills/jcl-cite-check/tests -p 'test_*.py'
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
REPO = SKILL.parents[1]
CITE = SKILL / "scripts" / "cite.py"
JP = REPO / "tests" / "fixtures" / "env-law" / "jp" / "405AC0000000091.json"          # 環境基本法
CN = REPO / "tests" / "fixtures" / "env-law" / "cn" / "中华人民共和国生态环境法典_2026-03-12.json"
CN_OLD = REPO / "tests" / "fixtures" / "env-law" / "cn" / "中华人民共和国环境保护法_2014-04-24.json"

sys.path.insert(0, str(SKILL / "scripts"))
import cite  # noqa: E402

DOC = """\
# レジュメ

環境基本法（平成五年法律第九十一号。以下「基本法」という。）第3条は「環境の保全は、環境を健全で恵み豊かなものとして維持することが人間の健康で文化的な生活に欠くことのできないもの」と定める。
基本法第14条第1項第2号、第16条第1項及び第2項を参照。また同法第13条は削除されている。第50条も参照。
環境基本法16条の2、第3条から第5条までは基本理念である。
「国は、前三条に定める環境の保全についての基本理念にのっとり」（環境基本法第6条）。
中国では《中华人民共和国生态环境法典》第五条第二款が政策措置を定め、生态环境法典第五条第三款もある。
同法典第1242条は旧法を廃止した。《生态环境法典》第五条规定“节约资源和保护生态环境是国家的基本国策”。
依照中华人民共和国生态环境法典第五条至第七条。
生态环境法典第五条は「資源の節約と生態環境の保護は国の基本国策である」と定める。
環境基本法第3条は「環境の保全は大切である」と定める。この方法3条件と労基法36条1項を見よ。同条第2項も。
《中华人民共和国环境保护法》第六条。
第9条の文言を見よ。
"""


def run(*args):
    return subprocess.run([sys.executable, str(CITE), *map(str, args)], capture_output=True, text=True,
                          encoding="utf-8")


def make_docx(path: Path, paras: list[str], footnotes: list[str]):
    W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    body = "".join(f"<w:p><w:r><w:t>{p}</w:t></w:r></w:p>" for p in paras)
    notes = '<w:footnote w:id="-1"><w:p><w:r><w:t></w:t></w:r></w:p></w:footnote>' + "".join(
        f'<w:footnote w:id="{i}"><w:p><w:r><w:t>{t[:4]}</w:t></w:r><w:r><w:t>{t[4:]}</w:t></w:r></w:p></w:footnote>'
        for i, t in enumerate(footnotes, 1))
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", f"<w:document {W}><w:body>{body}</w:body></w:document>")
        z.writestr("word/footnotes.xml", f"<w:footnotes {W}>{notes}</w:footnotes>")


def make_pptx(path: Path, slides: list[list[str]]):
    A = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
    with zipfile.ZipFile(path, "w") as z:
        for i, ps in enumerate(slides, 1):
            body = "".join(f"<a:p><a:r><a:t>{p}</a:t></a:r></a:p>" for p in ps)
            z.writestr(f"ppt/slides/slide{i}.xml", f"<p:sld {A} xmlns:p=\"x\"><a:txBody>{body}</a:txBody></p:sld>")


class Extract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.tmp.name)
        (cls.dir / "doc.md").write_text(DOC, encoding="utf-8")
        r = run("extract", cls.dir / "doc.md", "-o", cls.dir / "c.json")
        assert r.returncode == 0, r.stderr
        cls.doc = json.loads((cls.dir / "c.json").read_text(encoding="utf-8"))
        cls.by_text = {}
        for c in cls.doc["citations"]:
            cls.by_text.setdefault(c["text"], c)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_schema_and_laws(self):
        self.assertEqual(self.doc["schema"], "jcl-citations/0.1")
        laws = {r["name"]: r for r in self.doc["laws"]}
        self.assertEqual(laws["環境基本法"]["side_guess"], "JP")
        self.assertEqual(laws["中华人民共和国生态环境法典"]["side_guess"], "CN")
        self.assertIn("1242", laws["中华人民共和国生态环境法典"]["articles"])

    def test_alias_defined_in_document(self):
        self.assertEqual(self.doc["aliases"], {"基本法": "環境基本法"})
        c = self.by_text["基本法第14条第1項第2号"]
        self.assertEqual(c["law"], {"name": "環境基本法", "as_written": "基本法", "from": "alias"})
        self.assertEqual(c["article"], {"num": "14", "paragraph": "1", "item": "2"})

    def test_law_number_and_quote(self):
        c = self.doc["citations"][0]
        self.assertEqual(c["law"]["law_number"], "平成五年法律第九十一号")
        self.assertEqual(c["article"], {"num": "3"})
        self.assertTrue(c["quote"].startswith("環境の保全は、環境を健全"))

    def test_context_same_and_more_paragraphs(self):
        self.assertEqual(self.by_text["第16条第1項"]["law"]["from"], "context")
        p2 = self.by_text["第2項"]
        self.assertEqual(p2["article"], {"num": "16", "paragraph": "2"})
        self.assertEqual(self.by_text["同法第13条"]["law"]["name"], "環境基本法")
        self.assertEqual(self.by_text["同法典第1242条"]["law"]["name"], "生态环境法典")
        same = [c for c in self.doc["citations"] if c["text"] == "同条第2項"][0]
        self.assertEqual((same["law"]["name"], same["article"]["num"]), ("労基法", "36"))

    def test_numbers_ranges_and_cn(self):
        self.assertEqual(self.by_text["環境基本法16条の2"]["article"]["num"], "16-2")
        self.assertEqual(self.by_text["第3条から第5条まで"]["article"], {"num": "3", "num_to": "5"})
        c = self.by_text["《中华人民共和国生态环境法典》第五条第二款"]
        self.assertEqual((c["article"], c["punit"]), ({"num": "5", "paragraph": "2"}, "款"))
        self.assertEqual(self.by_text["中华人民共和国生态环境法典第五条至第七条"]["article"],
                         {"num": "5", "num_to": "7"})
        self.assertEqual(self.by_text["《生态环境法典》第五条"]["quote"], "节约资源和保护生态环境是国家的基本国策")

    def test_quote_before_bracketed_citation(self):
        self.assertTrue(self.by_text["環境基本法第6条"]["quote"].startswith("国は、前三条"))

    def test_no_false_positives(self):
        texts = [c["text"] for c in self.doc["citations"]]
        self.assertFalse([t for t in texts if "条件" in t or "方法" in t])
        self.assertIn("労基法36条1項", texts)
        last = self.doc["citations"][-1]
        self.assertEqual((last["text"], last["law"]["from"]), ("第9条", "unknown"))

    def test_default_law(self):
        r = run("extract", self.dir / "doc.md", "--default-law", "環境基本法", "-o", self.dir / "d.json")
        self.assertEqual(r.returncode, 0, r.stderr)
        last = json.loads((self.dir / "d.json").read_text(encoding="utf-8"))["citations"][-1]
        self.assertEqual(last["law"], {"name": "環境基本法", "from": "default"})

    def test_text_starts_at_bracketed_name(self):
        # review #1: the text was cut by the length of (2020年修正) / 附则
        for t, want in [("《民法典》(2020年修正)第五条规定。", "《民法典》(2020年修正)第五条"),
                        ("《环境保护法》附则第2条", "《环境保护法》附则第2条")]:
            cs = cite.extract_blocks([{"loc": {"part": "text", "line": 1}, "text": t}], None, {})
            self.assertEqual(cs[0]["text"], want)

    def test_no_branch_from_ichibu(self):
        # review #2: 第14条の一部 / の二分の一 are not 14の1 / 14の2
        for t in ("環境基本法第14条の一部を改正する。", "環境基本法第14条の二分の一"):
            cs = cite.extract_blocks([{"loc": {"part": "text", "line": 1}, "text": t}], None, {})
            self.assertEqual(cs[0]["article"], {"num": "14"})

    def test_long_paragraph_range_keeps_earlier_text(self):
        # review #3: a range over 50 paragraphs overwrote the previous citation
        cs = cite.extract_blocks([{"loc": {"part": "text", "line": 1},
                                   "text": "民法第2条。環境基本法第1条第1項から第60項まで"}], None, {})
        self.assertEqual(cs[0]["text"], "民法第2条")

    def test_no_branch_from_kanji_words(self):
        for t, num in [("環境基本法第14条の一定の要件", "14"), ("第5条の一般原則", "5"), ("第3条の一方", "3"),
                       ("環境基本法第十四条の二第一項", "14-2"), ("環境基本法第十四条の二中", "14-2"), ("環境基本法第十四条の二違反", "14-2"),
                       ("環境基本法第三条の二以下", "3-2"), ("環境基本法第三条の二の三違反", "3-2-3"),
                       ("第3条の十分な", "3"), ("第3条の二分の一", "3"),
                       ("《民法典》第十六条之一规定", "16-1"), ("環境基本法第3条の2の3", "3-2-3")]:
            cs = cite.extract_blocks([{"loc": {"part": "text", "line": 1}, "text": "環境基本法第1条。" + t}], None, {})
            self.assertEqual(cs[-1]["article"]["num"], num, t)

    def test_same_law_with_law_number(self):
        cs = cite.extract_blocks([{"loc": {"part": "text", "line": 1},
                                   "text": "環境基本法第1条。同令（平成5年政令第1号）第3条"}], None, {})
        self.assertEqual((cs[1]["text"], cs[1]["law"]["kind"]), ("同令（平成5年政令第1号）第3条", "令"))

    def test_default_law_with_same_law_derivative(self):
        cs = cite.extract_blocks([{"loc": {"part": "text", "line": 1}, "text": "同法施行令第3条"}], "環境基本法", {})
        self.assertEqual(cs[0]["law"], {"name": "環境基本法施行令", "from": "default", "kind": "施行令"})

    def test_same_derivative_law(self):
        # 同施行令 / 同施行規則: the 施行令 of the previous law, unless the previous law already is that 施行令
        for prev, t, want in [("環境基本法", "同施行令", "環境基本法施行令"),
                              ("環境基本法施行令", "同施行令", "環境基本法施行令"),
                              ("環境基本法", "同施行規則", "環境基本法施行規則"),
                              ("環境基本法施行令", "同施行規則", "環境基本法施行規則")]:
            cs = cite.extract_blocks([{"loc": {"part": "text", "line": 1}, "text": f"{prev}第1条。{t}第3条"}], None, {})
            self.assertEqual((cs[1]["law"]["name"], cs[1]["law"]["from"]), (want, "same"), t)

    def test_skips_citations_inside_quotes(self):
        blocks = [{"loc": {"part": "text", "line": 1},
                   "text": "環境基本法第16条は「第一項の基準については、常に適切な科学的判断が加えられ」と定める。"}]
        cs = cite.extract_blocks(blocks, None, {})
        self.assertEqual([c["text"] for c in cs], ["環境基本法第16条"])

    def test_realistic_names_and_lists(self):
        cases = {
            "個人情報保護法第27条": [("個人情報保護法", {"num": "27"})],
            "某某管理办法第十条": [("某某管理办法", {"num": "10"})],
            "行政機関の保有する情報の公開に関する法律第5条第1号":
                [("行政機関の保有する情報の公開に関する法律", {"num": "5", "item": "1"})],
            "民法及び刑法第3条": [("刑法", {"num": "3"})],
            "たとえば民法第709条": [("民法", {"num": "709"})],
            "建築基準法第2条と同法施行令第3条": [("建築基準法", {"num": "2"}), ("建築基準法施行令", {"num": "3"})],
            "关于民法典第1165条的理解": [("民法典", {"num": "1165"})],
            "对外贸易法第3条": [("对外贸易法", {"num": "3"})],
            "《劳动合同法》第三十九条第（一）项、第（二）项":
                [("劳动合同法", {"num": "39", "item": "1"}), ("劳动合同法", {"num": "39", "item": "2"})],
            "民法第3条第1項から第3項まで": [("民法", {"num": "3", "paragraph": p}) for p in ("1", "2", "3")],
            "労基法32条〜35条": [("労基法", {"num": "32", "num_to": "35"})],
            "「民法第709条は「故意又は過失」と定める」と述べた。": [],
            "刑事訴訟法第197条第1項但書": [("刑事訴訟法", {"num": "197", "paragraph": "1", "part": "但書"})],
        }
        for text, want in cases.items():
            cs = cite.extract_blocks([{"loc": {"part": "text", "line": 1}, "text": text}], None, {})
            self.assertEqual([(c["law"].get("name"), c["article"]) for c in cs], want, text)
        self.assertEqual(cite.law_key("環境保護法"), cite.law_key("中华人民共和国环境保护法"))
        self.assertEqual(cite.guess_side("中華人民共和国民法典", []), "CN")

    def test_supplementary_provisions(self):
        blocks = [{"loc": {"part": "text", "line": 1}, "text": "環境基本法附則第2条と環境基本法第2条。"}]
        cs = cite.extract_blocks(blocks, None, {})
        self.assertEqual([c["article"] for c in cs], [{"num": "2", "supplementary": True}, {"num": "2"}])
        laws = cite.Laws([JP], {})
        self.assertEqual([i["code"] for i in cite.check_one(dict(cs[0], id="C1"), laws)["issues"]],
                         ["suppl_not_checked"])
        self.assertEqual(cite.cite_label(cs[0]["article"], "JP", "arabic", "ja"), "附則第2条")

    def test_docx_and_pptx(self):
        d = self.dir / "paper.docx"
        make_docx(d, ["本稿は環境基本法第3条を検討する。"], ["生态环境法典第五条第二款参照。"])
        r = run("extract", d, "-o", self.dir / "x.json")
        self.assertEqual(r.returncode, 0, r.stderr)
        cs = json.loads((self.dir / "x.json").read_text(encoding="utf-8"))["citations"]
        self.assertEqual([(c["loc"]["part"], c["text"]) for c in cs],
                         [("body", "環境基本法第3条"), ("footnote", "生态环境法典第五条第二款")])
        self.assertEqual(cs[1]["loc"]["note"], 1)
        p = self.dir / "slides.pptx"
        make_pptx(p, [["表紙"], ["環境基本法第16条第1項"]])
        r = run("extract", p, "-o", self.dir / "y.json")
        cs = json.loads((self.dir / "y.json").read_text(encoding="utf-8"))["citations"]
        self.assertEqual((cs[0]["loc"]["slide"], cs[0]["article"]), (2, {"num": "16", "paragraph": "1"}))

    def test_pdf_refused(self):
        p = self.dir / "a.pdf"
        p.write_bytes(b"%PDF-1.4")
        r = run("extract", p)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("convert", r.stderr)


class Check(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        (d / "doc.md").write_text(DOC, encoding="utf-8")
        assert run("extract", d / "doc.md", "-o", d / "c.json").returncode == 0
        r = run("check", d / "c.json", JP, CN, CN_OLD, "-o", d / "k.json", "--md", d / "k.md")
        assert r.returncode == 0, r.stderr
        cls.out = json.loads((d / "k.json").read_text(encoding="utf-8"))
        cls.md = (d / "k.md").read_text(encoding="utf-8")
        cls.res = {}
        for x in cls.out["results"]:
            cls.res.setdefault(x["text"], x)
        cls.d = d

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def codes(self, text):
        return [i["code"] for i in self.res[text]["issues"]]

    def test_ok_and_quote_exact(self):
        r = self.out["results"][0]
        self.assertEqual(r["status"], "ok")
        self.assertEqual(r["quote"]["result"], "exact")
        self.assertEqual(self.res["基本法第14条第1項第2号"]["status"], "ok")
        self.assertEqual(self.res["《生态环境法典》第五条"]["quote"]["result"], "exact")

    def test_errors(self):
        self.assertIn("article_deleted", self.codes("同法第13条"))
        self.assertIn("article_missing", self.codes("第50条"))
        self.assertIn("article_missing", self.codes("環境基本法16条の2"))
        self.assertIn("paragraph_missing", self.codes("生态环境法典第五条第三款"))
        self.assertIn("quote_mismatch", self.codes("環境基本法第3条"))
        self.assertIn("quote_mismatch", self.codes("環境基本法第6条"))  # abridged without …
        self.assertIn("law_not_loaded", self.codes("労基法36条1項"))
        self.assertIn("law_unknown", self.codes("第9条"))

    def test_translation_and_not_current(self):
        self.assertEqual(self.res["生态环境法典第五条"]["quote"]["result"], "translation")
        self.assertEqual(self.res["生态环境法典第五条"]["status"], "ok")
        r = self.res["《中华人民共和国环境保护法》第六条"]
        self.assertEqual(r["status"], "warning")
        self.assertIn("law_not_current", self.codes("《中华人民共和国环境保护法》第六条"))

    def test_quote_status_rules(self):
        src = "国は、前三条に定める環境の保全についての基本理念（以下「基本理念」という。）にのっとり、施策を策定する。"
        self.assertEqual(cite.quote_status("国は、前三条に定める…基本理念…にのっとり", src, "JP"), "exact")
        self.assertEqual(cite.quote_status("节约资源和保护生态环境", "節約資源和保護生態環境", "JP"), "variant")
        self.assertEqual(cite.quote_status("国は施策を廃止する", src, "JP"), "mismatch")

    def test_law_number_era_and_untitled_law(self):
        # review #5: 昭和五年 vs 平成五年 matched on digits only; #7: --md crashed on a law without a title
        (self.d / "n.md").write_text("環境基本法（昭和五年法律第九十一号）第3条。環境基本法（平成5年法律第91号）第4条。",
                                     encoding="utf-8")
        self.assertEqual(run("extract", self.d / "n.md", "-o", self.d / "n.json").returncode, 0)
        law = json.loads(JP.read_text(encoding="utf-8"))
        (self.d / "law.json").write_text(json.dumps(law, ensure_ascii=False), encoding="utf-8")
        r = run("check", self.d / "n.json", self.d / "law.json", "-o", self.d / "nk.json")
        self.assertEqual(r.returncode, 0, r.stderr)
        res = json.loads((self.d / "nk.json").read_text(encoding="utf-8"))["results"]
        self.assertEqual([[i["code"] for i in x["issues"] if i["code"] == "law_number_mismatch"] for x in res],
                         [["law_number_mismatch"], []])
        law["law"]["title"] = None
        (self.d / "law.json").write_text(json.dumps(law, ensure_ascii=False), encoding="utf-8")
        r = run("check", self.d / "n.json", self.d / "law.json", "-o", self.d / "nk.json", "--md", self.d / "nk.md")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_written_types_no_false_positives(self):
        wt = cite.written_types
        self.assertIn("Rule", wt("個人情報の保護に関する法律施行規則", "JP"))       # 委員会規則
        self.assertIn("Constitution", wt("日本国宪法", "JP"))
        self.assertEqual(wt("中華人民共和国憲法", "CN"), {"宪法"})
        for w in ("外商投資安全審査弁法", "外商投资安全审查办法", "某某辦法", "学位条例"):
            self.assertIsNone(wt(w, "CN"), w)

    def test_law_type_mismatch(self):
        # 同令 resolves to the previous law (an Act): the written kind 令 does not fit, so warn
        self.assertFalse([x for x in self.out["results"] for i in x["issues"] if i["code"] == "law_type_mismatch"])
        (self.d / "t.md").write_text("環境基本法第1条。同令第3条。", encoding="utf-8")
        self.assertEqual(run("extract", self.d / "t.md", "-o", self.d / "t.json").returncode, 0)
        r = run("check", self.d / "t.json", JP, "-o", self.d / "tk.json")
        self.assertEqual(r.returncode, 0, r.stderr)
        res = json.loads((self.d / "tk.json").read_text(encoding="utf-8"))["results"]
        self.assertEqual([[i["code"] for i in x["issues"] if i["code"] == "law_type_mismatch"] for x in res],
                         [[], ["law_type_mismatch"]])
        self.assertEqual(res[1]["status"], "warning")

    def test_law_type_title_and_number_variants(self):
        # a Potsdam CabinetOrder titled …法 is not a mix-up; 第 left out of a law number is the same number
        law = json.loads(JP.read_text(encoding="utf-8"))
        law["law"].update(title="出入国管理及び難民認定法", law_type="CabinetOrder", law_number="昭和二十六年政令第三百十九号")
        (self.d / "nyukan.json").write_text(json.dumps(law, ensure_ascii=False), encoding="utf-8")
        (self.d / "v.md").write_text("出入国管理及び難民認定法第1条。同法第2条。環境基本法（平成5年法律91号）第3条。",
                                     encoding="utf-8")
        self.assertEqual(run("extract", self.d / "v.md", "-o", self.d / "v.json").returncode, 0)
        r = run("check", self.d / "v.json", self.d / "nyukan.json", JP, "-o", self.d / "vk.json")
        self.assertEqual(r.returncode, 0, r.stderr)
        res = json.loads((self.d / "vk.json").read_text(encoding="utf-8"))["results"]
        codes = [i["code"] for x in res for i in x["issues"]]
        self.assertEqual(len(res), 3)
        self.assertNotIn("law_type_mismatch", codes)
        self.assertNotIn("law_number_mismatch", codes)

    def test_markdown_report(self):
        self.assertIn("# 条文引用のチェック結果", self.md)
        self.assertIn("第50条は存在しない(最後の条文は第46条)", self.md)
        self.assertIn("第5条に第3款はない(全2款)", self.md)
        self.assertIn("https://laws.e-gov.go.jp/law/405AC0000000091", self.md)
        r = run("check", self.d / "c.json", JP, CN, "--lang", "en", "--md", self.d / "e.md", "-o", self.d / "e.json")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("Art. 50 does not exist", (self.d / "e.md").read_text(encoding="utf-8"))

    def test_cli_alias_resolves_abbreviation(self):
        r = run("check", self.d / "c.json", JP, "--alias", "労基法=環境基本法", "-o", self.d / "a.json")
        self.assertEqual(r.returncode, 0, r.stderr)
        res = json.loads((self.d / "a.json").read_text(encoding="utf-8"))["results"]
        r = [x for x in res if x["text"] == "労基法36条1項"][0]
        self.assertEqual((r["status"], r["resolved"]["title"]), ("ok", "環境基本法"))


class ListCmd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        (d / "doc.md").write_text(DOC, encoding="utf-8")
        assert run("extract", d / "doc.md", "-o", d / "c.json").returncode == 0
        cls.d = d

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def listing(self, *args):
        r = run("list", self.d / "c.json", JP, CN, *args)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def test_list_groups_sorts_and_dedups(self):
        out = self.listing()
        self.assertIn("## 日本法", out)
        self.assertIn("## 中国法", out)
        self.assertLess(out.index("## 日本法"), out.index("## 中国法"))
        line = [l for l in out.splitlines() if l.startswith("- 環境基本法（平成五年法律第九十一号）")][0]
        self.assertIn("第3条、第3条〜第5条、第6条、第13条、第14条第1項第2号、第16条第1項、第16条第2項、第16条の2", line)
        self.assertEqual(line.count("第3条、"), 1)
        self.assertIn("《中华人民共和国生态环境法典》 第5条、第5条至第7条、第1242条", out)
        self.assertIn("法令名を特定できなかった引用", out)

    def test_kanji_numerals_and_table(self):
        out = self.listing("--style", "table", "--numerals", "kanji")
        self.assertIn("| 《中华人民共和国生态环境法典》 | 第一千二百四十二条 | 8行目 |", out)
        self.assertIn("第十四条第一項第二号", out)
        self.assertEqual(cite.int_to_kanji(105, cn=True), "一百零五")
        self.assertEqual(cite.int_to_kanji(105), "百五")
        self.assertEqual(cite.int_to_kanji(1242, cn=True), "一千二百四十二")

    def test_appendix_prints_verbatim_text_and_version(self):
        out = self.listing("--style", "appendix")
        self.assertIn("# 参照条文", out)
        self.assertIn("（国の責務）", out)
        self.assertIn("**第六条**　国は、前三条に定める", out)
        self.assertIn("**第十三条**　削除", out)
        self.assertIn("２　前項の基準が", out)
        self.assertIn("この版の施行日 2026-11-02", out)
        self.assertIn("**第七条**　任何单位和个人都有保护生态环境的义务。", out)
        self.assertIn("(この版に見つかりません)", out)

    def test_whole_article_absorbs_its_paragraphs(self):
        doc = {"citations": [{"id": "C001", "loc": {"part": "text", "line": 1}, "text": "", "law": {"name": "環境基本法"},
                              "article": {"num": "16", "paragraph": "1"}},
                             {"id": "C002", "loc": {"part": "text", "line": 2}, "text": "", "law": {"name": "環境基本法"},
                              "article": {"num": "16"}}], "laws": []}
        (self.d / "w.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        r = run("list", self.d / "w.json", JP)
        self.assertIn("- 環境基本法（平成五年法律第九十一号） 第16条\n", r.stdout)

    def test_english_and_text_format(self):
        out = self.listing("--lang", "en", "--format", "text")
        self.assertIn("【Japanese law】", out)
        self.assertIn("Art. 14(1)(2)", out)
        self.assertNotIn("#", out)


if __name__ == "__main__":
    unittest.main()
