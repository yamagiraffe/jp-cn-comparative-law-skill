#!/usr/bin/env python3
"""Generate article-alignment CANDIDATES between a JP and a CN jcl-law file.

This script never decides the final correspondence. It ranks candidates so the
agent can read the right articles; the agent confirms or rejects each pair in
the comparison JSON (see references/workflow.md, step 3).

Score = 0.35 * function-dimension similarity (references/dimensions.json, IDF-weighted cosine)
      + 0.25 * legal-concept similarity     (references/terms.json, IDF-weighted cosine)
      + 0.30 * kanji bigram TF-IDF cosine   (simplified -> Japanese mapping; chapter titles included)
      + 0.10 * relative position in the law
(weights above are for --approach functional. textual weights the kanji
similarity and position more; structural adds a chapter-by-chapter outline.)

Usage:
  align.py JP.json CN.json [-o candidates.json] [--md candidates.md] [--top 3]
           [--approach functional|textual|structural]
           [--chapter-jp 総則] [--chapter-cn 总则]   # restrict to chapters/parts
"""
from __future__ import annotations

import argparse
import math
import re
from collections import Counter
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jcl_common import dump_json, load_json, load_law, norm_text  # noqa: E402
from kanji_map import to_common  # noqa: E402

REF = Path(__file__).resolve().parent.parent / "references"
CJK = re.compile(r"[一-鿿]")


def load_refs():
    dims = load_json(REF / "dimensions.json")["dimensions"]
    terms = load_json(REF / "terms.json")["terms"]
    return dims, terms


def hits(text: str, lang: str, entries, key="id"):
    out = set()
    for e in entries:
        words = e["ja"] if lang == "ja" else e["zh"]
        if any(w in text for w in words):
            out.add(e[key])
    return out


def bigrams(text: str) -> Counter:
    t = "".join(c for c in to_common(norm_text(text)) if CJK.match(c))
    return Counter(t[i:i + 2] for i in range(len(t) - 1))


def idf_table(docs) -> dict:
    df = Counter()
    for d in docs:
        df.update(set(d))
    n = len(docs)
    return {k: math.log((n + 1) / (v + 1)) + 1 for k, v in df.items()}


def wvec(features, idf) -> dict:
    if isinstance(features, Counter):
        v = {k: (1 + math.log(c)) * idf.get(k, 1.0) for k, c in features.items()}
    else:
        v = {k: idf.get(k, 1.0) for k in features}
    norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
    return {k: x / norm for k, x in v.items()}


def cos(a: dict, b: dict) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b.get(k, 0.0) for k, x in a.items())


def in_chapter(a, needle):
    if not needle:
        return True
    return any(needle in (p.get("title") or "") for p in a.get("path") or [])


def profile(law, lang, dims, terms, chapter):
    arts = [a for a in law.get("articles") or [] if not a.get("deleted") and in_chapter(a, chapter)]
    n = max(len(arts) - 1, 1)
    out = []
    for i, a in enumerate(arts):
        ctx = " ".join([a.get("caption") or ""] + [p.get("title") or "" for p in a.get("path") or []])
        body = a.get("text") or ""
        out.append({
            "id": a["id"], "label": a.get("label") or a["num"], "caption": a.get("caption"),
            "chapter": " / ".join(p.get("title_plain") or p.get("title") or "" for p in a.get("path") or []),
            "pos": i / n, "dims": hits(body + ctx, lang, dims), "concepts": hits(body, lang, terms, "concept"),
            "bigrams": bigrams(body + " " + ctx + " " + ctx), "excerpt": re.sub(r"\s+", " ", body)[:90],
        })
    return out


def vectorize(J, C):
    allp = J + C
    for key, vkey in (("dims", "vd"), ("concepts", "vk"), ("bigrams", "vb")):
        idf = idf_table([x[key] for x in allp])
        for x in allp:
            x[vkey] = wvec(x[key], idf)


WEIGHTS = {  # dimension, concept, lexical, position
    "functional": (0.35, 0.25, 0.30, 0.10),
    "structural": (0.35, 0.25, 0.30, 0.10),
    "textual": (0.15, 0.15, 0.50, 0.20),
}
W = WEIGHTS["functional"]


