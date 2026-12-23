"""Offline parser tests: python3 tests/test_parse.py"""
import os, sys
import tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import flk

PARAS = [
    "中华人民共和国示例法", "（2020年1月1日通过）", "目　　录",
    "第一章　总　　则", "第二章　管理", "　　第一节　一般规定", "第三章　附　　则",
    "第一章　总　　则",
    "第一条　为了示例，制定本法。",
    "第二章　管理", "　　第一节　一般规定",
    "第二条　下列情形：", "（一）甲；", "(二)乙。", "前款规定的除外。",
    "第二条之一　（删除）",
    "第三章　附　　则",
    "第一百零三条　本法自公布之日起施行。",
]

def test():
    p = flk.parse_law_text(PARAS)
    a = p["articles"]
    assert p["notes"] == ["（2020年1月1日通过）"]
    assert [x["num"] for x in a] == ["1", "2", "2-1", "103"]
    assert [s["title"] for s in a[0]["path"]] == ["总则"]
    assert [s["level"] for s in a[1]["path"]] == ["chapter", "section"]
    assert a[3]["path"] == [{"level": "chapter", "num": "3", "label": "第三章", "title": "附则"}]
    pars = a[1]["paragraphs"]
    assert len(pars) == 2 and [i["num"] for i in pars[0]["items"]] == ["1", "2"]
    assert a[2]["deleted"] is True
    assert flk.article_key("第十条之一") == "10-1" and flk.article_key("1242") == "1242"
    assert flk.cn_int("一千二百四十二") == 1242 and flk.cn_int("一百零三") == 103
    sel = flk.select_articles(a, "1,2..2,103")
    assert [x["num"] for x in sel] == ["1", "2", "2-1", "103"]
    print("ok")

def test_probe_retries_only_reset():
    import io, urllib.error
    real_open, real_sleep = flk.urllib.request.urlopen, flk.time.sleep
    flk.time.sleep = lambda s: None
    try:
        for first, expect_calls, ok in [
            (urllib.error.URLError(ConnectionResetError(104, "reset")), 2, True),  # reset -> retried
            (ConnectionResetError(104, "reset"), 2, True),
            (urllib.error.URLError("Tunnel connection failed: 403"), 1, False),    # blocked -> fail fast
        ]:
            calls = []
            def fake(req, timeout=None):
                calls.append(1)
                if len(calls) == 1:
                    raise first
                return io.BytesIO(b"PK")
            flk.urllib.request.urlopen = fake
            try:
                assert flk._probe("https://x", 2) == b"PK" and ok
            except urllib.error.URLError:
                assert not ok
            assert len(calls) == expect_calls, (first, calls)
    finally:
        flk.urllib.request.urlopen, flk.time.sleep = real_open, real_sleep

def test_download_rejects_unsafe_version_id():
    real_cache_dir = flk.cache_dir
    with tempfile.TemporaryDirectory() as cache:
        flk.cache_dir = lambda: cache
        try:
            for bbbs in ("../outside", "/tmp/outside", "a/b", ".."):
                try:
                    flk.download_docx(bbbs)
                except ValueError as exc:
                    assert "invalid FLK version id" in str(exc)
                else:
                    raise AssertionError(f"accepted unsafe version id: {bbbs}")
            assert os.listdir(cache) == []
        finally:
            flk.cache_dir = real_cache_dir

if __name__ == "__main__":
    test()
    test_probe_retries_only_reset()
    test_download_rejects_unsafe_version_id()
