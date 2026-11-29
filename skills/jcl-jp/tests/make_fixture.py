"""構造テスト用の合成フィクスチャを作る。e-Gov API v2 の JSON 詳細版（tag/attr/children）の
形に合わせているが、本文は正確な条文ではない（パーサの検証専用）。"""
import json, sys
def N(tag, attr=None, *children): return {"tag": tag, "attr": attr or {}, "children": list(children)}
def S(text, fn=None):
    a = {"Num": "1", "WritingMode": "vertical"}
    if fn: a["Function"] = fn
    return N("Sentence", a, text)
def para(num, label, *body):
    return N("Paragraph", {"Num": str(num)}, N("ParagraphNum", {}, *( [label] if label else [])), N("ParagraphSentence", {}, *body))
art1 = N("Article", {"Num": "1"}, N("ArticleCaption", {}, "（目的）"), N("ArticleTitle", {}, "第一条"),
         para(1, "", S("この法律は、テスト用の目的規定である。")))
art2 = N("Article", {"Num": "2"}, N("ArticleCaption", {}, "（定義）"), N("ArticleTitle", {}, "第二条"),
         para(1, "", S("この法律において「環境への負荷」とは、テスト定義をいう。")),
         para(2, "２", S("この法律において「地球環境保全」とは、テスト定義二をいう。")),
         para(3, "３", S("この法律において「公害」とは、次に掲げるものをいう。"), S("ただし、テストの例外を除く。", "proviso")))
it2 = N("Item", {"Num": "2"}, N("ItemTitle", {}, "二"),
        N("ItemSentence", {}, N("Column", {"Num": "1"}, S("地域の類型")), N("Column", {"Num": "2"}, S("環境大臣"))),
        N("Subitem1", {"Num": "1"}, N("Subitem1Title", {}, "イ"), N("Subitem1Sentence", {}, S("細分イのテキスト"))),
        N("Subitem1", {"Num": "2"}, N("Subitem1Title", {}, "ロ"), N("Subitem1Sentence", {}, S("細分ロのテキスト"))))
art16 = N("Article", {"Num": "16"}, N("ArticleCaption", {}, "（環境基準）"), N("ArticleTitle", {}, "第十六条"),
          para(1, "", S("政府は、テスト基準を定めるものとする。")),
          N("Paragraph", {"Num": "2"}, N("ParagraphNum", {}, "２"),
            N("ParagraphSentence", {}, S("前項の基準は、次の各号に定める。")),
            N("Item", {"Num": "1"}, N("ItemTitle", {}, "一"), N("ItemSentence", {}, S("第一号のテキスト"))),
            it2))
art16_2 = N("Article", {"Num": "16_2"}, N("ArticleCaption", {}, "（枝番号の条）"), N("ArticleTitle", {}, "第十六条の二"),
            para(1, "", S("枝番号テスト。"), ))
art17 = N("Article", {"Num": "17"}, N("ArticleTitle", {}, "第十七条"), para(1, "", S("削除")))
ruby = N("Article", {"Num": "18"}, N("ArticleCaption", {}, "（失", N("Ruby", {}, "踪", N("Rt", {}, "そう")), "）"),
         N("ArticleTitle", {}, "第十八条"), para(1, "", S("ルビのテスト。")))
law = N("Law", {"Lang": "ja", "Era": "Heisei", "Year": "5", "Num": "091", "LawType": "Act"},
        N("LawNum", {}, "平成五年法律第九十一号"),
        N("LawBody", {}, N("LawTitle", {"Kana": "かんきょうきほんほう"}, "環境基本法"),
          N("TOC", {}, N("TOCLabel", {}, "目次")),
          N("MainProvision", {},
            N("Chapter", {"Num": "1"}, N("ChapterTitle", {}, "第一章　総則"), art1, art2),
            N("Chapter", {"Num": "2"}, N("ChapterTitle", {}, "第二章　基本的施策"),
              N("Section", {"Num": "1"}, N("SectionTitle", {}, "第一節　テスト節"), art16, art16_2, art17, ruby))),
          N("SupplProvision", {}, N("SupplProvisionLabel", {}, "附　則"),
            N("Article", {"Num": "1"}, N("ArticleTitle", {}, "第一条"), para(1, "", S("附則は本則と混ざらないこと。"))))))
data = {"attached_files_info": None,
        "law_info": {"law_type": "Act", "law_id": "405AC0000000091", "law_num": "平成五年法律第九十一号",
                     "law_num_era": "Heisei", "law_num_year": 5, "law_num_type": "Act", "law_num_num": "091",
                     "promulgation_date": "1993-11-19"},
        "revision_info": {"law_revision_id": "405AC0000000091_20261102_508AC0000000062", "law_type": "Act",
                          "law_title": "環境基本法", "law_title_kana": "かんきょうきほんほう", "abbrev": None,
                          "category": "環境保全", "updated": "2026-11-02T00:44:32+09:00",
                          "amendment_enforcement_date": "2026-11-02",
                          "amendment_law_title": "防災庁設置法の施行に伴う関係法律の整備等に関する法律",
                          "amendment_law_num": "令和八年法律第六十二号", "repeal_status": "None",
                          "current_revision_status": "CurrentEnforced"},
        "law_full_text": law}
json.dump(data, open(sys.argv[1], "w"), ensure_ascii=False, indent=1)