def score(j, c):
    d, k, b = cos(j["vd"], c["vd"]), cos(j["vk"], c["vk"]), cos(j["vb"], c["vb"])
    p = 1 - abs(j["pos"] - c["pos"])
    wd, wk, wb, wp = W
    if not j["concepts"] or not c["concepts"]:  # no concept evidence on one side: don't penalize
        wd, wk = wd + wk, 0.0
    return round(wd * d + wk * k + wb * b + wp * p, 4), d, k, b


def outline(profiles):
    """Group profiled articles by their path (chapter/section) for structural comparison."""
    groups = []
    for x in profiles:
        if not groups or groups[-1]["chapter"] != x["chapter"]:
            groups.append({"chapter": x["chapter"], "first": x["label"], "last": x["label"], "count": 0, "dims": {}})
        g = groups[-1]
        g["last"] = x["label"]
        g["count"] += 1
        for d in x["dims"]:
            g["dims"][d] = g["dims"].get(d, 0) + 1
    for g in groups:
        g["main_dimensions"] = [d for d, _ in sorted(g.pop("dims").items(), key=lambda t: -t[1])[:3]]
    return groups


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("jp")
    ap.add_argument("cn")
    ap.add_argument("-o", "--output", default="-")
    ap.add_argument("--md", help="human/agent-readable candidate table (Markdown)")
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--threshold", type=float, default=0.20, help="below this = 'no clear counterpart'")
    ap.add_argument("--chapter-jp")
    ap.add_argument("--chapter-cn")
    ap.add_argument("--approach", default="functional", choices=sorted(WEIGHTS))
    args = ap.parse_args()
    global W
    W = WEIGHTS[args.approach]

    jp, cn = load_law(args.jp), load_law(args.cn)
    if jp.get("jurisdiction") != "JP" or cn.get("jurisdiction") != "CN":
        sys.exit("1つ目に JP、2つ目に CN の jcl-law ファイルを指定してください(normalize.py 済みのもの)")
    dims, terms = load_refs()
    J = profile(jp, "ja", dims, terms, args.chapter_jp)
    C = profile(cn, "zh", dims, terms, args.chapter_cn)
    if not J or not C:
        sys.exit("比較対象の条文が 0 件です(--chapter 指定を確認)")
    vectorize(J, C)
    matrix = {(j["id"], c["id"]): score(j, c) for j in J for c in C}

    def top_for(side, others, key):
        res = []
        for x in side:
            ranked = sorted(others, key=lambda o: -matrix[key(x, o)][0])[: args.top]
            res.append((x, [(o, matrix[key(x, o)]) for o in ranked]))
        return res

    jp_top = top_for(J, C, lambda x, o: (x["id"], o["id"]))
    cn_top = top_for(C, J, lambda x, o: (o["id"], x["id"]))
    best_cn = {x["id"]: (cands[0][0]["id"] if cands else None) for x, cands in jp_top}
    best_jp = {x["id"]: (cands[0][0]["id"] if cands else None) for x, cands in cn_top}

    def cand(o, s, x=None):
        sc, d, k, b = s
        shared_d = sorted(o["dims"] & x["dims"]) if x else []
        shared_c = sorted(o["concepts"] & x["concepts"]) if x else []
        return {"id": o["id"], "label": o["label"], "score": sc,
                "detail": {"dimension": round(d, 3), "concept": round(k, 3), "lexical": round(b, 3)},
                "shared_dimensions": shared_d, "shared_concepts": shared_c, "excerpt": o["excerpt"]}

    out = {
        "schema": "jcl-alignment-candidates/0.1",
        "jp": {"file": args.jp, "title": jp["law"]["title"], "articles": len(J)},
        "cn": {"file": args.cn, "title": cn["law"]["title"], "articles": len(C)},
        "approach": args.approach,
        "method": "dimension {} + concept {} + lexical(TF-IDF) {} + position {}。候補であり確定ではない".format(*W),
        "mutual_best": [], "jp_to_cn": [], "cn_to_jp": [], "dimension_coverage": [],
    }
    for x, cands in jp_top:
        top = cands[0][1][0] if cands else 0
        out["jp_to_cn"].append({"id": x["id"], "label": x["label"], "caption": x["caption"], "chapter": x["chapter"],
                                "dimensions": sorted(x["dims"]), "excerpt": x["excerpt"],
                                "no_clear_counterpart": top < args.threshold,
                                "candidates": [cand(o, s, x) for o, s in cands]})
        b = best_cn[x["id"]]
        if b and best_jp.get(b) == x["id"] and top >= args.threshold:
            out["mutual_best"].append({"jp": x["id"], "jp_label": x["label"], "cn": b,
                                       "cn_label": next(c["label"] for c in C if c["id"] == b), "score": top})
    for x, cands in cn_top:
        top = cands[0][1][0] if cands else 0
        out["cn_to_jp"].append({"id": x["id"], "label": x["label"], "chapter": x["chapter"],
                                "dimensions": sorted(x["dims"]), "excerpt": x["excerpt"],
                                "no_clear_counterpart": top < args.threshold,
                                "candidates": [cand(o, s, x) for o, s in cands]})
    for d in dims:
        ja = [x["label"] for x in J if d["id"] in x["dims"]]
        zh = [x["label"] for x in C if d["id"] in x["dims"]]
        if ja or zh:
            out["dimension_coverage"].append({"dimension": d["id"], "ja_label": d["ja_label"], "jp": ja, "cn": zh,
                                              "one_side_only": not (ja and zh)})
    if args.approach == "structural":
        out["structure_outline"] = {"JP": outline(J), "CN": outline(C)}
    dump_json(out, args.output)

    if args.md:
        L = [f"# 対応候補: {jp['law']['title']} × {cn['law']['title']}(アプローチ: {args.approach})", "",
             "スコアは候補の並べ替え用。必ず両条文を読んで確定すること。", "",
             "## 相互に最上位の組(強い候補)", "", "| 日本 | 中国 | スコア |", "|---|---|---|"]
        L += [f"| {m['jp_label']} | {m['cn_label']} | {m['score']:.2f} |" for m in out["mutual_best"]]
        L += ["", "## 観点別の条文分布", "", "| 観点 | 日本 | 中国 |", "|---|---|---|"]
        for d in out["dimension_coverage"]:
            flag = " ⚠片方のみ" if d["one_side_only"] else ""
            L.append(f"| {d['ja_label']}{flag} | {'、'.join(d['jp'][:12])} | {'、'.join(d['cn'][:12])} |")
        if "structure_outline" in out:
            L += ["", "## 構成の対照(構造比較用)", ""]
            for side, name in (("JP", "日本"), ("CN", "中国")):
                L += [f"### {name}", "", "| 編・章・節 | 条 | 条数 | 主な観点 |", "|---|---|---|---|"]
                L += [f"| {g['chapter'] or '(章なし)'} | {g['first']}〜{g['last']} | {g['count']} | {'、'.join(g['main_dimensions'])} |"
                      for g in out["structure_outline"][side]]
                L.append("")
        L += ["", "## 日本の各条 → 中国の候補", ""]
        for r in out["jp_to_cn"]:
            mark = " (明確な対応なし?)" if r["no_clear_counterpart"] else ""
            L.append(f"- **{r['label']}** {r['caption'] or ''}{mark}: " +
                     "; ".join(f"{c['label']}({c['score']:.2f})" for c in r["candidates"]))
        L += ["", "## 中国の各条 → 日本の候補", ""]
        for r in out["cn_to_jp"]:
            mark = " (明確な対応なし?)" if r["no_clear_counterpart"] else ""
            L.append(f"- **{r['label']}**{mark}: " + "; ".join(f"{c['label']}({c['score']:.2f})" for c in r["candidates"]))
        Path(args.md).write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"[info] JP {len(J)} 条 × CN {len(C)} 条, mutual-best {len(out['mutual_best'])} 組", file=sys.stderr)


if __name__ == "__main__":
    main()
