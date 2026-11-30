#!/usr/bin/env python3
"""Rank article-alignment CANDIDATES between a JP and a CN jcl-law file (tier 1: embeddings).

This script never decides the final correspondence. It ranks candidates so the
agent can read the right articles; the agent confirms or rejects each pair in
the comparison JSON (see references/workflow.md, step 3).

No hand-made dictionaries are used, so it does not depend on the field of law.
With --embeddings (vectors from embed.py), candidates are ranked by

      (1 - s) * z(form) + s * z(semantic),   s = --semantic-weight (default 0.85)

  semantic = cosine of the two articles in a multilingual embedding space
  form     = kanji bigram TF-IDF cosine (simplified -> Japanese mapping;
             chapter titles included); textual: 0.7 * that + 0.3 * relative position
  z()      = standardized over each article's candidates

"No clear counterpart" is flagged when the best semantic cosine is below
--sem-threshold. It is a weak hint (barely better than always answering the
majority class in our evaluation): read the article before concluding anything. Weights and threshold come from evaluate.py (references/evaluation.md).

Without --embeddings only the form score is available. It measures shared
characters and position, not function, so it is NOT enough to find
correspondences: use bundle.py (tier 2: lightweight sub-agents, tier 3: the agent
itself) for that. Without embeddings this script is meant for the textual and
structural approaches, and no "no clear counterpart" flag is produced.

Law sets (one-to-many, many-to-many): give every law of both sides; the side of
each file is read from its jurisdiction, and --embeddings takes the embed.py cache
of every law (article ids carry the law id, so the caches are simply merged).
--map (the map.json of bundle.py, laws named by id or title) restricts each JP
article's candidates to the CN articles its group allows, which is faster and
keeps candidates inside the right law or chapter.

Usage:
  align.py LAW.json ... [-o candidates.json] [--md candidates.md] [--top 3]
           [--approach functional|textual|structural]
           [--chapter-jp 総則] [--chapter-cn 总则]   # restrict to chapters/parts (may name a law: 大気汚染防止法:第二章)
           [--map map.json]
           [--embeddings EMB.json ...] [--semantic-weight 0.85] [--sem-threshold T]   # T: per model (e5-large 0.87, MiniLM 0.62)
"""
from __future__ import annotations

import argparse
import math
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jcl_common import (dump_json, law_id, law_title, load_json, load_law, load_sides, norm_text,  # noqa: E402
                        path_matches, plan_pools, select_articles, short_title)
from kanji_map import to_common  # noqa: E402

CJK = re.compile(r"[一-鿿]")
SCHEMA = "jcl-alignment-candidates/0.1"

FORM_WEIGHTS = {  # lexical, position
    "functional": (1.0, 0.0),
    "structural": (1.0, 0.0),
    "textual": (0.7, 0.3),
}
SEMANTIC_WEIGHT = 0.85
# "no clear counterpart" threshold on the best semantic cosine. It depends on the model: E5 cosines sit
# in a narrow, high band. Values from evaluate.py (references/evaluation.md).
SEM_THRESHOLDS = {"multilingual-e5-large": 0.87, "paraphrase-multilingual-mpnet-base-v2": 0.65,
                  "paraphrase-multilingual-MiniLM-L12-v2": 0.62}
SEM_THRESHOLD = 0.62  # unknown models


def sem_threshold(model) -> float:
    name = str(model or "").split("/")[-1]
    if name in SEM_THRESHOLDS:
        return SEM_THRESHOLDS[name]
    return SEM_THRESHOLDS["multilingual-e5-large"] if "e5" in name.lower() else SEM_THRESHOLD


def bigrams(text: str) -> Counter:
    t = "".join(c for c in to_common(norm_text(text)) if CJK.match(c))
    return Counter(t[i:i + 2] for i in range(len(t) - 1))


def idf_table(docs) -> dict:
    df = Counter()
    for d in docs:
        df.update(set(d))
    n = len(docs)
    return {k: math.log((n + 1) / (v + 1)) + 1 for k, v in df.items()}


