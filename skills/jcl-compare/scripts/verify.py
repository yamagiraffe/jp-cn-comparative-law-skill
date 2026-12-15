#!/usr/bin/env python3
"""Mechanically verify a jcl-comparison file (0.1 or 0.2) against the normalized laws.

jcl-comparison/0.2 lets each side hold a law set (laws.JP / laws.CN are lists);
0.1 files (one law per side) are read as sets of one.

Checks (each result is ok / warn / error):
  V1 law files exist, are jcl-law, and content_sha256 still matches (data not changed);
     the same law is not in a set twice
  V2 laws are current: status in_force, retrieved within --max-age days
  V3 every cited article id exists in the right side's law set
  V4 every evidence quote appears verbatim in the cited article (after
     whitespace / width / punctuation normalization; "…" splits a quote into
     ordered fragments). Near-misses report the closest passage.
  V5 every difference has evidence from both sides, except type 片方のみ
  V6 strength comparisons (規律の強度) state direction AND baseline
  V7 absence claims: the search terms are searched in EVERY law of that side's
     set (whole text, supplementary provisions included); any hit contradicts
     "no such provision" and is an error. Optional absences[].db_search (from
     lawset.py hits: full-text search of the official database) shows laws OUTSIDE
     the set that contain the term: current statutes there are a warning (the
     claim holds for the set only; the user decides in omission_check whether to
     add them) unless omission_check already records a decision; no db_search is info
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
  V14 law sets (0.2): each law says who chose it (selected_by user | suggested)
     and why; the omission check (omission_check: laws the agent looked for and
     told the user about) is recorded; subordinate legislation (政令・省令・
     行政法规 …) is warned about (out of scope for now); law_map entries name laws
     of the set; a related law no pair or absence uses is reported (info)
  V15 how the candidates were found (candidate_search): flow "embedding" (flow A:
     every article compared, nothing narrowed) or "llm" (flow B: a model read
     bundles narrowed by the law map). Flow B law sets need law_map; CN chapters in
     scope that no law_map group names are warned about unless left out with
     {"jp": [], "cn": [...], "note": ...}; no rescue step is reported (info)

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
from jcl_common import (COMPARISON_SCHEMA, COMPARISON_SCHEMAS, SIDES, article_index, article_law_id,  # noqa: E402
                        dump_json, field, is_statute, iter_articles, law_entries, law_id, law_of_key, law_title,
                        load_json, load_law, needs_translation, norm_text, path_matches, report_lang, resolve,
                        select_articles, sha256, short_title, unknown_law_keys, unmapped_units)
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
    if comp.get("schema") not in COMPARISON_SCHEMAS:
        R.add("error", "V0", "schema", f"schema は {' / '.join(COMPARISON_SCHEMAS)} のいずれか(新しく書くなら {COMPARISON_SCHEMA})")
    v01 = comp.get("schema") == "jcl-comparison/0.1"
    for side in SIDES:
        if v01 and isinstance((comp.get("laws") or {}).get(side), list):
            R.add("error", "V0", f"laws.{side}", "法令を複数並べるなら schema を jcl-comparison/0.2 にする")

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

    # ---- V1/V2 laws (each side is a law set; 0.1 = a set of one)
    laws, idx = {}, {}          # side -> [law, ...], side -> {article id: article}
    for side in SIDES:
        entries = law_entries(comp, side)
        if not entries:
            R.add("error", "V1", f"laws.{side}", "法令が指定されていません")
        laws[side], idx[side], seen = [], {}, {}
        for i, meta in enumerate(entries):
            where = f"laws.{side}" if isinstance(comp["laws"][side], dict) else f"laws.{side}[{i}]"
            f = meta.get("file")
            p = resolve(base, f)
            if not f or not p.exists():
                R.add("error", "V1", where, f"法令ファイルが見つかりません: {f}")
                continue
            law = load_law(p)
            if law.get("jurisdiction") != side:
                R.add("error", "V1", where, f"jurisdiction が {side} ではありません")
            lid = law_id(law)
            if lid in seen:
                R.add("error", "V1", where, f"{law_title(law)} は {seen[lid]} と同じ法令です(版違いも含め、1つの法令は1回だけ入れる)")
                continue
            seen[lid] = where
            laws[side].append(law)
            idx[side].update(article_index(law))
            body = "\n".join(a.get("text", "") for a in iter_articles(law, include_suppl=True))
            cur = sha256(body)
            recorded = meta.get("content_sha256")
            if recorded and recorded != cur:
                R.add("error", "V1", where, "比較作成後に法令データが変わっています(再取得された?)。比較をやり直してください")
            meta["content_sha256"] = cur
            L, S = law.get("law", {}), law.get("source", {})
            meta.update({"title": L.get("title"), "law_id": lid, "law_type": L.get("law_type"), "status": L.get("status"),
                         "promulgation_date": L.get("promulgation_date"),
                         "version_effective_date": L.get("version_effective_date"),
                         "retrieved_at": S.get("retrieved_at"), "database": S.get("database"),
                         "url": S.get("detail_url") or S.get("web_url") or S.get("endpoint")})
            if L.get("status") != "in_force":
                lvl = "warn" if allow_non_current else "error"
                R.add(lvl, "V2", where, f"{L.get('title')} の状態は {L.get('status')}(現行法ではない)。"
                      "過去法との比較なら approach を historical にするか comparison.historical=true にして報告で明示すること")
            ra = S.get("retrieved_at")
            try:
                t = dt.datetime.fromisoformat((ra or "").replace("Z", "+00:00"))
                t = t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)
                age = (dt.datetime.now(dt.timezone.utc) - t).days
                if age > args.max_age:
                    R.add("warn", "V2", where, f"取得から {age} 日経過。最新版か再取得して確認すること")
            except ValueError:
                R.add("warn", "V2", where, "取得日時が不明")
            # ---- V14 law set entries
            if not v01:
                if not is_statute(law):
                    R.add("warn", "V14", where, f"{L.get('title')} は下位法令({L.get('law_type')})。法令群には現時点では"
                          "法律レベルだけを入れる。ユーザーが求めた場合だけ残し、limitations にそう書く")
                if meta.get("selected_by") not in ("user", "suggested"):
                    R.add("warn", "V14", where, "selected_by を書く: user(ユーザーが指定) / suggested(エージェントが漏れとして"
                          "知らせ、ユーザーが加えると決めた)。エージェントの判断だけで法令を加えない")
                if not (meta.get("reason") or "").strip() and meta.get("selected_by") == "suggested":
                    R.add("warn", "V14", where, "提案して加えた法令は、加えた理由(reason)を書く")
                if meta.get("role") not in (None, "primary", "related"):
                    R.add("error", "V14", where, f"role は primary / related: {meta.get('role')!r}")
        if not v01 and side in laws and len(entries) > 1 and \
                not any(m.get("role") == "primary" for m in entries):
            R.add("warn", "V14", f"laws.{side}", "法令群の中心になる法令に role: primary を付ける")

    if not v01:
        oc = comp.get("omission_check")
        if not isinstance(oc, dict) or not (oc.get("method") or "").strip():
            R.add("warn", "V14", "omission_check", "漏れの確認(引用されている法令や法令一覧の検索で、比較に要りそうな法令を探し、"
                  "ユーザーに知らせた結果)を omission_check に書く。lawset.py cited の出力が下書きになる")
        else:
            for i, c in enumerate(oc.get("candidates") or []):
                if c.get("decision") not in ("added", "declined", "out_of_scope", "pending"):
                    R.add("error", "V14", f"omission_check.candidates[{i}]",
                          "decision は added / declined / out_of_scope / pending のいずれか")
                elif c.get("decision") == "pending":
                    R.add("warn", "V14", f"omission_check.candidates[{i}]",
                          f"{c.get('title')}: ユーザーの判断がまだ(pending)。知らせて決めてもらうこと")
        for i, g in enumerate(comp.get("law_map") or []):
            if not isinstance(g, dict):
                R.add("error", "V14", f"law_map[{i}]", "law_map の各項目は {\"jp\": [...], \"cn\": [...]} の形")
                continue
            for side, k in (("JP", "jp"), ("CN", "cn")):
                keys = g.get(k) or []
                bad = unknown_law_keys(keys, laws.get(side) or [])
                if bad:
                    R.add("error", "V14", f"law_map[{i}].{k}", f"法令群にない法令を指しています: {bad}")
                elif keys and laws.get(side) and not select_articles(laws[side], keys):
                    R.add("warn", "V14", f"law_map[{i}].{k}", f"当たる条文がありません: {keys}")

    def side_of(aid):
        return aid.split(":", 1)[0] if isinstance(aid, str) else None

    def check_ids(ids, side, where):
        ok = True
        for aid in ids or []:
            if side_of(aid) != side:
                R.add("error", "V3", where, f"{side} 側に別法域の条文 id: {aid}")
                ok = False
            elif side in idx and aid not in idx[side]:
                known = {law_id(lw) for lw in laws.get(side) or []}
                why = "" if article_law_id(aid) in known else "(その法令は laws にありません)"
                R.add("error", "V3", where, f"条文 id が存在しません: {aid}{why}")
                ok = False
        return ok

    for i, rc in enumerate(comp.get("rejected_candidates") or []):  # candidates read and turned down (optional)
        where = f"rejected_candidates[{i}]"
        if not isinstance(rc, dict) or not all(isinstance(rc.get(k), (str, type(None))) for k in ("jp", "cn")):
            R.add("error", "V3", where, "退けた候補は {\"jp\": 条文 id, \"cn\": 条文 id, \"reason\": \"…\"} の形(id は1つずつ)")
            continue
        check_ids([rc.get("jp")] if rc.get("jp") else [], "JP", where)
        check_ids([rc.get("cn")] if rc.get("cn") else [], "CN", where)
        if not (rc.get("jp") and rc.get("cn")):
            R.add("error", "V3", where, "退けた候補には jp と cn の条文 id を両方書く")
        if not str(rc.get("reason") or "").strip():
            R.add("warn", "V3", where, "退けた理由(reason)を書く")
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
    decided = {(c.get("side"), short_title(c.get("title") or "")): c.get("decision")
               for c in (comp.get("omission_check") or {}).get("candidates") or [] if isinstance(c, dict)}

    def check_db_search(ab, side, terms, where):
        db = ab.get("db_search")
        if not db:
            R.add("info", "V7", where, "公式DBの全文検索(lawset.py hits)は未記録。法令群の外は確かめていない")
            return
        in_set = {short_title(law_title(x)) for x in laws[side]} | {law_id(x) for x in laws[side]}
        for e in db if isinstance(db, list) else [db]:
            if not isinstance(e, dict):
                R.add("error", "V7", where, "db_search の要素はオブジェクト(lawset.py hits の出力)にする")
                continue
            q = e.get("query")
            stale = [t for t in e.get("in_set") or [] if short_title(t) not in in_set]
            if stale:
                R.add("warn", "V7", where, f"db_search で比較対象の中とされた法令が法令群にない: {'、'.join(stale)}。"
                      "lawset.py hits --comparison で取り直す")
            if q not in terms:
                R.add("warn", "V7", where, f"db_search の語「{q}」が search_terms にない")
            if e.get("truncated"):
                R.add("info", "V7", where, f"「{q}」の公式DB検索は結果が途中まで(全 {e.get('total')} 件)。語を絞ると確かめやすい")
            open_ = []
            for r in e.get("outside_set") or []:
                if not isinstance(r, dict) or r.get("kind") != "statute" or r.get("status") in ("repealed", "amended"):
                    continue
                t = short_title(r.get("title") or "")
                if t in in_set or r.get("law_id") in in_set:
                    continue   # added to the set after the search
                dec = decided.get((side, t))
                if dec == "added":
                    R.add("warn", "V7", where, f"omission_check で added とした {r.get('title')} が法令群に入っていない")
                elif dec in (None, "pending"):
                    open_.append(r.get("title"))
            if open_ and not e.get("truncated"):
                R.add("warn", "V7", where,
                      f"比較対象の外の法律 {len(open_)} 本にも「{q}」がある({'、'.join(open_[:5])}"
                      f"{' ほか' if len(open_) > 5 else ''})。『規定なし』は法令群の範囲に限った主張として書き、"
                      "加えるかはユーザーに確認して omission_check に決定を書く"
                      + ("" if e.get("exact", side == "JP") else "(flk は語の一部でも当たるので、読んで確かめる)"))

    for i, ab in enumerate(comp.get("absences") or []):
        side = ab.get("side")
        where = f"absences[{i}]"
        terms = ab.get("search_terms") or []
        if not laws.get(side):
            R.add("error", "V7", where, f"side が不正か法令未読込: {side}")
            continue
        if not terms:
            R.add("error", "V7", where, "『規定なし』の主張には search_terms(探した語)が必要です")
            continue
        hits = []
        keys = [to_common(norm_text(t)) for t in terms]
        for law in laws[side]:
            for a in iter_articles(law, include_suppl=True):
                tx = to_common(norm_text(a.get("text", "")))
                f = [t for t, k in zip(terms, keys) if k in tx]
                if f:
                    hits.append({"article": a["id"], "law": law_title(law), "label": a.get("label"), "terms": f})
        ab["searched_laws"] = [law_title(lw) for lw in laws[side]]
        ab["search_hits"] = hits[:20]
        allowed = set(ab.get("reviewed_hits") or [])
        unexplained = [h for h in hits if h["article"] not in allowed]
        if unexplained:
            R.add("error", "V7", where, f"『規定なし』としたが {len(unexplained)} 条で検索語がヒット。"
                  "読んで無関係なら reviewed_hits に id を入れて理由を note に書くこと",
                  hits=unexplained[:10])
        ab["verified"] = not unexplained
        check_db_search(ab, side, terms, where)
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
    scope_arts = {}
    for side in SIDES:
        sc = (comp.get("scope") or {}).get(side)
        if not laws.get(side):
            continue
        # 0.1 style {"chapter", "articles"} applies to every law of the side; 0.2 may list
        # [{"law": LAWID or title, "chapter", "articles", "label"}] and then only listed laws are in scope.
        specs = sc if isinstance(sc, list) else [sc or {}]
        in_scope = []
        for j, spec in enumerate(specs):
            if not isinstance(spec, dict):
                continue
            targets = laws[side]
            if spec.get("law"):
                law, rest = law_of_key(spec["law"], laws[side])
                if law is None or rest:
                    R.add("error", "V9", f"scope.{side}[{j}]", f"法令群にない法令: {spec['law']}")
                    continue
                targets = [law]
            nums, chap = spec.get("articles"), spec.get("chapter")
            for law in targets:
                for a in law.get("articles") or []:
                    if a.get("deleted") or (nums is not None and a["id"] not in nums) or (chap and not path_matches(a, chap)):
                        continue
                    if a not in in_scope:
                        in_scope.append(a)
        scope_arts[side] = in_scope
        missing = [a for a in in_scope if a["id"] not in referenced[side]]
        multi = len(laws[side]) > 1
        titles = {law_id(lw): law_title(lw) for lw in laws[side]}
        lab = lambda a: (f"{titles.get(article_law_id(a['id']), '')} " if multi else "") + (a.get("label") or a["num"])  # noqa: E731
        comp.setdefault("coverage", {})[side] = {"in_scope": len(in_scope), "referenced": len(in_scope) - len(missing),
                                                "not_referenced": [lab(a) for a in missing]}
        if multi:
            comp["coverage"][side]["by_law"] = {
                titles[lid]: {"in_scope": sum(1 for a in in_scope if article_law_id(a["id"]) == lid),
                              "referenced": sum(1 for a in in_scope if article_law_id(a["id"]) == lid
                                                and a["id"] in referenced[side])} for lid in titles}
        if missing:
            nr = comp["coverage"][side]["not_referenced"]
            R.add("info", "V9", f"scope.{side}", f"対象範囲のうち {len(missing)} 条が未検討: {nr[:15]}"
                  + (" …" if len(nr) > 15 else ""))
        # ---- V14 a related law that nothing uses
        if multi:
            used_laws = {article_law_id(a) for a in referenced[side]}
            for lw in laws[side]:
                if law_id(lw) not in used_laws:
                    R.add("info", "V14", f"laws.{side}", f"{law_title(lw)} の条文はどの組・規定なしの主張にも使われていません"
                          "(検索範囲には入っている)")

    # ---- V15 how the candidates were found (flow A: embeddings, every article; flow B: a model, narrowed by law_map)
    cs = comp.get("candidate_search")
    law_set = any(len(laws.get(s) or []) > 1 for s in SIDES)
    if cs is None:
        if law_set:
            R.add("warn", "V15", "candidate_search", "対応候補の探し方を candidate_search に書く: "
                  "{\"flow\": \"embedding\"}(系統A: 埋め込みで全条文を比較)か {\"flow\": \"llm\", \"reader\": \"subagent\" | \"self\", "
                  "\"rescue\": true | false}(系統B: map で絞った束をモデルが判定)")
    elif not isinstance(cs, dict) or cs.get("flow") not in ("embedding", "llm"):
        R.add("error", "V15", "candidate_search", "candidate_search.flow は embedding(系統A)か llm(系統B)")
    else:
        if cs.get("reader") not in (None, "subagent", "self"):
            R.add("error", "V15", "candidate_search.reader", "reader は subagent(軽量モデルのサブエージェント)か self(エージェント自身)")
        lm = comp.get("law_map") or []
        unmapped = unmapped_units(laws.get("CN") or [], scope_arts.get("CN") or [], lm, "cn")[0] \
            if lm and laws.get("CN") else []
        shown = [f"{u['chapter']}({u['articles']} 条)" for u in unmapped[:10]] + (["…"] if len(unmapped) > 10 else [])
        if cs["flow"] == "llm":
            if law_set and not lm:
                R.add("error", "V15", "law_map", "系統B(モデルの判定)の法令群比較では、候補を絞った map を law_map に書く"
                      "(どの範囲で候補を探したかを報告に出すため)")
            if unmapped:
                R.add("warn", "V15", "law_map", f"law_map のどの組にもない中国の編・章 {len(unmapped)} 個は、候補を探していません: "
                      f"{shown}。組に加えて探し直すか、{{\"jp\": [], \"cn\": [...], \"note\": \"外した理由\"}} を law_map に書く")
            if not cs.get("rescue"):
                R.add("info", "V15", "candidate_search", "拾い直し(bundle.py rescue)をしていません。map の外の対応は探していない")
        elif unmapped:
            R.add("info", "V15", "law_map", f"law_map にない中国の編・章 {len(unmapped)} 個(候補は全条文から探したので情報のみ): {shown}")
        drafts = [i for i, g in enumerate(lm) if isinstance(g, dict) and "自動で作った下書き" in str(g.get("note") or "")]
        if drafts:
            R.add("info", "V15", "law_map", f"law_map[{drafts[0]}] など {len(drafts)} 組は align.py の下書きのままです。"
                  "条文を読んで直し、note を書き換えること")

    comp["verification"] = {
        "tool": "jcl-compare/verify.py 0.4.0",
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
