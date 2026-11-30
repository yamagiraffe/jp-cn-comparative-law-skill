#!/usr/bin/env python3
"""Mechanically verify a jcl-comparison/0.1 file against the normalized laws.

Checks (each result is ok / warn / error):
  V1 law files exist, are jcl-law, and content_sha256 still matches (data not changed)
  V2 laws are current: status in_force, retrieved within --max-age days
  V3 every cited article id exists in the right law
  V4 every evidence quote appears verbatim in the cited article (after
     whitespace / width / punctuation normalization; "…" splits a quote into
     ordered fragments). Near-misses report the closest passage.
  V5 every difference has evidence from both sides, except type 片方のみ
  V6 strength comparisons (規律の強度) state direction AND baseline
  V7 absence claims: the search terms are searched in the WHOLE law; any hit
     contradicts "no such provision" and is an error
  V8 confidence < 0.9 -> review_status forced to needs_review
  V9 coverage: articles in scope that no pair / absence mentions (info)
  V10 approach: comparison approach recorded (who chose it and why) and the
     approach-specific conditions in references/approaches.json are met;
     purpose / emphasis recorded (warn if missing)
  V11 "absence is not difference": one-side-only pairs and absence claims say
     where functionally equivalent mechanisms were looked for
     (equivalents_considered). Error under the functional approach, warn otherwise
  V12 false friends: an "equivalent" pair whose two sides use a term pair listed
     in references/false_friends.json gets a warning with the note
  V13 report language: report_language is recorded (warn if missing; treated
     as "ja"). V4 also warns when a quote whose source language differs from
     the report language has no reference translation (translation)

Usage: verify.py COMPARISON.json [-o verified.json] [--max-age 30]
Writes a copy of the comparison with a "verification" block added
(default output: COMPARISON.verified.json; the input file is not modified).
Exit 0 = no errors, 1 = errors found.
"""
from __future__ import annotations

import argparse
import datetime as dt
import difflib
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jcl_common import (COMPARISON_SCHEMA, article_index, dump_json, field, iter_articles,  # noqa: E402
                        load_json, load_law, needs_translation, norm_text, report_lang, sha256)
from kanji_map import to_common  # noqa: E402

RELATIONS = {"equivalent", "partial", "broader_jp", "broader_cn", "jp_only", "cn_only", "not_comparable"}
DIFF_TYPES = {"共通", "理念", "主体", "適用範囲", "規律の強度", "手続", "法的効果", "救済", "定義", "片方のみ", "比較不能", "要確認"}
ELLIPSIS = re.compile(r"…+|\.\.\.+|⋯+")
REF = Path(__file__).resolve().parent.parent / "references"
APPROACH_DEF = load_json(REF / "approaches.json")
APPROACHES = {a["id"]: a for a in APPROACH_DEF["approaches"]}
PURPOSES = set(APPROACH_DEF.get("purposes") or {})
EMPHASES = set(APPROACH_DEF.get("emphasis") or {})
FALSE_FRIENDS = load_json(REF / "false_friends.json").get("false_friends") or []


class Results:
    def __init__(self):
        self.items = []

    def add(self, level, code, where, msg, **extra):
        self.items.append({"level": level, "check": code, "where": where, "message": msg, **extra})

    def count(self, level):
        return sum(1 for i in self.items if i["level"] == level)