def wvec(features: Counter, idf) -> dict:
    v = {k: (1 + math.log(c)) * idf.get(k, 1.0) for k, c in features.items()}
    norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
    return {k: x / norm for k, x in v.items()}


def cos(a: dict, b: dict) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b.get(k, 0.0) for k, x in a.items())


def in_chapter(a, needle):
    return path_matches(a, needle)


def chapter_of(a) -> str:
    return " / ".join(p.get("title_plain") or p.get("title") or "" for p in a.get("path") or [])


def profile(law, chapter=None, arts=None):
    """`arts`: the articles to profile (default: the law's articles in `chapter`). Position is relative within the law."""
    if arts is None:
        arts = [a for a in law.get("articles") or [] if not a.get("deleted") and in_chapter(a, chapter)]
    n = max(len(arts) - 1, 1)
    out = []
    for i, a in enumerate(arts):
        ctx = " ".join([a.get("caption") or ""] + [p.get("title") or "" for p in a.get("path") or []])
        body = a.get("text") or ""
        out.append({
            "id": a["id"], "label": a.get("label") or a["num"], "caption": a.get("caption"),
            "chapter": chapter_of(a), "pos": i / n,
            "bigrams": bigrams(body + " " + ctx + " " + ctx), "excerpt": re.sub(r"\s+", " ", body)[:90],
        })
    return out


def vectorize(J, C):
    idf = idf_table([x["bigrams"] for x in J + C])
    for x in J + C:
        x["vb"] = wvec(x["bigrams"], idf)


def form_score(j, c, weights=FORM_WEIGHTS["functional"]):
    """(form score, lexical cosine)."""
    b = cos(j["vb"], c["vb"])
    p = 1 - abs(j["pos"] - c["pos"])
    wb, wp = weights
    return round(wb * b + wp * p, 4), b


def load_embeddings(path, law, ids):
    """id -> unit vector from an embed.py cache; warns when the cache is stale or incomplete."""
    e = load_json(path)
    if e.get("schema") != "jcl-embeddings/0.1":
        sys.exit(f"{path}: jcl-embeddings/0.1 ではありません(embed.py で作る)")
    if (e.get("law") or {}).get("jurisdiction") not in (None, law.get("jurisdiction")):
        sys.exit(f"{path}: 法域が {law.get('jurisdiction')} ではありません")
    cs = (e.get("law") or {}).get("content_sha256")
    if cs and law.get("content_sha256") and cs != law.get("content_sha256"):
        print(f"[warn] {path}: 法令データが埋め込み作成後に変わっています。embed.py を再実行してください", file=sys.stderr)
    vec = {i: x["v"] for i, x in (e.get("vectors") or {}).items()}
    desc = {i: x["v"] for i, x in (e.get("desc_vectors") or {}).items()}
    missing = [i for i in ids if i not in vec]
    if missing:
        print(f"[warn] {path}: 埋め込みのない条が {len(missing)} 件(意味の類似は 0 として扱う)", file=sys.stderr)
    return {"model": e.get("model"), "vec": vec, "desc": desc}


def load_embeddings_many(paths, laws, ids):
    """Merge the embed.py caches of a law set (ids carry the law id, so they do not collide)."""
    by_sha = {lw.get("content_sha256"): lw for lw in laws if lw.get("content_sha256")}
    lids = {law_id(lw) for lw in laws}
    merged = {"model": None, "vec": {}, "desc": {}}
    for p in paths:
        e = load_json(p)
        if e.get("schema") != "jcl-embeddings/0.1":
            sys.exit(f"{p}: jcl-embeddings/0.1 ではありません(embed.py で作る)")
        vec = {i: x["v"] for i, x in (e.get("vectors") or {}).items()}
        if not any(i.split(":")[1] in lids for i in vec if i.count(":") >= 2):
            continue  # cache of a law that is not in this side's set
        if merged["model"] not in (None, e.get("model")):
            sys.exit(f"埋め込みモデルがそろっていません: {merged['model']} / {e.get('model')}")
        merged["model"] = e.get("model")
        cs = (e.get("law") or {}).get("content_sha256")
        if cs and by_sha and cs not in by_sha:
            print(f"[warn] {p}: 今の法令データより古い埋め込みなので使いません。embed.py を再実行してください", file=sys.stderr)
            continue
        merged["vec"].update(vec)
        merged["desc"].update({i: x["v"] for i, x in (e.get("desc_vectors") or {}).items()})
    missing = [i for i in ids if i not in merged["vec"]]
    if missing:
        print(f"[warn] 埋め込みのない条が {len(missing)} 件(意味の類似は 0 として扱う)。"
              "法令群のすべての法令について embed.py の出力を --embeddings に渡す", file=sys.stderr)
    return merged


