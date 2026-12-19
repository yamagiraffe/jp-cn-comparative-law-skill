#!/usr/bin/env python3
"""Help the agent check a law set for omissions (it never adds laws by itself).

The laws to compare are the ones the user names. Before comparing, the agent
looks for laws that may be missing and TELLS the user, who decides. This script
does the offline part: it lists the laws that the laws of the set cite in their
own text, which are not in the set yet.

  lawset.py cited LAW.json ... [--min-count 1] [-o cited.json] [--md cited.md]
  lawset.py hits LAW.json ... --search SIDE:TERM=FILE ... [-o hits.json] [--md hits.md]
  lawset.py hits --search SIDE:TERM=FILE ... --comparison C.json [-o C.json]   (the set = C.json's laws)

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
out_of_scope. Search the official law lists too (jcl-fetch-jp: search-laws.sh /
search-keyword.sh; jcl-fetch-cn: flk.py search) for laws on the same subject that are
not cited; record what you searched in omission_check.method.

"hits" reads saved full-text searches of the official databases (run by the
fetch skills; this script stays offline) and sorts the laws that contain the
term into "in the set" and "outside the set":
  JP: bash ../jcl-fetch-jp/scripts/search-keyword.sh --law-type Act TERM 500 > hits/jp-TERM.txt
  CN: python3 ../jcl-fetch-cn/scripts/flk.py search TERM --scope text --laws-only --limit 100 > hits/cn-TERM.json
It is used twice:
  - "no provision" claims (absences): with --comparison, each absence whose
    search_terms include TERM gets absences[].db_search, and verify.py warns when
    statutes outside the set contain the term (the claim then holds for the set only).
  - the omission check: current statutes outside the set become omission_check
    candidates (decision "pending"; subordinate legislation "out_of_scope").
    Tell the user; never add them yourself.
e-Gov returns the matching sentences, so its hits are real occurrences. The flk
full-text search returns no passage and also matches laws that contain only part
of the term, so its hits are leads to read, not proof.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jcl_common import (STATUTE_TYPES, dump_json, iter_articles, law_entries, law_id, law_title, load_json,  # noqa: E402
                        load_law, load_sides, resolve)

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


STATUS_RANK = {"in_force": 0, "not_yet_in_force": 1, "amended": 2, "unknown": 3, "repealed": 4}
DB_REASON = "公式DBの全文検索でヒット: "
DB_METHOD = re.compile(r"(?:; )?公式DBの全文検索\([^)]*\)で比較対象の外の法令を確かめた")
UNIT_JA = {"sentences": "文", "law versions": "件(版ごと)"}
SOURCES = {"JP": "e-Gov法令API v2 /keyword", "CN": "国家法律法规数据库 全文検索(searchRange=2)"}


def read_search(path: Path) -> dict:
    """A saved search result: e-Gov /keyword JSON (search-keyword.sh also prints 【出典】 lines) or flk.py search JSON."""
    try:
        s = path.read_text(encoding="utf-8")
        d = json.JSONDecoder().raw_decode(s[s.index("{"):])[0]
    except (OSError, ValueError) as e:
        sys.exit(f"{path}: 検索結果の JSON を読めません({e})")
    if not (isinstance(d.get("items"), list) or isinstance(d.get("rows"), list)):
        sys.exit(f"{path}: e-Gov /keyword(items のリスト)でも flk.py search(rows のリスト)でもない形式です")
    return d


def plain(t: str) -> str:
    return re.sub(r"<[^>]*>", "", t or "").strip()


def snippet(t: str, width: int = 70) -> str:
    """The passage around the first highlighted match (e-Gov marks it with <span>)."""
    i = (t or "").find("<span>")
    p = plain(t)
    if i < 0:
        return p[:width]
    i = len(plain(t[:i]))
    a = max(0, i - width // 3)
    return ("…" if a else "") + p[a:a + width] + ("…" if a + width < len(p) else "")


def search_entry(side: str, term: str, path: Path, laws: list[dict]) -> dict:
    d = read_search(path)
    ids = {law_id(x) for x in laws} - {""}
    titles = {re.sub(r"^中华人民共和国", "", law_title(x)) for x in laws}
    rows = []
    mtime = None
    if isinstance(d.get("items"), list):      # e-Gov /keyword: one item per law, with the matching sentences
        for it in d.get("items") or []:
            li, ri = it.get("law_info") or {}, it.get("revision_info") or {}
            sent = it.get("sentences") or []
            rows.append({"title": ri.get("law_title") or "", "law_id": li.get("law_id"), "law_type": li.get("law_type"),
                         "status": "in_force" if ri.get("repeal_status") in (None, "None") else "repealed",
                         "matches": len(sent), "snippet": snippet(sent[0].get("text")) if sent else None})
        total, truncated = d.get("total_count"), d.get("next_offset") is not None
        unit = "sentences"
        retrieved = None  # e-Gov's response has no date; the file's modification time is only a hint
        mtime = dt.datetime.fromtimestamp(path.stat().st_mtime, dt.timezone.utc).isoformat(timespec="seconds")
    else:     # flk.py search: one row per law version, no passage
        best = {}
        for r in d.get("rows") or []:
            t = r.get("title") or ""
            if t not in best or STATUS_RANK.get(r.get("status"), 3) < STATUS_RANK.get(best[t].get("status"), 3):
                best[t] = r
        rows = [{"title": t, "law_id": r.get("law_id"), "law_type": r.get("law_type"), "status": r.get("status"),
                 "matches": None, "snippet": None} for t, r in best.items()]
        total, truncated = d.get("total"), (d.get("total") or 0) > len(d.get("rows") or [])
        unit = "law versions"
        retrieved = d.get("retrieved_at")
    inside, outside, not_current = [], [], 0
    for r in rows:
        if r["law_id"] in ids or re.sub(r"^中华人民共和国", "", r["title"]) in titles:
            inside.append(r["title"])
        elif r["status"] in ("repealed", "amended"):
            not_current += 1   # only a repealed or superseded version contains the term
        else:
            r["kind"] = "statute" if r["law_type"] in STATUTE_TYPES[side] else "subordinate"
            outside.append(r)
    return {"side": side, "query": term, "source": SOURCES[side], "file": path.name, "retrieved_at": retrieved,
            "file_mtime": mtime, "total": total, "total_unit": unit, "truncated": truncated, "exact": side == "JP",
            "in_set": inside, "outside_set": outside, "not_current_skipped": not_current}


def hits(sides: dict, searches: list[str]) -> dict:
    entries = []
    for spec in searches:
        m = re.fullmatch(r"(JP|CN):(.+?)=(.+)", spec)
        if not m:
            sys.exit(f"--search は SIDE:TERM=FILE の形で指定します(例 JP:排出基準=hits/jp.txt): {spec}")
        side, term, f = m.groups()
        entries.append(search_entry(side, term, Path(f), [x for _, x in sides[side]]))
    cands = {}
    for e in entries:
        if e["truncated"]:
            # too many hits to list (typical of flk, which also matches parts of the term): narrow the term first
            print(f"[warn] {e['side']}「{e['query']}」はヒットが多く結果が途中まで(全 {e['total']} {UNIT_JA[e['total_unit']]})。"
                  "漏れ確認の候補にはしない。語を絞って検索し直す", file=sys.stderr)
            continue
        for r in e["outside_set"]:
            c = cands.setdefault((e["side"], r["title"]), {"side": e["side"], "title": r["title"], "terms": [],
                                                           "decision": "pending" if r["kind"] == "statute"
                                                           else "out_of_scope"})
            c["terms"].append(e["query"] + (f"({r['matches']} 文)" if r["matches"] else ""))
    terms = sorted({e["query"] for e in entries})
    return {"schema": "jcl-lawset-hits/0.1", "db_search": entries,
            "omission_check": {
                "method": "公式DBの全文検索(" + "、".join(terms) + ")で比較対象の外の法令を確かめた",
                "candidates": [{"side": c["side"], "title": c["title"],
                                "reason": DB_REASON + "、".join(c["terms"])
                                + ("" if c["side"] == "JP" else "(flk は語の一部でも当たる。読んで確かめる)"),
                                "decision": c["decision"]} for c in cands.values()]}}


def apply_to_comparison(comp: dict, out: dict) -> list[str]:
    """Attach db_search to absences and merge the candidates into omission_check (existing decisions are kept)."""
    notes, used = [], set()
    for ab in comp.get("absences") or []:
        mine = [e for e in out["db_search"] if e["side"] == ab.get("side") and e["query"] in (ab.get("search_terms") or [])]
        if mine:
            keep = [x for x in ab.get("db_search") or [] if x.get("query") not in {e["query"] for e in mine}]
            ab["db_search"] = keep + mine
            used |= {(e["side"], e["query"]) for e in mine}
    for e in out["db_search"]:
        if (e["side"], e["query"]) not in used:
            notes.append(f"{e['side']}:{e['query']} はどの absences の search_terms にもない(漏れの確認の候補だけに使った)")
    oc = comp.setdefault("omission_check", {})
    have = {(c.get("side"), re.sub(r"^中华人民共和国", "", c.get("title") or "")): c for c in oc.get("candidates") or []}
    for c in out["omission_check"]["candidates"]:
        k = (c["side"], re.sub(r"^中华人民共和国", "", c["title"]))
        if k in have:   # keep the decision; replace an earlier hits reason instead of appending to it
            old = re.split(r"(?:; )?" + re.escape(DB_REASON), have[k].get("reason") or "")[0]
            have[k]["reason"] = (old + "; " + c["reason"]).lstrip("; ")
        else:
            oc.setdefault("candidates", []).append(c)
    oc["method"] = (DB_METHOD.sub("", oc.get("method") or "") + "; " + out["omission_check"]["method"]).lstrip("; ")
    return notes


def hits_md(out: dict) -> str:
    L = ["# 公式DBの全文検索: 比較対象の外にある法令", "",
         "「規定なし」は比較対象の法令群に限った主張になる。外の法律を加えるかはユーザーが決める(エージェントの判断だけで加えない)。"
         "下位法令は現時点では法令群に入れない。", ""]
    for e in out["db_search"]:
        L += [f"## {e['side']}「{e['query']}」({e['source']}、全 {e['total']} {UNIT_JA[e['total_unit']]}{'、途中まで' if e['truncated'] else ''})", "",
              "比較対象の中: " + ("、".join(e["in_set"]) or "なし"), ""]
        L += ["| 法令 | 種類 | 状態 | 該当箇所 |", "|---|---|---|---|"]
        L += [f"| {r['title']} | {'法律' if r['kind'] == 'statute' else '下位法令など(対象外)'} | {r['status']} | "
              f"{(str(r['matches']) + ' 文: ' + (r['snippet'] or '')) if r['matches'] else '(flk は該当箇所を返さない)'} |"
              for r in e["outside_set"]] or ["| (なし) | | | |"]
        L.append("")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("cited", help="laws cited by the laws of the set that are not in the set")
    c.add_argument("laws", nargs="+")
    c.add_argument("--min-count", type=int, default=1, help="list only laws cited by at least this many articles")
    c.add_argument("-o", "--output", default="-")
    c.add_argument("--md")
    h = sub.add_parser("hits", help="sort saved official-DB full-text search results into in / outside the set")
    h.add_argument("laws", nargs="*", help="jcl-law files of the set (omit with --comparison: its laws are used)")
    h.add_argument("--search", action="append", required=True, metavar="SIDE:TERM=FILE")
    h.add_argument("--comparison", help="attach db_search to its absences and merge omission_check candidates")
    h.add_argument("-o", "--output", default="-")
    h.add_argument("--md")
    a = ap.parse_args()
    if a.cmd == "hits" and a.comparison:
        if a.laws:
            ap.error("--comparison のときは法令ファイルを指定しない(比較 JSON の laws を使う)")
        comp = load_json(a.comparison)
        base = Path(a.comparison).resolve().parent
        files = {s: [resolve(base, e.get("file")) for e in law_entries(comp, s)] for s in ("JP", "CN")}
        sides = {s: [] for s in ("JP", "CN")}
        for s in ("JP", "CN"):
            for f in files[s]:
                try:
                    sides[s].append((str(f), load_law(f)))
                except (OSError, ValueError) as e:
                    sys.exit(f"比較 JSON の法令ファイルを読めません: {f} ({e})")
    else:
        if not a.laws:
            ap.error("法令ファイルを指定してください")
        sides = load_sides(a.laws)
    if a.cmd == "hits":
        out = hits(sides, a.search)
        if a.md:
            Path(a.md).write_text(hits_md(out), encoding="utf-8")
        if a.comparison:
            if a.output not in (None, "-"):   # keep relative law paths valid next to the output file
                dst = Path(a.output).resolve().parent
                for s in ("JP", "CN"):
                    for e in law_entries(comp, s):
                        if e.get("file") and not Path(e["file"]).is_absolute():
                            e["file"] = os.path.relpath(resolve(base, e["file"]), dst)
            for n in apply_to_comparison(comp, out):
                print("[info] " + n, file=sys.stderr)
            out = comp
        dump_json(out, a.output)
        n = sum(1 for c in (out.get("omission_check") or {}).get("candidates") or [] if c.get("decision") == "pending")
        print(f"[info] 漏れ確認の候補(未決定): {n} 件。ユーザーに知らせて判断してもらう", file=sys.stderr)
        return
    out = cited(sides, a.min_count)
    dump_json(out, a.output)
    if a.md:
        L = ["# 漏れの確認: 比較対象の法令が引用している法令(まだ比較対象に入っていないもの)", "",
             "ユーザーに知らせて、加えるかを決めてもらう。エージェントの判断だけで加えない。"
             "下位法令は現時点では法令群に入れない。", ""]
        for side, name in (("JP", "日本"), ("CN", "中国")):
            rows = [r for r in out["cited"] if r["side"] == side]
            L += [f"## {name}", "", "| 法令 | 法令番号 | 種類 | 引用する条文の数 | 引用の例 |", "|---|---|---|---|---|"]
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
