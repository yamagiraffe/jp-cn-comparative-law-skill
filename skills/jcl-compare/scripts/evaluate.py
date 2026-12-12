#!/usr/bin/env python3
"""Evaluate article-alignment candidates against gold alignment sets.

Gold sets (references/gold/*.json) list, for each JP article, the CN articles that
serve the same function (several allowed, [] = none). jcl-gold/0.1: one law per side,
keys and values are article numbers. jcl-gold/0.2: law sets ("jp" / "cn" are lists of
files), keys and values are article ids, and "map" is a law map as flow B (bundle.py)
would use it. Rankings compare every JP article with every CN article, as flow A
(align.py) does; the map is used to measure how often it would have cut off the right
answer ("pool recall": the share of JP articles with a counterpart whose correct CN
article is inside the map's candidate pool), and for the "narrowed by the map" rows.

What it does
  1. With --embeddings-dir (caches from embed.py): scores every JP x CN pair with
     the align.py features -- lexical (kanji bigram TF-IDF), position, the form
     score (their mix), semantic (multilingual embedding cosine) and the
     align.py ranking (1-s) z(form) + s z(semantic) for several s.
     Without it, only lexical / position / form are scored.
  2. --candidates GOLD.json CANDIDATES.json (repeatable) scores a finished
     candidates file instead: the output of align.py, or of bundle.py merge
     (tier 2/3: sub-agents or the agent itself reading the articles).
  3. Reports, on JP articles that have a counterpart:
       P@1 (top candidate is correct), R@3 / R@10 (a correct one is in the top k),
       MRR (mean reciprocal rank of the first correct candidate; 0 if not listed),
       the median rank at which ALL correct CN articles have been listed (how far to read),
     and for the decision "is there a counterpart at all" the accuracy of
     a threshold on the best semantic cosine (or of the file's flags).

Usage:
  evaluate.py [GOLD.json ...] [--embeddings-dir DIR] [--model NAME] [--md report.md]
  evaluate.py --candidates GOLD.json CAND.json [--candidates ...] [--md report.md]
  evaluate.py --agreement RUN1.json RUN2.json [...]      # comparison JSONs of repeated agent runs
  evaluate.py --comparison GOLD.json COMPARISON.json     # the agent's pairs against a gold table
Defaults to every file in references/gold/.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import align  # noqa: E402
from jcl_common import load_json, load_law, plan_pools  # noqa: E402

SKILL = Path(__file__).resolve().parent.parent
SEM_WEIGHTS = (0.5, 0.7, 0.85, 1.0)
from embed import DEFAULT_MODEL  # noqa: E402


def num(pid: str) -> str:
    return pid.rsplit(":art", 1)[-1]


# ------------------------------------------------------------------ data
def is_set(g) -> bool:
    return isinstance(g.get("jp"), list)


def build(gold_path: Path, emb_dir=None, model=DEFAULT_MODEL, exclude=True):
    """One row per JP article with a gold entry: {"gold": set, "cands": [(cn key, {feature: value})]}.
    Keys are article numbers (jcl-gold/0.1) or article ids (0.2, law sets)."""
    g = load_json(gold_path)
    base = gold_path.parent
    files = {k: (g[k] if is_set(g) else [g[k]]) for k in ("jp", "cn")}
    jlaws = [load_law(base / f) for f in files["jp"]]
    claws = [load_law(base / f) for f in files["cn"]]
    rules = load_json(align.EXCLUDE_RULES)["rules"] if exclude else []

    def arts(lw, side, chapter=None):  # the articles align.py would rank (same exclusion rules)
        a = [x for x in lw.get("articles") or [] if not x.get("deleted") and align.in_chapter(x, chapter)]
        return align.split_excluded(a, side, rules)[0]
    J = [x for lw in jlaws for x in align.profile(lw, arts=arts(lw, "JP"))]
    C = [x for lw in claws for x in align.profile(lw, arts=arts(lw, "CN", g.get("cn_chapter")))]
    align.vectorize(J, C)
    key = (lambda i: i) if is_set(g) else num
    if is_set(g) and g.get("map"):
        arts = {a["id"]: a for lw in jlaws + claws for a in lw.get("articles") or []}
        pools, _ = plan_pools(jlaws, claws, [arts[x["id"]] for x in J], [arts[x["id"]] for x in C],
                              g["map"].get("groups"))
    else:
        pools = None
    sem = None
    if emb_dir:
        import embed
        f = lambda law_rel: Path(emb_dir) / f"{Path(law_rel).stem}.{embed.slug(model)}.emb.json"  # noqa: E731
        ej = align.load_embeddings_many([f(x) for x in files["jp"]], jlaws, [x["id"] for x in J])
        ec = align.load_embeddings_many([f(x) for x in files["cn"]], claws, [x["id"] for x in C])
        sem = lambda a, b: align.semantic(ej, ec, a, b)  # noqa: E731
        cj, cc = align.chapter_vectors(J, ej["vec"]), align.chapter_vectors(C, ec["vec"])
    rows = []
    for j in J:
        jn = key(j["id"])
        if jn not in g["gold"]:
            continue
        feats = []
        for c in C:
            form, lex = align.form_score(j, c)
            feats.append((key(c["id"]), {"lexical": lex, "position": 1 - abs(j["pos"] - c["pos"]), "form": form,
                                         "in_pool": pools is None or c["id"] in pools[j["id"]]}))
        if sem:
            sv = [sem(j["id"], c["id"]) for c in C]
            zf = align.zscores([x["form"] for _, x in feats])
            zs = align.zscores(sv)
            zc = align.zscores([align.chapter_sim(cj, cc, j["id"], c["id"]) for c in C])
            for (_, x), s_, a, b, d in zip(feats, sv, zf, zs, zc):
                x["semantic"] = s_
                for w in SEM_WEIGHTS:
                    x[f"mix{w}"] = (1 - w) * a + w * b
                x["mix_chap"] = x["mix0.85"] + align.CHAPTER_WEIGHT * d  # align.py's default ranking
            if pools is not None:  # the same ranking computed inside the map's pool only (flow B's narrowing)
                inp = [(x, s_) for (_, x), s_ in zip(feats, sv) if x["in_pool"]]
                zf = align.zscores([x["form"] for x, _ in inp])
                zs = align.zscores([s_ for _, s_ in inp])
                for (x, _), a, b in zip(inp, zf, zs):
                    x["pool_mix"] = (1 - 0.85) * a + 0.85 * b
        gold = set(g["gold"][jn])
        pool_hit = None if pools is None else any(cid in gold for cid, x in feats if x["in_pool"])
        rows.append({"jp": jn, "gold": gold, "cands": feats, "pool_hit": pool_hit})
    return rows, len(C)


def pool_recall(rows):
    """Share of JP articles with a counterpart whose correct CN article is inside the map's pool (None: no map)."""
    judged = [r for r in rows if r["gold"] and r.get("pool_hit") is not None]
    return sum(r["pool_hit"] for r in judged) / len(judged) if judged else None