def semantic(ej, ec, jid, cid):
    a, b = ej["vec"].get(jid), ec["vec"].get(cid)
    if a is None or b is None:
        return 0.0
    s = sum(x * y for x, y in zip(a, b))
    da, db = ej["desc"].get(jid), ec["desc"].get(cid)
    if da is not None and db is not None:  # experimental: neutral functional descriptions on both sides
        s = (s + sum(x * y for x, y in zip(da, db))) / 2
    return s


def zscores(xs):
    n = len(xs)
    m = sum(xs) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in xs) / n) or 1.0
    return [(x - m) / sd for x in xs]


def outline(profiles):
    """Group profiled articles by their path (chapter/section) for structural comparison."""
    groups = []
    for x in profiles:
        if not groups or groups[-1]["chapter"] != x["chapter"]:
            groups.append({"chapter": x["chapter"], "first": x["label"], "last": x["label"], "count": 0, "captions": []})
        g = groups[-1]
        g["last"] = x["label"]
        g["count"] += 1
        if x["caption"] and len(g["captions"]) < 5:
            g["captions"].append(x["caption"])
    return groups


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("laws", nargs="+", help="jcl-law files of both countries (side read from jurisdiction)")
    ap.add_argument("-o", "--output", default="-")
    ap.add_argument("--md", help="human/agent-readable candidate table (Markdown)")
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--chapter-jp")
    ap.add_argument("--chapter-cn")
    ap.add_argument("--approach", default="functional", choices=sorted(FORM_WEIGHTS))
    ap.add_argument("--embeddings", nargs="+", metavar="EMB", help="embed.py の出力(両国のすべての法令の分。順不同)")
    ap.add_argument("--map", help="bundle.py と同じ map.json。日本の各条の候補を、その組の中国の条に限る")
    ap.add_argument("--semantic-weight", type=float, default=SEMANTIC_WEIGHT)
    ap.add_argument("--sem-threshold", type=float, default=None,
                    help="最上位の意味の類似がこれ未満なら「明確な対応なし?」(埋め込みありのときだけ)")
    args = ap.parse_args()
    fw = FORM_WEIGHTS[args.approach]

    sides = load_sides(args.laws)
    jlaws, claws = [x for _, x in sides["JP"]], [x for _, x in sides["CN"]]
    multi = len(jlaws) > 1 or len(claws) > 1

    def side_profile(laws, chapter):
        out = []
        for lw in laws:
            arts = select_articles([lw], [chapter]) if chapter else None
            out += profile(lw, arts=arts) if arts is not None else profile(lw)
        if multi:  # show which law each article belongs to
            names = {law_id(lw): short_title(law_title(lw)) for lw in laws}
            for x in out:
                n = names.get(x["id"].split(":")[1], "")
                x["label"] = f"{n} {x['label']}"
                x["chapter"] = f"{n} / {x['chapter']}" if x["chapter"] else n
        return out

    J, C = side_profile(jlaws, args.chapter_jp), side_profile(claws, args.chapter_cn)
    if not J or not C:
        sys.exit("比較対象の条文が 0 件です(--chapter 指定を確認)")
    groups = (load_json(args.map).get("groups") or []) if args.map else []
    jarts = {a["id"]: a for lw in jlaws for a in lw.get("articles") or []}
    carts = {a["id"]: a for lw in claws for a in lw.get("articles") or []}
    pools, warns = plan_pools(jlaws, claws, [jarts[x["id"]] for x in J], [carts[x["id"]] for x in C], groups)
    for w in warns:
        print(f"[warn] {w}", file=sys.stderr)
    allowed = {(j, c) for j, cs in pools.items() for c in cs}
    vectorize(J, C)
    matrix = {(j["id"], c["id"]): form_score(j, c, fw) for j in J for c in C if (j["id"], c["id"]) in allowed}
    sem, model = {}, None
    if args.embeddings:
        ej = load_embeddings_many(args.embeddings, jlaws, [x["id"] for x in J])
        ec = load_embeddings_many(args.embeddings, claws, [x["id"] for x in C])
        if ej["model"] != ec["model"]:
            sys.exit(f"日本と中国で埋め込みモデルが違います(または片方の埋め込みがない): {ej['model']} / {ec['model']}")
        model = ej["model"]
        sem = {k: semantic(ej, ec, *k) for k in matrix}
    else:
        print("[warn] 埋め込みなし: 候補は漢字の重なり" + ("と位置" if fw[1] else "") + "だけで並べています。条文の機能による対応は測れないので、"
              "対応を探すには bundle.py(軽量モデルのサブエージェントかエージェント自身による判定)を使ってください",
              file=sys.stderr)
    if args.sem_threshold is None:
        args.sem_threshold = sem_threshold(model)
    s_w = args.semantic_weight

    def top_for(side, all_others, key):
        res = []
        for x in side:
            others = [o for o in all_others if key(x, o) in matrix]
            if not others:
                res.append((x, None, []))
                continue
            base = [matrix[key(x, o)][0] for o in others]
            if sem:
                sv = [sem[key(x, o)] for o in others]
                rank = [(1 - s_w) * a + s_w * b for a, b in zip(zscores(base), zscores(sv))]
            else:
                rank = base
            order = sorted(range(len(others)), key=lambda i: -rank[i])[: args.top]
            best_sem = max(sem[key(x, o)] for o in others) if sem else None
            res.append((x, best_sem, [(others[i], matrix[key(x, others[i])], round(rank[i], 4),
                                       sem.get(key(x, others[i]))) for i in order]))
        return res

    jp_top = top_for(J, C, lambda x, o: (x["id"], o["id"]))
    cn_top = top_for(C, J, lambda x, o: (o["id"], x["id"]))
    best_cn = {x["id"]: (cands[0][0]["id"] if cands else None) for x, _, cands in jp_top}
    best_jp = {x["id"]: (cands[0][0]["id"] if cands else None) for x, _, cands in cn_top}

    def cand(o, s, rank=None, sm=None):
        sc, b = s
        detail = {"lexical": round(b, 3)}
        if sm is not None:
            detail["semantic"] = round(sm, 3)
        r = {"id": o["id"], "label": o["label"], "score": sc, "detail": detail, "excerpt": o["excerpt"]}
        if sem:
            r["rank_score"] = rank
        return r

    def no_cp(best_sem):
        return None if best_sem is None else best_sem < args.sem_threshold

    mode = "embedding" if sem else "form_only"
    out = {
        "schema": SCHEMA,
        "jp": {"file": sides["JP"][0][0], "files": [f for f, _ in sides["JP"]],
               "title": " + ".join(law_title(x) for x in jlaws), "articles": len(J)},
        "cn": {"file": sides["CN"][0][0], "files": [f for f, _ in sides["CN"]],
               "title": " + ".join(law_title(x) for x in claws), "articles": len(C)},
        "map": groups or None,
        "approach": args.approach,
        "mode": mode,
        "method": ("並べ替えは (1-{s})×z(形の近さ) + {s}×z(意味の類似 semantic、{m})。形の近さ = 漢字 {wb} + 位置 {wp}。"
                   "候補であり確定ではない".format(s=s_w, m=model, wb=fw[0], wp=fw[1]) if sem else
                   "形の近さ(漢字 {} + 位置 {})だけで並べた。機能による対応は測っていない。候補であり確定ではない".format(*fw)),
        "embedding_model": model,
        "mutual_best": [], "jp_to_cn": [], "cn_to_jp": [],
    }
    for x, bs, cands in jp_top:
        out["jp_to_cn"].append({"id": x["id"], "label": x["label"], "caption": x["caption"], "chapter": x["chapter"],
                                "excerpt": x["excerpt"], "no_clear_counterpart": no_cp(bs),
                                "candidates": [cand(o, s, r, m) for o, s, r, m in cands]})
        b = best_cn[x["id"]]
        if sem and b and best_jp.get(b) == x["id"] and not no_cp(bs):
            out["mutual_best"].append({"jp": x["id"], "jp_label": x["label"], "cn": b,
                                       "cn_label": next(c["label"] for c in C if c["id"] == b),
                                       "semantic": round(sem[(x["id"], b)], 3)})
    for x, bs, cands in cn_top:
        if not cands and groups:
            continue  # outside every group of the map: not compared at all
        out["cn_to_jp"].append({"id": x["id"], "label": x["label"], "chapter": x["chapter"],
                                "excerpt": x["excerpt"], "no_clear_counterpart": no_cp(bs),
                                "candidates": [cand(o, s, r, m) for o, s, r, m in cands]})
    if args.approach == "structural":
        out["structure_outline"] = {"JP": outline(J), "CN": outline(C)}
    dump_json(out, args.output)

    def cfmt(c):
        sm = c["detail"].get("semantic")
        return f"{c['label']}(" + (f"意味 {sm:.2f}, " if sm is not None else "") + f"形 {c['score']:.2f})"

    if args.md:
        L = [f"# 対応候補: {out['jp']['title']} × {out['cn']['title']}(アプローチ: {args.approach})", "",
             "スコアは候補の並べ替え用。必ず両条文を読んで確定すること。"
             + (f"並びは埋め込み({model})による意味の類似を主にしている。" if sem else
                "**埋め込みなし: 漢字の重なり" + ("と位置" if fw[1] else "") + "だけの並び。機能による対応は測っていない。**"), ""]
        if sem:
            L += ["## 相互に最上位の組(強い候補)", "", "| 日本 | 中国 | 意味の類似 |", "|---|---|---|"]
            L += [f"| {m['jp_label']} | {m['cn_label']} | {m['semantic']:.2f} |" for m in out["mutual_best"]]
        if "structure_outline" in out:
            L += ["", "## 構成の対照(構造比較用)", ""]
            for side, name in (("JP", "日本"), ("CN", "中国")):
                L += [f"### {name}", "", "| 編・章・節 | 条 | 条数 | 見出しの例 |", "|---|---|---|---|"]
                L += [f"| {g['chapter'] or '(章なし)'} | {g['first']}〜{g['last']} | {g['count']} | {'、'.join(g['captions'])} |"
                      for g in out["structure_outline"][side]]
                L.append("")
        L += ["", "## 日本の各条 → 中国の候補", ""]
        for r in out["jp_to_cn"]:
            mark = " (明確な対応なし?)" if r["no_clear_counterpart"] else ""
            L.append(f"- **{r['label']}** {r['caption'] or ''}{mark}: " + "; ".join(cfmt(c) for c in r["candidates"]))
        L += ["", "## 中国の各条 → 日本の候補", ""]
        for r in out["cn_to_jp"]:
            mark = " (明確な対応なし?)" if r["no_clear_counterpart"] else ""
            L.append(f"- **{r['label']}**{mark}: " + "; ".join(cfmt(c) for c in r["candidates"]))
        Path(args.md).write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"[info] JP {len(J)} 条 × CN {len(C)} 条, mode {mode}, mutual-best {len(out['mutual_best'])} 組", file=sys.stderr)


if __name__ == "__main__":
    main()