def closest(quote_n: str, text_n: str) -> tuple[float, str]:
    if not quote_n or not text_n:
        return 0.0, ""
    L = len(quote_n)
    best, best_s = 0.0, ""
    step = max(1, L // 4)
    for i in range(0, max(1, len(text_n) - L + 1), step):
        w = text_n[i:i + L]
        r = difflib.SequenceMatcher(None, quote_n, w).ratio()
        if r > best:
            best, best_s = r, w
    return best, best_s


def quote_found(quote: str, text: str) -> tuple[bool, float, str]:
    tn = norm_text(text)
    pos = 0
    frags = [norm_text(f) for f in ELLIPSIS.split(quote) if norm_text(f)]
    if not frags:
        return False, 0.0, ""
    for f in frags:
        k = tn.find(f, pos)
        if k < 0:
            r, s = closest(f, tn)
            return False, r, s
        pos = k + len(f)
    return True, 1.0, ""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("comparison")
    ap.add_argument("-o", "--output")
    ap.add_argument("--max-age", type=int, default=30)
    args = ap.parse_args()
    comp = load_json(args.comparison)
    base = Path(args.comparison).resolve().parent
    R = Results()
    if comp.get("schema") != COMPARISON_SCHEMA:
        R.add("error", "V0", "schema", f"schema が {COMPARISON_SCHEMA} ではありません")

    # ---- V13 report language (the language the user asked in)
    rl = comp.get("report_language")
    if rl is None:
        R.add("warn", "V13", "report_language",
              "report_language がありません。ja とみなします。ユーザーが質問に使った言語の BCP 47 タグ(ja / en / zh-CN など)を書くこと")
    elif not isinstance(rl, str) or not re.fullmatch(r"[A-Za-z]{2,3}([-_][A-Za-z0-9]{2,8})*", rl.strip()):
        R.add("error", "V13", "report_language", f"report_language は BCP 47 の言語タグ(ja / en / zh-CN など): {rl!r}")
    lang = report_lang(comp)
    if lang != "ja":
        old = sorted({k for p in comp.get("pairs") or [] for o in [p, *(p.get("differences") or []),
                      *(e for d in p.get("differences") or [] for e in d.get("evidence") or [])]
                      for k in o if k in ("topic_ja", "summary_ja", "translation_ja")})
        if old:
            R.add("warn", "V13", "report_language",
                  f"報告言語が {lang} なのに日本語用の項目 {old} があります。報告には出ません。topic / summary / translation に報告言語で書くこと")

    # ---- V10 approach (who chose which comparative method, and why)
    ap = comp.get("approach") or {}
    primary = ap.get("primary")
    used = [primary] + list(ap.get("secondary") or [])
    if not ap:
        R.add("error", "V10", "approach", "比較のアプローチ(approach)が書かれていません。references/approaches.md を見て選ぶ")
    else:
        for a in used:
            if a not in APPROACHES:
                R.add("error", "V10", "approach", f"未知のアプローチ: {a!r}(候補: {sorted(APPROACHES)})")
        if ap.get("chosen_by") not in ("user", "agent"):
            R.add("error", "V10", "approach", "chosen_by は user(ユーザーが指定)か agent(エージェントが判断)")
        if not (ap.get("reason") or "").strip():
            R.add("error", "V10", "approach", "アプローチを選んだ理由(reason)が必要です")
        if ap.get("chosen_by") == "user" and not (ap.get("user_request") or "").strip():
            R.add("warn", "V10", "approach", "ユーザー指定なら、その言葉を user_request に残すこと")
        if ap.get("purpose") not in PURPOSES:
            R.add("warn", "V10", "approach", f"比較の目的(purpose)を書くこと。候補: {sorted(PURPOSES)}")
        if not ap.get("emphasis"):
            ap["emphasis"] = APPROACH_DEF.get("default_emphasis", "両方")
        elif ap["emphasis"] not in EMPHASES:
            R.add("error", "V10", "approach", f"emphasis は {sorted(EMPHASES)} のいずれか")
    reqs = {}
    for a in used:
        reqs.update((APPROACHES.get(a) or {}).get("requires") or {})
    allow_non_current = bool(comp.get("historical") or reqs.get("allow_non_current"))

    # ---- V1/V2 laws
    laws, idx = {}, {}
    for side in ("JP", "CN"):
        meta = (comp.get("laws") or {}).get(side) or {}
        f = meta.get("file")
        p = (base / f) if f and not Path(f).is_absolute() else Path(f or "")
        if not f or not p.exists():
            R.add("error", "V1", f"laws.{side}", f"法令ファイルが見つかりません: {f}")
            continue
        law = load_law(p)
        laws[side], idx[side] = law, article_index(law)
        if law.get("jurisdiction") != side:
            R.add("error", "V1", f"laws.{side}", f"jurisdiction が {side} ではありません")
        body = "\n".join(a.get("text", "") for a in iter_articles(law, include_suppl=True))
        cur = sha256(body)
        recorded = meta.get("content_sha256")
        if recorded and recorded != cur:
            R.add("error", "V1", f"laws.{side}", "比較作成後に法令データが変わっています(再取得された?)。比較をやり直してください")
        meta["content_sha256"] = cur
        L, S = law.get("law", {}), law.get("source", {})
        meta.update({"title": L.get("title"), "status": L.get("status"),
                     "promulgation_date": L.get("promulgation_date"),
                     "version_effective_date": L.get("version_effective_date"),
                     "retrieved_at": S.get("retrieved_at"), "database": S.get("database"),
                     "url": S.get("detail_url") or S.get("web_url") or S.get("endpoint")})
        if L.get("status") != "in_force":
            lvl = "warn" if allow_non_current else "error"
            R.add(lvl, "V2", f"laws.{side}", f"{L.get('title')} の状態は {L.get('status')}(現行法ではない)。"
                  "過去法との比較なら approach を historical にするか comparison.historical=true にして報告で明示すること")
        ra = S.get("retrieved_at")
        try:
            t = dt.datetime.fromisoformat((ra or "").replace("Z", "+00:00"))
            t = t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)
            age = (dt.datetime.now(dt.timezone.utc) - t).days
            if age > args.max_age:
                R.add("warn", "V2", f"laws.{side}", f"取得から {age} 日経過。最新版か再取得して確認すること")
        except ValueError:
            R.add("warn", "V2", f"laws.{side}", "取得日時が不明")

    def side_of(aid):
        return aid.split(":", 1)[0] if isinstance(aid, str) else None

    def check_ids(ids, side, where):
        ok = True
        for aid in ids or []:
            if side_of(aid) != side:
                R.add("error", "V3", where, f"{side} 側に別法域の条文 id: {aid}")
                ok = False
            elif side in idx and aid not in idx[side]:
                R.add("error", "V3", where, f"条文 id が存在しません: {aid}")
                ok = False
        return ok

    referenced = {"JP": set(), "CN": set()}
    for pr in comp.get("pairs") or []:
        pid = pr.get("pair_id", "?")
        check_ids(pr.get("jp_articles"), "JP", pid)
        check_ids(pr.get("cn_articles"), "CN", pid)
        referenced["JP"].update(pr.get("jp_articles") or [])
        referenced["CN"].update(pr.get("cn_articles") or [])
        rel = pr.get("relation")
        if rel not in RELATIONS:
            R.add("error", "V3", pid, f"relation が不正: {rel}")
        if rel == "jp_only" and pr.get("cn_articles"):
            R.add("error", "V3", pid, "jp_only なのに cn_articles がある")
        if rel == "cn_only" and pr.get("jp_articles"):
            R.add("error", "V3", pid, "cn_only なのに jp_articles がある")
        status_low = False
        if float(pr.get("alignment_confidence", 1)) < 0.9:
            status_low = True
        for d in pr.get("differences") or []:
            did = d.get("diff_id", pid)
            if d.get("type") not in DIFF_TYPES:
                R.add("error", "V5", did, f"差異の type が不正: {d.get('type')}")
            sides = set()
            for ev in d.get("evidence") or []:
                aid = ev.get("article")
                s = side_of(aid)
                if not check_ids([aid], s if s in ("JP", "CN") else "?", did):
                    ev["verified"] = False
                    continue
                sides.add(s)
                art = idx.get(s, {}).get(aid)
                if art is None:
                    continue
                q = ev.get("quote") or ""
                if not q.strip():
                    R.add("error", "V4", did, f"{aid} の引用が空です")
                    ev["verified"] = False
                    continue
                ok, ratio, near = quote_found(q, art.get("text", ""))
                ev["verified"] = ok
                if not ok:
                    R.add("error", "V4", did, f"{aid} に引用文が見つかりません(類似度 {ratio:.2f})",
                          quote=q, closest=near)
                if needs_translation(s, lang) and not field(ev, "translation", lang):
                    R.add("warn", "V4", did, f"{aid} の引用に報告言語({lang})の参考訳(translation)がありません")
            if d.get("type") not in ("片方のみ",) and sides != {"JP", "CN"}:
                R.add("error", "V5", did, f"両法域の根拠引用が必要です(現在: {sorted(sides) or 'なし'})")
            if d.get("type") == "片方のみ" and not sides:
                R.add("error", "V5", did, "片方のみ でも、存在する側の根拠引用が必要です")
            if d.get("type") == "規律の強度" and not (d.get("direction") and d.get("baseline")):
                R.add("error", "V6", did, "強度の比較には direction と baseline(何を基準に厳しい/緩いか)が必要")
            if float(d.get("confidence", 1)) < 0.9:
                status_low = True
        if status_low and pr.get("review_status") != "needs_review":
            pr["review_status"] = "needs_review"
            R.add("warn", "V8", pid, "確信度 0.9 未満のため needs_review に変更")
        pr.setdefault("review_status", "confirmed")

    # ---- V7 absences
    for i, ab in enumerate(comp.get("absences") or []):
        side = ab.get("side")
        where = f"absences[{i}]"
        terms = ab.get("search_terms") or []
        if side not in laws:
            R.add("error", "V7", where, f"side が不正か法令未読込: {side}")
            continue
        if not terms:
            R.add("error", "V7", where, "『規定なし』の主張には search_terms(探した語)が必要です")
            continue
        hits = []
        keys = [to_common(norm_text(t)) for t in terms]
        for a in iter_articles(laws[side], include_suppl=True):
            tx = to_common(norm_text(a.get("text", "")))
            f = [t for t, k in zip(terms, keys) if k in tx]
            if f:
                hits.append({"article": a["id"], "label": a.get("label"), "terms": f})
        ab["search_hits"] = hits[:20]
        allowed = set(ab.get("reviewed_hits") or [])
        unexplained = [h for h in hits if h["article"] not in allowed]
        if unexplained:
            R.add("error", "V7", where, f"『規定なし』としたが {len(unexplained)} 条で検索語がヒット。"
                  "読んで無関係なら reviewed_hits に id を入れて理由を note に書くこと",
                  hits=unexplained[:10])
        ab["verified"] = not unexplained
        for r in ab.get("related_articles") or []:
            check_ids([r], side_of(r), where)
        referenced.setdefault(side_of((ab.get("related_articles") or [""])[0]) or "x", set()).update(ab.get("related_articles") or [])

    # ---- V11 absence is not difference: say where functional equivalents were looked for
    lvl11 = "error" if reqs.get("equivalents_for_absence") else "warn"

    def has_equivalents(x):
        e = x.get("equivalents_considered")
        return bool(e.strip()) if isinstance(e, str) else bool(e)

    for pr in comp.get("pairs") or []:
        one_side = pr.get("relation") in ("jp_only", "cn_only") or any(
            d.get("type") == "片方のみ" for d in pr.get("differences") or [])
        if one_side and not has_equivalents(pr):
            R.add(lvl11, "V11", pr.get("pair_id", "?"),
                  "片方にしかない規定とするなら、相手側で同じ働きをする仕組み(別の条・別の法律・下位法令・判例・慣行)を"
                  "どこまで探したかを equivalents_considered に書く。範囲外なら「範囲外のため未確認」と書く")
    for i, ab in enumerate(comp.get("absences") or []):
        if not has_equivalents(ab):
            R.add(lvl11, "V11", f"absences[{i}]",
                  "「規定なし」は条文の不在であり、機能の不在とは限らない。代わりの仕組みを探した範囲を equivalents_considered に書く")

    # ---- V12 false friends in pairs claimed to be equivalent
    for pr in comp.get("pairs") or []:
        if pr.get("relation") != "equivalent":
            continue
        txt = {s: to_common(norm_text(" ".join((idx.get(s, {}).get(a) or {}).get("text", "")
                                               for a in pr.get(k) or [])))
               for s, k in (("JP", "jp_articles"), ("CN", "cn_articles"))}
        for ff in FALSE_FRIENDS:
            hit_j = [t for t in ff.get("ja") or [] if to_common(norm_text(t)) in txt["JP"]]
            hit_c = [t for t in ff.get("zh") or [] if to_common(norm_text(t)) in txt["CN"]]
            if hit_j and hit_c:
                R.add("warn", "V12", pr.get("pair_id", "?"),
                      f"「{hit_j[0]}」と「{hit_c[0]}」は字や役割が似ていても同じとは限らない: {ff.get('note', '')}")

    # ---- V10 approach-specific conditions
    pairs = comp.get("pairs") or []
    if len(pairs) < reqs.get("min_pairs", 0):
        R.add("error", "V10", "pairs", "対応の組が 1 つもありません")
    if reqs.get("evidence_both_sides_every_pair"):
        for pr in pairs:
            if pr.get("jp_articles") and pr.get("cn_articles"):
                sides = {(ev.get("article") or "").split(":", 1)[0]
                         for d in pr.get("differences") or [] for ev in d.get("evidence") or []}
                if not {"JP", "CN"} <= sides:
                    R.add("error", "V10", pr.get("pair_id", "?"), "文言対照では、各組に両側の条文の引用が必要です")
    if reqs.get("structure_outline"):
        st = comp.get("structure") or {}
        for side in ("JP", "CN"):
            if not (st.get(side) or "").strip():
                R.add("error", "V10", f"structure.{side}", "構造比較では structure に両法令の構成の要約が必要です")
    if reqs.get("baseline_for_all_strength"):
        n = sum(1 for pr in pairs for d in pr.get("differences") or [] if d.get("type") == "規律の強度")
        if n == 0:
            R.add("warn", "V10", "pairs", "規制強度比較なのに「規律の強度」の差異が 1 つもありません")
    if reqs.get("context_sources"):
        cs = comp.get("context_sources") or []
        if not cs:
            R.add("error", "V10", "context_sources", "文脈的比較では、背景の主張と出典を context_sources に書く")
        for i, c in enumerate(cs):
            if c.get("basis") == "speculation" or not (c.get("source") or "").strip():
                c["basis"] = "speculation"
                R.add("warn", "V10", f"context_sources[{i}]", f"出典のない背景説明は推測として報告します: {c.get('claim', '')[:40]}")

    # ---- V9 coverage
    for side in ("JP", "CN"):
        sc = (comp.get("scope") or {}).get(side) or {}
        if side not in laws:
            continue
        nums = sc.get("articles")  # explicit list of ids in scope, optional
        chap = sc.get("chapter")
        in_scope = []
        for a in laws[side].get("articles") or []:
            if a.get("deleted"):
                continue
            if nums is not None and a["id"] not in nums:
                continue
            if chap and not any(chap in (p.get("title") or "") for p in a.get("path") or []):
                continue
            in_scope.append(a)
        missing = [a.get("label") or a["num"] for a in in_scope if a["id"] not in referenced[side]]
        comp.setdefault("coverage", {})[side] = {"in_scope": len(in_scope), "referenced": len(in_scope) - len(missing),
                                                "not_referenced": missing}
        if missing:
            R.add("info", "V9", f"scope.{side}", f"対象範囲のうち {len(missing)} 条が未検討: {missing[:15]}"
                  + (" …" if len(missing) > 15 else ""))

    comp["verification"] = {
        "tool": "jcl-compare/verify.py 0.1.0",
        "verified_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "errors": R.count("error"), "warnings": R.count("warn"),
        "quotes_total": sum(len(d.get("evidence") or []) for p in comp.get("pairs") or [] for d in p.get("differences") or []),
        "quotes_verified": sum(1 for p in comp.get("pairs") or [] for d in p.get("differences") or []
                               for e in d.get("evidence") or [] if e.get("verified")),
        "results": R.items,
    }
    out = args.output or str(Path(args.comparison).with_suffix("")) + ".verified.json"
    dump_json(comp, out)
    for it in R.items:
        print(f"[{it['level']}] {it['check']} {it['where']}: {it['message']}", file=sys.stderr)
        if it.get("closest"):
            print(f"        最も近い箇所: {it['closest'][:80]}", file=sys.stderr)
    v = comp["verification"]
    print(f"[summary] errors={v['errors']} warnings={v['warnings']} quotes={v['quotes_verified']}/{v['quotes_total']} -> {out}",
          file=sys.stderr)
    sys.exit(1 if v["errors"] else 0)


if __name__ == "__main__":
    main()
