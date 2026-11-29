#!/usr/bin/env python3
"""Render a verified jcl-comparison file as a Japanese Markdown report.

Refuses to render when verification is missing or has errors, unless --draft is
given (then every page carries a 「検証未了」 banner).

Usage: report.py COMPARISON.verified.json [-o report.md] [--draft]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jcl_common import article_index, load_json, load_law  # noqa: E402

APPROACH_DEF = load_json(Path(__file__).resolve().parent.parent / "references" / "approaches.json")
APPROACHES = {a["id"]: a for a in APPROACH_DEF["approaches"]}
AXES = APPROACH_DEF.get("axes") or {}

REL_JA = {"equivalent": "ほぼ同等", "partial": "一部対応", "broader_jp": "日本の方が広い",
          "broader_cn": "中国の方が広い", "jp_only": "日本のみ", "cn_only": "中国のみ",
          "not_comparable": "比較不能"}
DIR_JA = {"jp_stricter": "日本の方が厳格", "cn_stricter": "中国の方が厳格"}
STATUS_JA = {"in_force": "現行(施行中)", "not_yet_in_force": "未施行", "amended": "改正前の版",
             "repealed": "廃止", "unknown": "不明"}


def esc(s):
    return str(s or "").replace("|", "\\|").replace("\n", " ")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("comparison")
    ap.add_argument("-o", "--output", default="-")
    ap.add_argument("--draft", action="store_true")
    args = ap.parse_args()
    comp = load_json(args.comparison)
    base = Path(args.comparison).resolve().parent
    v = comp.get("verification")
    if not v:
        sys.exit("verify.py を先に実行してください(verification がありません)")
    if v.get("errors") and not args.draft:
        sys.exit(f"検証エラーが {v['errors']} 件あります。修正して verify.py を再実行するか、--draft で下書きとして出力してください")

    laws, idx = {}, {}
    for side in ("JP", "CN"):
        f = comp["laws"][side]["file"]
        p = (base / f) if not Path(f).is_absolute() else Path(f)
        laws[side] = load_law(p)
        idx[side] = article_index(laws[side])

    def label(aid):
        s = aid.split(":", 1)[0]
        a = idx.get(s, {}).get(aid)
        return (a.get("label") or a["num"]) if a else aid

    def labels(ids):
        return "、".join(label(i) for i in ids or []) or "—"

    J, C = comp["laws"]["JP"], comp["laws"]["CN"]
    L = []
    if v.get("errors"):
        L += [f"> ⚠ **検証未了の下書き**: 自動検証でエラーが {v['errors']} 件残っています。結論として使わないでください。", ""]
    L += [f"# {J['title']} と {C['title']} の比較", ""]
    if comp.get("question"):
        L += [f"**問い:** {comp['question']}", ""]
    L += ["## 対象法令と版", "", "| | 法令名 | この版の施行日 | 公布日 | 状態 | 取得日時 | 出典 |", "|---|---|---|---|---|---|---|"]
    for side, m in (("日本", J), ("中国", C)):
        L.append(f"| {side} | {esc(m['title'])} | {m.get('version_effective_date') or '不明'} | {m.get('promulgation_date') or '不明'} "
                 f"| {STATUS_JA.get(m.get('status'), m.get('status'))} | {m.get('retrieved_at') or '不明'} | [{esc(m.get('database'))}]({m.get('url')}) |")
    sc = comp.get("scope") or {}
    if sc:
        L += ["", f"比較範囲: 日本 = {esc((sc.get('JP') or {}).get('label') or '全体')}、中国 = {esc((sc.get('CN') or {}).get('label') or '全体')}"]
    if comp.get("historical"):
        L += ["", "> この比較には現行でない版が含まれます(過去法との比較)。"]
    ap = comp.get("approach") or {}
    if ap:
        A = APPROACHES.get(ap.get("primary"), {})
        who = "ご指定" if ap.get("chosen_by") == "user" else "エージェントが問いから判断"
        L += ["", "## 比較のアプローチ", "",
              f"**{A.get('ja', ap.get('primary'))}**({who})。{A.get('summary', '')}", ""]
        if ap.get("secondary"):
            L.append("補助: " + "、".join(APPROACHES.get(x, {}).get("ja", x) for x in ap["secondary"]) + "  ")
        if ap.get("user_request"):
            L.append(f"ご指定の内容: 「{ap['user_request']}」  ")
        if ap.get("purpose") or ap.get("emphasis"):
            L.append(f"比較の目的: {ap.get('purpose') or '未記入'}。重点: {ap.get('emphasis') or '両方'}  ")
        ax = A.get("axes") or {}
        if ax:
            L.append("位置づけ: " + "、".join((AXES.get(k) or {}).get("values", {}).get(v, v) for k, v in ax.items()) + "  ")
        L.append(f"選んだ理由: {ap.get('reason', '')}  ")
        L.append(f"対応の単位: {A.get('unit', '—')}。このアプローチの限界: {A.get('limits', '—')}")
        if ap.get("chosen_by") == "agent":
            L += ["", "別のアプローチ(機能的比較・文言対照・構造比較・規制強度比較・沿革比較・文脈的比較)で見直したい場合は、指定してください。"]
    if comp.get("structure"):
        st = comp["structure"]
        L += ["", "## 法令の構成", "", f"- 日本: {st.get('JP', '')}", f"- 中国: {st.get('CN', '')}"]
        if st.get("comparison"):
            L.append(f"- 比較: {st['comparison']}")
    L += ["", "## 要旨", ""]
    L += [f"- {c}" for c in comp.get("conclusions") or ["(要旨未記入)"]]

    L += ["", "## 対応表", "", "| # | 観点 | 日本 | 中国 | 関係 | 主な差異 | 確認 |", "|---|---|---|---|---|---|---|"]
    for p in comp.get("pairs") or []:
        diffs = [d for d in p.get("differences") or [] if d.get("type") != "共通"]
        main = diffs[0]["summary_ja"] if diffs else ((p.get("differences") or [{}])[0].get("summary_ja") or p.get("summary_ja", ""))
        rs = "要確認" if p.get("review_status") == "needs_review" else "✓"
        L.append(f"| {p['pair_id']} | {esc(p.get('topic_ja') or p.get('dimension'))} | {labels(p.get('jp_articles'))} | "
                 f"{labels(p.get('cn_articles'))} | {REL_JA.get(p.get('relation'), p.get('relation'))} | {(esc(main)[:80] + '…') if len(esc(main)) > 80 else esc(main)} | {rs} |")

    L += ["", "## 詳細", ""]
    for p in comp.get("pairs") or []:
        L += [f"### {p['pair_id']} {p.get('topic_ja') or p.get('dimension')}", "",
              f"日本: {labels(p.get('jp_articles'))} / 中国: {labels(p.get('cn_articles'))} / "
              f"関係: {REL_JA.get(p.get('relation'), p.get('relation'))} (対応の確信度 {p.get('alignment_confidence', '—')})", ""]
        if p.get("summary_ja"):
            L += [p["summary_ja"], ""]
        if p.get("equivalents_considered"):
            L += [f"代わりの仕組みの探索: {p['equivalents_considered']}", ""]
        for d in p.get("differences") or []:
            head = f"**[{d.get('type')}]** {d.get('summary_ja', '')}"
            if d.get("direction"):
                head += f"(評価: {DIR_JA.get(d['direction'], d['direction'])}。基準: {d.get('baseline')})"
            L += [head, ""]
            for ev in d.get("evidence") or []:
                mark = "✓原文照合済" if ev.get("verified") else "✗未照合"
                L.append(f"> {label(ev['article'])}「{ev.get('quote')}」 〔{mark}〕  ")
                if ev.get("translation_ja"):
                    L.append(f"> 参考訳(非公式): {ev['translation_ja']}  ")
            L.append("")

    if comp.get("absences"):
        L += ["## 一方にしか見当たらない規定", ""]
        for ab in comp["absences"]:
            side = "中国" if ab["side"] == "CN" else "日本"
            ok = "検索で裏付け済" if ab.get("verified") else "⚠検索語がヒットしており未確定"
            L.append(f"- **{side}側に見当たらない:** {ab.get('claim')}(探した語: {'、'.join(ab.get('search_terms') or [])}。{ok})"
                     + (f" 補足: {ab['note']}" if ab.get("note") else "")
                     + (f" 代わりの仕組みの探索: {ab['equivalents_considered']}" if ab.get("equivalents_considered") else ""))
        L.append("")

    if comp.get("context_sources"):
        L += ["## 背景(条文の外の情報)", ""]
        for c in comp["context_sources"]:
            tag = "推測(出典なし)" if c.get("basis") == "speculation" else f"出典: {c.get('source')}"
            L.append(f"- {c.get('claim')}({tag})")
        L.append("")

    L += ["## 検証結果", "",
          f"- 引用の原文照合: {v['quotes_verified']} / {v['quotes_total']} 件一致",
          f"- エラー {v['errors']} 件、警告 {v['warnings']} 件(検証日時 {v['verified_at']})"]
    cov = comp.get("coverage") or {}
    for side, name in (("JP", "日本"), ("CN", "中国")):
        if side in cov:
            c = cov[side]
            L.append(f"- {name}側の対象 {c['in_scope']} 条のうち {c['referenced']} 条を検討"
                     + (f"(未検討: {'、'.join(c['not_referenced'][:20])}{' …' if len(c['not_referenced']) > 20 else ''})" if c["not_referenced"] else ""))
    probs = [r for r in v.get("results") or [] if r["level"] in ("error", "warn")]
    if probs:
        L += ["", "<details><summary>検証の指摘一覧</summary>", ""]
        L += [f"- [{r['level']}] {r['where']}: {r['message']}" for r in probs]
        L += ["", "</details>"]

    L += ["", "## 留意事項", ""]
    L += [f"- {x}" for x in comp.get("limitations") or []]
    L += ["- 中国法の日本語訳はすべて参考訳(非公式)です。解釈は原文によってください。",
          "- 日本の法令データは e-Gov法令検索による参考提供で、法的な正本は官報です。中国の法令データは国家法律法规数据库によります。",
          "- 対応関係は条文の機能に基づく判断で、条番号や訳語の一致だけによるものではありません。下位法令・通達・判例・運用は比較範囲外です(明記した場合を除く)。",
          "- 「片方にしかない」「規定が見当たらない」は、比較した条文の中に見当たらないという意味です。同じ働きをする仕組みが、他の法令、下位法令、判例、契約慣行や運用にある可能性があります。",
          "- 本報告は法令の文言比較であり、法的助言ではありません。"]
    text = "\n".join(L) + "\n"
    if args.output == "-":
        print(text)
    else:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"[info] wrote {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
