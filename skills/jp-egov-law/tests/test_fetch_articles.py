"""fetch_articles.py のオフラインテスト（合成フィクスチャを使う。通信しない）。
実行: python3 -m unittest discover -s tests -p 'test_*.py'"""
import io, json, os, subprocess, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
import fetch_articles as fa  # noqa: E402

FIX = os.path.join(tempfile.mkdtemp(), "fixture.json")
subprocess.run([sys.executable, os.path.join(HERE, "make_fixture.py"), FIX], check=True)


def run(*args):
    buf = io.StringIO()
    old = sys.stdout
    sys.stdout = buf
    try:
        code = fa.main(["--from-file", FIX, *args])
    finally:
        sys.stdout = old
    return code, buf.getvalue()


class NumberParsing(unittest.TestCase):
    def test_tokens(self):
        cases = {"3": "3", "3の2": "3_2", "第十四条の二": "14_2", "第百二十三条": "123",
                 "１６": "16", "14_2": "14_2", "第二十条の三の二": "20_3_2", "千二百": "1200"}
        for k, v in cases.items():
            self.assertEqual(fa.parse_article_token(k), v, k)

    def test_spec(self):
        self.assertEqual(fa.parse_article_spec("1-3,16の2、第十八条"),
                         [("1", "3"), ("16_2", None), ("18", None)])

    def test_bad(self):
        with self.assertRaises(ValueError):
            fa.parse_article_token("第一項")

    def test_label(self):
        self.assertEqual(fa.num_label("16_2"), "第16条の2")


class Extraction(unittest.TestCase):
    def test_article_structure(self):
        code, out = run("--articles", "2,16")
        self.assertEqual(code, 0)
        d = json.loads(out)
        self.assertEqual(d["schema"], "jcl-law/0.1")
        self.assertEqual(d["jurisdiction"], "JP")
        self.assertEqual(d["law"]["status"], "in_force")
        self.assertEqual(d["law"]["version_effective_date"], "2026-11-02")
        self.assertEqual(d["source"]["revision_id"], "405AC0000000091_20261102_508AC0000000062")
        a2, a16 = d["articles"]
        self.assertEqual(a2["caption"], "（定義）")
        self.assertEqual(a2["caption_plain"], "定義")
        self.assertEqual(a2["label"], "第二条")
        self.assertEqual(a2["path"][0]["title"], "第一章　総則")
        self.assertEqual([p["num"] for p in a2["paragraphs"]], ["1", "2", "3"])
        self.assertEqual(a2["paragraphs"][2]["sentences"][1]["function"], "proviso")
        self.assertTrue(a2["text"].startswith("第二条　"))
        self.assertEqual([h["level"] for h in a16["path"]], ["chapter", "section"])
        item2 = a16["paragraphs"][1]["items"][1]
        self.assertEqual(item2["label"], "二")
        self.assertEqual(item2["text"], "地域の類型　環境大臣")  # Column は全角空白で連結
        self.assertEqual([s["label"] for s in item2["subitems"]], ["イ", "ロ"])
        self.assertIn("　イ　細分イのテキスト", a16["text"])

    def test_range_branch_and_order(self):
        d = json.loads(run("--articles", "16-18")[1])
        self.assertEqual([u["num"] for u in d["articles"]], ["16", "16-2", "17", "18"])
        self.assertEqual(d["articles"][1]["label"], "第十六条の二")

    def test_deleted_and_ruby(self):
        d = json.loads(run("--articles", "17,18")[1])
        self.assertTrue(d["articles"][0]["deleted"])
        self.assertEqual(d["articles"][1]["caption"], "（失踪）")  # Rt（読み）は落とす

    def test_suppl(self):
        d = json.loads(run("--all")[1])
        self.assertEqual([u["num"] for u in d["articles"]], ["1", "2", "16", "16-2", "17", "18"])
        self.assertEqual(d["supplementary"], [])
        d = json.loads(run("--articles", "1", "--suppl", "all")[1])
        self.assertEqual(d["supplementary"][0]["label"], "附　則")
        self.assertEqual(d["supplementary"][0]["articles"][0]["unit_id"], "JP:405AC0000000091:suppl1-art1")

    def test_missing(self):
        code, out = run("--articles", "1,99")
        d = json.loads(out)
        self.assertEqual(code, 3)
        self.assertEqual(len(d["articles"]), 1)
        self.assertIn("第99条", d["warnings"][0])

    def test_toc_and_brief(self):
        d = json.loads(run("--toc")[1])
        self.assertNotIn("text", d["articles"][0])
        self.assertNotIn("paragraphs", d["articles"][0])
        d = json.loads(run("--articles", "2", "--brief")[1])
        self.assertNotIn("paragraphs", d["articles"][0])
        self.assertIn("text", d["articles"][0])

    def test_markdown(self):
        code, out = run("--articles", "1", "--format", "md")
        self.assertIn("# 環境基本法", out)
        self.assertIn("## 第一条（目的）", out)

    def test_status_mapping(self):
        self.assertEqual(fa.law_status({"current_revision_status": "UnEnforced", "repeal_status": "None"}), "not_yet_in_force")
        self.assertEqual(fa.law_status({"current_revision_status": "PreviousEnforced", "repeal_status": "None"}), "amended")
        self.assertEqual(fa.law_status({"current_revision_status": "CurrentEnforced", "repeal_status": "Repeal"}), "repealed")