def rows_from_candidates(gold_path: Path, cand_path: Path):
    """Rows whose candidates are already ranked in a jcl-alignment-candidates file (rank = list order)."""
    g, c = load_json(gold_path), load_json(cand_path)
    key = (lambda i: i) if is_set(g) else num
    by_jp = {key(r["id"]): r for r in c.get("jp_to_cn") or []}
    rows, missing = [], 0
    for jn, gold in g["gold"].items():
        r = by_jp.get(jn)
        if r is None:
            missing += 1
            r = {"candidates": [], "no_clear_counterpart": None}
        cands = r.get("candidates") or []
        rows.append({"jp": jn, "gold": set(gold), "flag": r.get("no_clear_counterpart"),
                     "cands": [(key(x["id"]), {"rank": -i}) for i, x in enumerate(cands)]})
    return rows, c, missing


# ------------------------------------------------------------------ metrics
def ranking_metrics(rows, scorer, keep=None):
    """keep: a predicate on a candidate's features; candidates it rejects are not ranked at all
    (e.g. outside the map's pool, which flow B never shows)."""
    p1 = r3 = r10 = mrr = 0.0
    n = 0
    alls = []  # rank at which every correct CN article has been listed
    for r in rows:
        if not r["gold"]:
            continue
        n += 1
        cands = [t for t in r["cands"] if keep is None or keep(t[1])]
        ranked = [cid for cid, x in sorted(cands, key=lambda t: -scorer(t[1]))]
        first = next((i for i, cid in enumerate(ranked) if cid in r["gold"]), None)
        pos = [i for i, cid in enumerate(ranked) if cid in r["gold"]]
        alls.append(max(pos) + 1 if len(pos) == len(r["gold"]) else float("inf"))
        if first is not None:
            p1 += first == 0
            r3 += first < 3
            r10 += first < 10
            mrr += 1 / (first + 1)
    n = n or 1
    alls.sort()
    med = alls[len(alls) // 2] if len(alls) % 2 else (alls[len(alls) // 2 - 1] + alls[len(alls) // 2]) / 2 if alls else None
    if med == float("inf"):
        med = None  # some correct article is never listed (always so for --candidates, which lists only the top few)
    return {"P@1": p1 / n, "R@3": r3 / n, "R@10": r10 / n, "MRR": mrr / n, "all_rank_median": med}


def paired(comp_path: Path) -> dict:
    """JP article id -> set of CN article ids it was paired with, over all pairs of a comparison JSON."""
    out = {}
    for pr in load_json(comp_path).get("pairs") or []:
        for j in pr.get("jp_articles") or []:
            out.setdefault(j, set()).update(pr.get("cn_articles") or [])
    return out


def jaccard(a: set, b: set) -> float:
    return len(a & b) / len(a | b) if a | b else 1.0


def agreement(paths):
    """How much several runs of the agent agree: per JP article paired in any run, the mean Jaccard of
    the CN sets over every pair of runs (an article missing from a run counts as an empty set)."""
    if len(paths) < 2:
        raise ValueError("agreement needs at least two runs")
    runs = [paired(Path(p)) for p in paths]
    jps = sorted(set().union(*runs))
    per = {j: sum(jaccard(a.get(j, set()), b.get(j, set())) for i, a in enumerate(runs) for b in runs[i + 1:])
           / (len(runs) * (len(runs) - 1) / 2) for j in jps}
    return {"runs": [str(p) for p in paths], "paired_per_run": [len(r) for r in runs],
            "paired_in_all": sum(all(j in r for r in runs) for j in jps), "paired_in_any": len(jps),
            "mean_jaccard": sum(per.values()) / len(per) if per else None,
            "per_article": dict(sorted(per.items(), key=lambda t: t[1]))}


def comparison_vs_gold(gold_path: Path, comp_path: Path) -> dict:
    """The agent's pairs (not a ranking) against a gold table, on JP articles the gold gives a counterpart."""
    g = load_json(gold_path)
    key = (lambda i: i) if is_set(g) else num
    got = {key(j): {key(c) for c in cs} for j, cs in paired(comp_path).items()}
    rows = [(j, set(cs), got.get(j, set())) for j, cs in g["gold"].items() if cs]
    n = len(rows) or 1
    return {"gold_articles": len(rows), "paired": sum(bool(b) for _, _, b in rows) / n,
            "overlap": sum(bool(a & b) for _, a, b in rows) / n,
            "mean_jaccard": sum(jaccard(a, b) for _, a, b in rows) / n,
            "missed": [j for j, a, b in rows if not a & b]}


def null_accuracy(rows, threshold, key="semantic"):
    """Accuracy of 'has a counterpart' = best `key` >= threshold."""
    ok = sum((max(x[key] for _, x in r["cands"]) >= threshold) == bool(r["gold"]) for r in rows)
    return ok / len(rows)


def best_threshold(rowsets, key="semantic"):
    tops = sorted({round(max(x[key] for _, x in r["cands"]), 3) for rows in rowsets for r in rows})
    allrows = [r for rows in rowsets for r in rows]
    return max(tops, key=lambda t: (null_accuracy(allrows, t, key), -abs(t - 0.62)))


def flag_accuracy(rows):
    judged = [r for r in rows if r.get("flag") is not None]
    if not judged:
        return None
    return sum(bool(r["flag"]) == (not r["gold"]) for r in judged) / len(judged)


def majority(rows):
    has = sum(1 for r in rows if r["gold"])
    return max(has, len(rows) - has) / len(rows)


# ------------------------------------------------------------------ main
def table(title, res):
    L = [f"## {title}", "", "| 手法 | P@1 | R@3 | R@10 | MRR | 正解をすべて拾う順位(中央値) |", "|---|---|---|---|---|---|"]
    L += [f"| {k} | {m['P@1']:.2f} | {m['R@3']:.2f} | {m['R@10']:.2f} | {m['MRR']:.2f} | {'—(拾いきれない)' if m['all_rank_median'] is None else format(m['all_rank_median'], 'g')} |"
          for k, m in res.items()]
    return L + [""]


def write_md(path, L):
    mark = "<!-- 以下は手で書いた節(evaluate.py は上書きしない) -->"
    old = Path(path).read_text(encoding="utf-8") if Path(path).exists() else ""
    tail = old[old.index(mark):] if mark in old else mark + "\n"
    Path(path).write_text("\n".join(L) + "\n" + tail, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("gold", nargs="*")
    ap.add_argument("--md")
    ap.add_argument("--embeddings-dir")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--agreement", nargs="+", metavar="COMPARISON",
                    help="同じ問いでエージェントを複数回走らせた比較 JSON の組の一致度(Jaccard)")
    ap.add_argument("--comparison", nargs=2, action="append", metavar=("GOLD", "COMPARISON"),
                    help="比較 JSON の組(エージェントの判断)を正解表と照らす")
    ap.add_argument("--no-exclude", action="store_true", help="align.py --no-exclude と同じく、除外の規則を当てない")
    ap.add_argument("--candidates", nargs=2, action="append", metavar=("GOLD", "CANDIDATES"))
    args = ap.parse_args()
    out = {"evaluated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "results": {}}
    L = ["# 対応候補の評価", ""]

    if args.agreement or args.comparison:
        if args.agreement:
            if len(args.agreement) < 2:
                ap.error("--agreement には比較 JSON を2つ以上")
            a = agreement(args.agreement)
            out["agreement"] = a
            low = [f"{k.rsplit(':', 1)[-1]}({v:.2f})" for k, v in a["per_article"].items() if v < 1][:15]
            L += ["## 複数回の実行の一致度", "",
                  f"実行 {len(a['runs'])} 回。組にした日本の条: 各回 {a['paired_per_run']}、すべての回 {a['paired_in_all']}、"
                  f"いずれかの回 {a['paired_in_any']}。",
                  "条ごとの中国側の条の集合の Jaccard(回の組ごとの平均)の平均: "
                  + ("—(どの回も組がない)" if a["mean_jaccard"] is None else f"{a['mean_jaccard']:.2f}"), "",
                  "一致しなかった条(低い順): " + ("、".join(low) or "なし"), ""]
        for gp, cp in args.comparison or []:
            m = comparison_vs_gold(Path(gp), Path(cp))
            out["results"][f"{Path(gp).stem} <- {Path(cp).name}"] = m
            L += [f"## {Path(gp).stem} × {Path(cp).name}(エージェントの組)", "",
                  f"正解のある日本の条 {m['gold_articles']}: 組にした {m['paired']:.2f}、正解と重なる {m['overlap']:.2f}、"
                  f"集合の Jaccard の平均 {m['mean_jaccard']:.2f}", "",
                  "正解と重ならなかった条: " + ("、".join(m["missed"]) or "なし"), ""]
    elif args.candidates:
        L += ["指標は「対応のある日本の条」について、P@1 = 最上位の候補が正解、R@k = 上位k件に正解あり、"
              "MRR = 最初の正解の順位の逆数の平均。候補ファイルに載った件数までしか数えない。", "",
              "| 正解表 | 候補ファイル | 方式 | P@1 | R@3 | R@10 | MRR | 対応なしの判定の正解率 | 多数派を答えた場合 |",
              "|---|---|---|---|---|---|---|---|---|"]
        for gp, cp in args.candidates:
            rows, c, missing = rows_from_candidates(Path(gp), Path(cp))
            m = ranking_metrics(rows, lambda x: x["rank"])
            listed = max((len(r["cands"]) for r in rows), default=0)
            fa = flag_accuracy(rows)
            out["results"][f"{Path(gp).stem} <- {Path(cp).name}"] = {**m, "flag_accuracy": fa, "missing": missing,
                                                                    "mode": c.get("mode")}
            r10 = f"{m['R@10']:.2f}" if listed >= 10 else f"—(候補 {listed} 件まで)"
            L.append(f"| {Path(gp).stem} | {Path(cp).name} | {c.get('mode') or '?'} | {m['P@1']:.2f} | {m['R@3']:.2f} | "
                     f"{r10} | {m['MRR']:.2f} | {'—' if fa is None else f'{fa:.2f}'} | {majority(rows):.2f} |")
            if missing:
                print(f"[warn] {cp}: 正解表の {missing} 条が候補ファイルにありません(不正解として数えた)", file=sys.stderr)
        L.append("")
    else:
        paths = [Path(p) for p in args.gold] or sorted((SKILL / "references" / "gold").glob("*.json"))
        sets = {}
        for p in paths:
            rows, ncn = build(p, args.embeddings_dir, args.model, exclude=not args.no_exclude)
            sets[p.stem] = rows
            print(f"[info] {p.stem}: JP {len(rows)} 条 (対応あり {sum(1 for r in rows if r['gold'])}) × CN {ncn} 条",
                  file=sys.stderr)
        L += [f"正解表: {', '.join(sets)}(作成者はエージェント、専門家レビュー前)", ""]
        if args.embeddings_dir:
            L += [f"埋め込みモデル: {args.model}。「形 + 意味(s)」は align.py --embeddings と同じく、各条の候補ごとに"
                  "標準化した (1-s)×形の近さ + s×意味の類似。形の近さ = 漢字の類似(機能的比較の既定。位置は入れない)。", ""]
        L += ["指標は「対応のある日本の条」について、P@1 = 最上位の候補が正解、R@k = 上位k件に正解あり、"
              "MRR = 最初の正解の順位の逆数の平均。", ""]
        for name, rows in sets.items():
            res = {f"単一特徴: {f}": ranking_metrics(rows, lambda x, f=f: x[f]) for f in ("lexical", "position")}
            res["形の近さ(埋め込みなしの align.py)"] = ranking_metrics(rows, lambda x: x["form"])
            if pool_recall(rows) is not None:
                res["形の近さ、map で絞った場合"] = ranking_metrics(rows, lambda x: x["form"], keep=lambda x: x["in_pool"])
            if args.embeddings_dir:
                res["単一特徴: semantic(埋め込み)"] = ranking_metrics(rows, lambda x: x["semantic"])
                for w in SEM_WEIGHTS[:-1]:
                    res[f"形 + 意味(s={w})"] = ranking_metrics(rows, lambda x, w=w: x[f"mix{w}"])
                res[f"形 + 意味(s=0.85) + 章(w={align.CHAPTER_WEIGHT})、align.py の既定"] = ranking_metrics(
                    rows, lambda x: x["mix_chap"])
                if pool_recall(rows) is not None:
                    res["形 + 意味(s=0.85)、map で絞った場合"] = ranking_metrics(
                        rows, lambda x: x["pool_mix"], keep=lambda x: x["in_pool"])
            out["results"][name] = res
            L += table(name, res)
            pr = pool_recall(rows)
            if pr is not None:
                out["results"][name]["pool_recall"] = pr
                L += [f"map のプール再現率(正解の中国の条が map の候補プールに入っていた割合): {pr:.2f}"
                      "。系統B(モデルの判定)はこの範囲の外を拾い直し(bundle.py rescue)でしか探さない", ""]
        if args.embeddings_dir:
            t = best_threshold(list(sets.values()))
            out["null_threshold"] = t
            L += ["## 「対応なし」の判定(最上位の意味の類似が閾値未満なら対応なし)", "",
                  f"閾値 {t:.3f}(全正解表で最もよく当たる値。同じデータで選んだので楽観的)", "",
                  "| 正解表 | 正解率 | 多数派を答えた場合 |", "|---|---|---|"]
            L += [f"| {n} | {null_accuracy(r, t):.2f} | {majority(r):.2f} |" for n, r in sets.items()] + [""]
    print(json.dumps(out, ensure_ascii=False, indent=1))
    if args.md:
        write_md(args.md, L)
    for line in L:
        print(line, file=sys.stderr)


if __name__ == "__main__":
    main()
