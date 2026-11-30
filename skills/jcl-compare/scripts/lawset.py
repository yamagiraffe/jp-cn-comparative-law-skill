#!/usr/bin/env python3
"""Help the agent check a law set for omissions (it never adds laws by itself).

The laws to compare are the ones the user names. Before comparing, the agent
looks for laws that may be missing and TELLS the user, who decides. This script
does the offline part: it lists the laws that the laws of the set cite in their
own text, which are not in the set yet.

  lawset.py cited LAW.json ... [--min-count 1] [-o cited.json] [--md cited.md]

  JP: 「道路運送車両法（昭和二十六年法律第百八十五号）」 -> title + law number. The law number is
      exact; the title is cut out heuristically and can keep a few words of the citing sentence.
      The kind comes from the number (法律 = statute; 政令・府令・省令・規則 = subordinate).
  CN: 《中华人民共和国行政处罚法》 -> title. The kind is guessed from the title
      (…法 / …法典 = 法律; 条例・规定・办法・细则 = subordinate or local; "推定").
Repealed laws can be cited too (e.g. old CN laws repealed by a code): check the
status with the fetch skills before suggesting one. Statutes come first, by how many articles cite them. Subordinate legislation is
listed separately: law sets hold statutes only for now.

The output also has an "omission_check" object to start the comparison JSON's
field of that name: candidates with decision "pending". Tell the user the
candidates (with the reason and the citing articles), add only those the user
accepts (selected_by "suggested"), and set each decision to added / declined /
out_of_scope. Search the official law lists too (jcl-jp: search-laws.sh /
search-keyword.sh; jcl-cn: flk.py search) for laws on the same subject that are
not cited; record what you searched in omission_check.method.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jcl_common import dump_json, iter_articles, law_id, law_title, load_sides  # noqa: E402

ERA = "明治|大正|昭和|平成|令和"
JP_CITE = re.compile(r"([^\s、。「」『』（）()〔〕，,]{2,60}?)（((?:" + ERA + r")[^）]{1,20}?号)）")
CN_CITE = re.compile(r"《([^《》]{2,60})》")
JP_STATUTE_NUM = re.compile(r"法律第")
CN_STATUTE = re.compile(r"(法|法典)$|关于.*的决定$")


def jp_title(raw: str) -> str:
    """Trim words before the title: 'によつては環境基本法' -> '環境基本法', '又は鉱山保安法' -> '鉱山保安法'.
    Only markers that do not occur inside law titles are cut at (not の・及び・並びに, which titles use)."""
    m = None
    for m in re.finditer(r"(?:について|に関して|において|によつて|に規定する|には|では|とは|又は|若しくは|は)"
                         r"(?=[一-鿿゠-ヿ])", raw):
        pass
    t = raw[m.end():] if m else raw
    t = re.sub(r"^(?:及び|並びに)", "", t)
    return t if len(t) >= 2 else raw


def kind_jp(number: str) -> str:
    return "statute" if JP_STATUTE_NUM.search(number) else "subordinate"


def kind_cn(title: str) -> str:
    return "statute" if CN_STATUTE.search(title) else "subordinate"


def cited(sides: dict, min_count: int) -> dict:
    found = {}
    for side in ("JP", "CN"):
        in_set = {law_title(x) for _, x in sides[side]}
        in_set |= {re.sub(r"^中华人民共和国", "", t) for t in in_set}
        in_set_numbers = {(x.get("law") or {}).get("law_number") for _, x in sides[side]} - {None, ""}
        for _, law in sides[side]:
            for a in iter_articles(law, include_suppl=False):
                text = a.get("text") or ""
                pairs = ([(jp_title(m.group(1)), m.group(2)) for m in JP_CITE.finditer(text)] if side == "JP"
                         else [(m.group(1), None) for m in CN_CITE.finditer(text)])
                for title, number in pairs:
                    if title in in_set or re.sub(r"^中华人民共和国", "", title) in in_set or number in in_set_numbers:
                        continue
                    key = (side, number or re.sub(r"^中华人民共和国", "", title))
                    r = found.setdefault(key, {"side": side, "titles": {}, "law_number": number,
                                               "kind": kind_jp(number) if side == "JP" else kind_cn(title),
                                               "kind_basis": "law_number" if side == "JP" else "title (推定)",
                                               "cited_in": []})
                    r["titles"][title] = r["titles"].get(title, 0) + 1
                    ref = f"{law_title(law)} {a.get('label') or a.get('num')}"
                    if ref not in r["cited_in"]:
                        r["cited_in"].append(ref)
    rows = []
    for r in found.values():
        # the same law number can be preceded by different words; the shortest title is usually the clean one
        title = min(r["titles"], key=lambda t: (len(t), -r["titles"][t]))
        n = len(r["cited_in"])
        if n < min_count:
            continue
        rows.append({"side": r["side"], "title": title, "law_number": r["law_number"], "kind": r["kind"],
                     "kind_basis": r["kind_basis"], "citing_articles": n, "cited_in": r["cited_in"][:10]})
    rows.sort(key=lambda r: (r["side"], r["kind"] != "statute", -r["citing_articles"], r["title"]))
    return {"schema": "jcl-lawset-cited/0.1",
            "set": {s: [{"title": law_title(x), "law_id": law_id(x)} for _, x in sides[s]] for s in ("JP", "CN")},
            "cited": rows,
            "omission_check": {
                "method": "比較対象の法令が本文で引用している法令を lawset.py cited で洗い出した(法令一覧の検索は未記入)",
                "candidates": [{"side": r["side"], "title": r["title"],
                                "reason": f"{r['citing_articles']} 条が引用(例: {r['cited_in'][0]})",
                                "decision": "pending" if r["kind"] == "statute" else "out_of_scope"} for r in rows]}}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("cited", help="laws cited by the laws of the set that are not in the set")
    c.add_argument("laws", nargs="+")
    c.add_argument("--min-count", type=int, default=1, help="list only laws cited by at least this many articles")
    c.add_argument("-o", "--output", default="-")
    c.add_argument("--md")
    a = ap.parse_args()
    sides = load_sides(a.laws)
    out = cited(sides, a.min_count)
    dump_json(out, a.output)
    if a.md:
        L = ["# 漏れの確認: 比較対象の法令が引用している法令(まだ比較対象に入っていないもの)", "",
             "ユーザーに知らせて、加えるかを決めてもらう。エージェントの判断だけで加えない。"
             "下位法令は現時点では法令群に入れない。", ""]
        for side, name in (("JP", "日本"), ("CN", "中国")):
            rows = [r for r in out["cited"] if r["side"] == side]
            L += [f"## {name}", "", "| 法令 | 法令番号 | 種類 | 引用する条の数 | 引用の例 |", "|---|---|---|---|---|"]
            kinds = {"statute": "法律", "subordinate": "下位法令など(対象外)"}
            L += [f"| {r['title']} | {r['law_number'] or '—'} | {kinds[r['kind']]}"
                  f"{'(推定)' if r['side'] == 'CN' else ''} | {r['citing_articles']} | {'、'.join(r['cited_in'][:3])} |"
                  for r in rows] or ["| (なし) | | | | |"]
            L.append("")
        Path(a.md).write_text("\n".join(L), encoding="utf-8")
    n = sum(1 for r in out["cited"] if r["kind"] == "statute")
    print(f"[info] 引用されているが比較対象にない法令: 法律 {n} 件、下位法令など {len(out['cited']) - n} 件。"
          "ユーザーに知らせて判断してもらう", file=sys.stderr)


if __name__ == "__main__":
    main()