class RealSnapshot(unittest.TestCase):
    """2026-11-28 に取得した環境基本法の実データ（版 405AC0000000091_20261102_508AC0000000062）。"""
    REAL = os.path.join(HERE, "fixtures", "egov_405AC0000000091_full.json")

    def test_real(self):
        buf = io.StringIO(); old = sys.stdout; sys.stdout = buf
        try:
            code = fa.main(["--from-file", self.REAL, "--all"])
        finally:
            sys.stdout = old
        d = json.loads(buf.getvalue())
        self.assertEqual(code, 0)
        self.assertEqual(d["law"]["title"], "環境基本法")
        nums = [a["num"] for a in d["articles"]]
        self.assertEqual(nums[0], "1")
        self.assertEqual(len(nums), len(set(nums)))  # 附則の条が混ざらない
        a16 = next(a for a in d["articles"] if a["num"] == "16")
        self.assertEqual(a16["path"][-1]["title"], "第三節　環境基準")
        self.assertEqual([s["label"] for s in a16["paragraphs"][1]["items"][1]["subitems"]], ["イ", "ロ"])
        a2 = next(a for a in d["articles"] if a["num"] == "2")
        self.assertIn("「公害」とは", a2["paragraphs"][2]["text"])


class Resolve(unittest.TestCase):
    def test_law_id_passthrough(self):
        self.assertEqual(fa.resolve_law("405AC0000000091", None)["law_id"], "405AC0000000091")
        self.assertEqual(fa.resolve_law("321CONSTITUTION", None)["law_id"], "321CONSTITUTION")

    def test_ambiguous_and_exact(self):
        laws = {"laws": [
            {"law_info": {"law_id": "A1", "law_num": "n1"}, "revision_info": {"law_title": "大気汚染防止法", "repeal_status": "None"}},
            {"law_info": {"law_id": "A2", "law_num": "n2"}, "revision_info": {"law_title": "大気汚染防止法施行令", "repeal_status": "None"}},
        ]}
        orig = fa.http_get_json
        fa.http_get_json = lambda *a, **k: ("u", laws)
        try:
            self.assertEqual(fa.resolve_law("大気汚染防止法", None)["law_id"], "A1")
            with self.assertRaises(fa.AmbiguousLaw):
                fa.resolve_law("大気汚染", None)
        finally:
            fa.http_get_json = orig


if __name__ == "__main__":
    unittest.main()
