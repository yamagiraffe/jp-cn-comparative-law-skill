"""Offline parser tests: python3 tests/test_parse.py"""
import os, sys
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

if __name__ == "__main__":
    test()
