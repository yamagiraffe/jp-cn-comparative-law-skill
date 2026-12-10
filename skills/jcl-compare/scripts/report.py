#!/usr/bin/env python3
"""Render a verified jcl-comparison file as a Markdown report.

The report language follows comparison.report_language (the language the user
asked in): headings, table labels and boilerplate come from
references/report_labels.json (ja / en / zh; other languages fall back to en,
and the agent translates those fixed strings). Quotes are never translated;
reference translations come from evidence[].translation.

Refuses to render when verification is missing or has errors, unless --draft is
given (then the report carries an "unverified draft" banner).

Usage: report.py COMPARISON.verified.json [-o report.md] [--draft]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jcl_common import (SIDES, article_index, article_law_id, field as _field, label_lang, law_entries,  # noqa: E402
                        law_id, law_title, load_json, load_law, report_lang, resolve, short_title)

REF = Path(__file__).resolve().parent.parent / "references"
APPROACH_DEF = load_json(REF / "approaches.json")
APPROACHES = {a["id"]: a for a in APPROACH_DEF["approaches"]}
AXES = APPROACH_DEF.get("axes") or {}
LABELS = load_json(REF / "report_labels.json")


def esc(s):
    return str(s or "").replace("|", "\\|").replace("\n", " ")


def labels_for(lang):
    if isinstance(LABELS.get(lang), dict):
        return lang, LABELS[lang]
    fb = LABELS.get("fallback", "en")
    print(f"[info] no built-in labels for report_language '{lang}': fixed headings are in '{fb}'. "
          "Translate the headings and boilerplate (not the quotes) into the user's language.", file=sys.stderr)
    return fb, LABELS[fb]


def approach_text(T, lang, aid):
    """(name, summary, unit, limits) of an approach in the report language."""
    A = APPROACHES.get(aid, {})
    if lang == "ja":
        return A.get("ja", aid), A.get("summary", ""), A.get("unit", "—"), A.get("limits", "—")
    t = (T.get("approaches") or {}).get(aid) or {}
    return t.get("name", aid), t.get("summary", ""), t.get("unit", "—"), t.get("limits", "—")


def axis_value(T, lang, k, v):
    if lang == "ja":
        return (AXES.get(k) or {}).get("values", {}).get(v, v)
    return (T.get("axes") or {}).get(v, v)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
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
    src_lang = report_lang(comp)          # language the free text is written in

    def field(d, key):
        return _field(d, key, src_lang)

    lang, T = labels_for(label_lang(comp))
    sep = T["sep"]

    ent = {side: law_entries(comp, side) for side in SIDES}   # 0.1: one law per side; 0.2: a law set
    idx, titles = {}, {}
    for side in SIDES:
        idx[side] = {}
        for m in ent[side]:
            law = load_law(resolve(base, m["file"]))
            idx[side].update(article_index(law))
            titles[law_id(law)] = law_title(law)
    multi = {side: len(ent[side]) > 1 for side in SIDES}

    def label(aid):
        s = aid.split(":", 1)[0]
        a = idx.get(s, {}).get(aid)
        if not a:
            return aid
        lab = a.get("label") or a["num"]
        return f"{short_title(titles.get(article_law_id(aid), ''))} {lab}" if multi.get(s) else lab

    def labels(ids):
        return sep.join(label(i) for i in ids or []) or "—"

    def rel(r):
        return T["relation"].get(r, r)

    def diff_type(t):
        return (T.get("diff_type") or {}).get(t, t)

    unk = T["unknown"]
    L = []
    if v.get("errors"):
        L += [T["draft_banner"].format(n=v["errors"]), ""]
    names = {side: sep.join((m.get("title") if not multi[side] else short_title(m.get("title"))) or unk
                            for m in ent[side]) for side in SIDES}
    L += ["# " + T["title"].format(jp=names["JP"], cn=names["CN"]), ""]
    if comp.get("question"):
        L += [T["question"].format(q=comp["question"]), ""]
    L += [T["laws_heading"], "", T["laws_header"], "|---|---|---|---|---|---|---|"]
    for side in SIDES:
        for m in ent[side]:
            role = (T["role"].get(m["role"]) if multi[side] and m.get("role") in T["role"] else None)
            title = esc(m.get("title")) + (T["paren"].format(x=role) if role else "")
            L.append(f"| {T['side'][side]} | {title} | {m.get('version_effective_date') or unk} | {m.get('promulgation_date') or unk} "
                     f"| {T['status'].get(m.get('status'), m.get('status'))} | {m.get('retrieved_at') or unk} | [{esc(m.get('database'))}]({m.get('url')}) |")
    sc = comp.get("scope") or {}
    if sc:
        whole = T["scope_whole"]

        def scope_label(x):
            xs = x if isinstance(x, list) else [x or {}]
            return sep.join(esc(y.get("label") or y.get("law") or whole) for y in xs if isinstance(y, dict)) or whole

        L += ["", T["scope"].format(jp=scope_label(sc.get("JP")), cn=scope_label(sc.get("CN")))]
    if any(multi.values()) or comp.get("omission_check"):
        L += ["", T["omission_heading"], ""]
        for side in SIDES:
            for m in ent[side]:
                if m.get("selected_by") in T["selected_by"]:
                    L.append(T["laws_selected"].format(title=esc(m.get("title")), who=T["selected_by"][m["selected_by"]],
                                                       reason=T["paren"].format(x=esc(m["reason"])) if m.get("reason") else ""))
        oc = comp.get("omission_check") or {}
        if oc.get("method"):
            L += ["", T["omission_method"].format(x=esc(oc["method"])), ""]
        for c in oc.get("candidates") or []:
            L.append(T["omission_line"].format(title=esc(c.get("title")),
                                               why=T["paren"].format(x=esc(c["reason"])) if c.get("reason") else "",
                                               decision=T["omission_decision"].get(c.get("decision"), c.get("decision"))))
    if comp.get("law_map"):
        L += ["", T["law_map_heading"], ""]
        for g in comp["law_map"]:
            if isinstance(g, dict):
                L.append(T["law_map_line"].format(jp=esc(sep.join(g.get("jp") or [])), cn=esc(sep.join(g.get("cn") or [])))
                         + (T["paren"].format(x=esc(g["note"])) if g.get("note") else ""))
    if comp.get("historical"):
        L += ["", T["historical"]]
    ap = comp.get("approach") or {}
    if ap:
        name, summary, unit, limits = approach_text(T, lang, ap.get("primary"))
        who = T["chosen_by"]["user" if ap.get("chosen_by") == "user" else "agent"]
        L += ["", T["approach_heading"], "", T["approach_line"].format(name=name, who=who, summary=summary), ""]
        if ap.get("secondary"):
            L.append(T["secondary"].format(x=sep.join(approach_text(T, lang, x)[0] for x in ap["secondary"])) + "  ")
        if ap.get("user_request"):
            L.append(T["user_request"].format(x=ap["user_request"]) + "  ")
        if ap.get("purpose") or ap.get("emphasis"):
            pur = ap.get("purpose")
            emp = ap.get("emphasis") or "両方"
            L.append(T["purpose_line"].format(purpose=(T.get("purpose") or {}).get(pur, pur) if pur else T["not_given"],
                                              emphasis=(T.get("emphasis") or {}).get(emp, emp)) + "  ")
        ax = APPROACHES.get(ap.get("primary"), {}).get("axes") or {}
        if ax:
            L.append(T["position"].format(x=sep.join(axis_value(T, lang, k, x) for k, x in ax.items())) + "  ")
        L.append(T["reason"].format(x=ap.get("reason", "")) + "  ")
        L.append(T["unit_limits"].format(unit=unit, limits=limits))
        if ap.get("chosen_by") == "agent":
            L += ["", T["other_approaches"]]
    if comp.get("structure"):
        st = comp["structure"]
        L += ["", T["structure_heading"], "", f"- {T['side']['JP']}{T['colon']}{st.get('JP', '')}",
              f"- {T['side']['CN']}{T['colon']}{st.get('CN', '')}"]
        if st.get("comparison"):
            L.append(f"- {T['structure_compare']}{T['colon']}{st['comparison']}")
    L += ["", T["summary_heading"], ""]
    L += [f"- {c}" for c in comp.get("conclusions") or [T["summary_missing"]]]

    L += ["", T["table_heading"], "", T["table_header"], "|---|---|---|---|---|---|---|"]
    for p in comp.get("pairs") or []:
        diffs = [d for d in p.get("differences") or [] if d.get("type") != "共通"]
        main = field(diffs[0], "summary") if diffs else (field((p.get("differences") or [{}])[0], "summary") or field(p, "summary"))
        main = esc(main)
        rs = T["needs_review"] if p.get("review_status") == "needs_review" else "✓"
        L.append(f"| {p['pair_id']} | {esc(field(p, 'topic') or p.get('dimension'))} | {labels(p.get('jp_articles'))} | "
                 f"{labels(p.get('cn_articles'))} | {rel(p.get('relation'))} | {(main[:80] + '…') if len(main) > 80 else main} | {rs} |")

    L += ["", T["details_heading"], ""]
    for p in comp.get("pairs") or []:
        L += [f"### {p['pair_id']} {field(p, 'topic') or p.get('dimension')}", "",
              T["pair_line"].format(jp=labels(p.get("jp_articles")), cn=labels(p.get("cn_articles")),
                                    rel=rel(p.get("relation")), conf=p.get("alignment_confidence", "—")), ""]
        if field(p, "summary"):
            L += [field(p, "summary"), ""]
        if p.get("equivalents_considered"):
            L += [T["equivalents"].format(x=p["equivalents_considered"]), ""]
        for d in p.get("differences") or []:
            head = f"**[{diff_type(d.get('type'))}]** {field(d, 'summary') or ''}"
            if d.get("direction"):
                head += T["direction_line"].format(dir=T["direction"].get(d["direction"], d["direction"]), baseline=d.get("baseline"))
            L += [head, ""]
            for ev in d.get("evidence") or []:
                mark = T["verified"] if ev.get("verified") else T["unverified"]
                L.append("> " + T["quote"].format(label=label(ev["article"]), quote=ev.get("quote")) + T["mark"].format(m=mark) + "  ")
                if field(ev, "translation"):
                    L.append(f"> {T['translation']}{T['colon']}{field(ev, 'translation')}  ")
            L.append("")

    def db_line(ab):
        db = [e for e in (ab.get("db_search") if isinstance(ab.get("db_search"), list) else [ab.get("db_search")])
              if isinstance(e, dict)]
        if not db:
            return ""
        src = sep.join(dict.fromkeys(
            f"{e.get('source') or ''} {(e.get('retrieved_at') or e.get('file_mtime') or '')[:10]}".strip() for e in db))
        found = {True: [], False: []}   # exact (the term is in the returned sentence) / inexact (flk: maybe a part of it)
        for e in db:
            for r in e.get("outside_set") or []:
                if isinstance(r, dict) and r.get("kind") == "statute" and r.get("status") not in ("repealed", "amended"):
                    lst = found[bool(e.get("exact"))]
                    if r.get("title") not in lst:
                        lst.append(r.get("title"))
        names = lambda xs: sep.join(esc(x) for x in xs[:5]) + (" …" if len(xs) > 5 else "")
        out = ""
        if found[True]:
            out += T["absence_db"].format(src=src, n=len(found[True]), laws=names(found[True]))
        if found[False]:
            out += T["absence_db_maybe"].format(src=src, n=len(found[False]), laws=names(found[False]))
        if any(e.get("truncated") for e in db):
            out += T["absence_db_partial"].format(src=src)
        return out or T["absence_db_none"].format(src=src)

    if comp.get("absences"):
        L += [T["absences_heading"], ""]
        for ab in comp["absences"]:
            side = T["side"]["CN" if ab["side"] == "CN" else "JP"]
            ok = T["absence_ok"] if ab.get("verified") else T["absence_ng"]
            L.append(f"- **{T['absence_side'].format(side=side)}** {ab.get('claim')}"
                     + T["absence_terms"].format(terms=sep.join(ab.get("search_terms") or []), ok=ok)
                     + (T["absence_scope"].format(laws=sep.join(ab["searched_laws"]))
                        if ab.get("searched_laws") and multi.get(ab.get("side")) else "")
                     + db_line(ab)
                     + (T["absence_note"].format(x=ab["note"]) if ab.get("note") else "")
                     + (" " + T["equivalents"].format(x=ab["equivalents_considered"]) if ab.get("equivalents_considered") else ""))
        L.append("")

    if comp.get("context_sources"):
        L += [T["context_heading"], ""]
        for c in comp["context_sources"]:
            tag = T["speculation"] if c.get("basis") == "speculation" else T["source"].format(x=c.get("source"))
            L.append(f"- {c.get('claim')}" + T["paren"].format(x=tag))
        L.append("")

    L += [T["verification_heading"], "",
          T["quotes_line"].format(ok=v["quotes_verified"], total=v["quotes_total"]),
          T["errors_line"].format(e=v["errors"], w=v["warnings"], at=v["verified_at"])]
    cov = comp.get("coverage") or {}
    for side in SIDES:
        if side in cov:
            c = cov[side]
            nr = c["not_referenced"]
            L.append(T["coverage_line"].format(side=T["side"][side], n=c["in_scope"], r=c["referenced"])
                     + (T["coverage_missing"].format(x=sep.join(nr[:20]) + (" …" if len(nr) > 20 else "")) if nr else ""))
    probs = [r for r in v.get("results") or [] if r["level"] in ("error", "warn")]
    if probs:
        L += ["", f"<details><summary>{T['issues_summary']}</summary>", ""]
        L += [f"- [{r['level']}] {r['where']}: {r['message']}" for r in probs]
        L += ["", "</details>"]

    L += ["", T["notes_heading"], ""]
    cs = comp.get("candidate_search")
    if isinstance(cs, dict) and cs.get("flow") in ("embedding", "llm"):
        CS = T["candidate_search"]
        if cs["flow"] == "embedding":
            L.append("- " + CS["embedding"].format(model=T["paren"].format(x=esc(cs["model"])) if cs.get("model") else ""))
        else:
            reader = CS["reader"].get(cs.get("reader") or "default", CS["reader"]["default"])
            if comp.get("law_map"):
                L.append("- " + CS["llm"].format(reader=reader, rescue=CS["rescue_yes"] if cs.get("rescue") else CS["rescue_no"]))
            else:  # one law per side without a map: nothing was narrowed
                L.append("- " + CS["llm_unnarrowed"].format(reader=reader))
    L += [f"- {x}" for x in comp.get("limitations") or []]
    L += ["- " + n.format(translation_note=T["translation_note"]) for n in T["notes"]]
    text = "\n".join(L) + "\n"
    if args.output == "-":
        print(text)
    else:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"[info] wrote {args.output}", file=sys.stderr)


if __name__ == "__main__":
    main()
