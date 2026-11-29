#!/usr/bin/env python3
"""Evaluate and learn the article-alignment scorer against gold alignment sets.

Gold sets (references/gold/*.json, schema jcl-gold/0.1) list, for each JP article,
the CN articles that serve the same function (several allowed, [] = none).

What it does
  1. Builds the four align.py features for every JP x CN pair
     (dimension cosine, concept cosine (+ availability flag), kanji TF-IDF cosine, position).
  2. Scores pairs with
       - each single feature,
       - the hand-set weights of align.py,
       - logistic regression learned from the gold pairs (class-weighted,
         L2, plain gradient descent; standard library only).
  3. Reports ranking metrics on JP articles that have a counterpart:
       P@1 (top candidate is correct), R@3 / R@10 (a correct one is in the top k),
       MRR (mean reciprocal rank of the first correct candidate),
     and, for the decision "is there a counterpart at all", accuracy of a threshold.
  4. Validation without leakage:
       - cross-set: learn on one gold set, test on the other (both directions)
       - 5-fold by JP article within each set
  5. Compares independent top-1 choice with a global 1:1 assignment (Hungarian
     algorithm with a "no counterpart" option), measured as assignment accuracy.

  6. With --embeddings-dir (caches from embed.py), adds the semantic feature
     (multilingual embedding cosine) alone and mixed with the hand score as
     align.py does: (1-s) z(hand) + s z(semantic), for several s.

Usage:
  evaluate.py [GOLD.json ...] [--write-weights references/learned_weights.json] [--md report.md]
              [--embeddings-dir DIR] [--model NAME]
Defaults to every file in references/gold/.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import align  # noqa: E402
from jcl_common import load_json, load_law  # noqa: E402

SKILL = Path(__file__).resolve().parent.parent
FEATURES = ["dimension", "concept", "concept_available", "lexical", "position"]


# ------------------------------------------------------------------ data
SEM_WEIGHTS = (0.5, 0.7, 0.85)


def build(gold_path: Path, emb_dir=None, model=None):
    g = load_json(gold_path)
    base = gold_path.parent
    jp, cn = load_law(base / g["jp"]), load_law(base / g["cn"])
    dims, terms = align.load_refs()
    J = align.profile(jp, "ja", dims, terms, None)
    C = align.profile(cn, "zh", dims, terms, g.get("cn_chapter"))
    align.vectorize(J, C)
    num = lambda pid: pid.rsplit(":art", 1)[-1]  # noqa: E731
    gold = g["gold"]
    sem = None
    if emb_dir:
        import embed
        f = lambda law_rel: Path(emb_dir) / f"{Path(law_rel).stem}.{embed.slug(model)}.emb.json"  # noqa: E731
        ej = align.load_embeddings(f(g["jp"]), jp, [x["id"] for x in J])
        ec = align.load_embeddings(f(g["cn"]), cn, [x["id"] for x in C])
        sem = lambda a, b: align.semantic(ej, ec, a, b)  # noqa: E731
    rows = []  # one per JP article with a gold entry
    for j in J:
        jn = num(j["id"])
        if jn not in gold:
            continue
        feats = []
        for c in C:
            d, k, b = align.cos(j["vd"], c["vd"]), align.cos(j["vk"], c["vk"]), align.cos(j["vb"], c["vb"])
            avail = 1.0 if (j["concepts"] and c["concepts"]) else 0.0
            p = 1 - abs(j["pos"] - c["pos"])
            feats.append((num(c["id"]), [d, k * avail, avail, b, p]))
        if sem:  # extra columns after FEATURES: semantic cosine, then z-mixes (row-wise, as in align.py)
            sv = [sem(j["id"], c["id"]) for c in C]
            zh = align.zscores([hand(x) for _, x in feats])
            zs = align.zscores(sv)
            for (_, x), s_, a, b_ in zip(feats, sv, zh, zs):
                x.append(s_)
                x.extend((1 - w) * a + w * b_ for w in SEM_WEIGHTS)
        rows.append({"set": gold_path.stem, "jp": jn, "gold": set(gold[jn]), "cands": feats})
    return rows, len(C)


# ------------------------------------------------------------------ scorers
def hand(x):
    d, k, avail, b, p = x[:5]
    wd, wk = (0.35, 0.25) if avail else (0.60, 0.0)
    return wd * d + wk * k + 0.30 * b + 0.10 * p


def single(i):
    return lambda x: x[i]


def sigmoid(z):
    return 1 / (1 + math.exp(-max(-30, min(30, z))))


def train_logreg(rows, l2=0.01, lr=0.5, epochs=400, seed=0):
    X, Y = [], []
    for r in rows:
        for cid, x in r["cands"]:
            X.append(x)
            Y.append(1.0 if cid in r["gold"] else 0.0)
    pos = sum(Y) or 1.0
    neg = len(Y) - pos
    wpos, wneg = len(Y) / (2 * pos), len(Y) / (2 * neg)  # balance classes
    n = len(FEATURES)
    w, b = [0.0] * n, 0.0
    idx = list(range(len(X)))
    rnd = random.Random(seed)
    for _ in range(epochs):
        rnd.shuffle(idx)
        gw, gb = [0.0] * n, 0.0
        for i in idx:
            z = sum(wi * xi for wi, xi in zip(w, X[i])) + b
            err = (sigmoid(z) - Y[i]) * (wpos if Y[i] else wneg)
            for t in range(n):
                gw[t] += err * X[i][t]
            gb += err
        m = len(idx)
        w = [wi - lr * (gwi / m + l2 * wi) for wi, gwi in zip(w, gw)]
        b -= lr * gb / m
    return w, b


def logreg_scorer(w, b):
    return lambda x: sigmoid(sum(wi * xi for wi, xi in zip(w, x)) + b)


# ------------------------------------------------------------------ metrics
def ranking_metrics(rows, scorer):
    p1 = r3 = r10 = mrr = 0.0
    n = 0
    for r in rows:
        if not r["gold"]:
            continue
        n += 1
        ranked = [cid for cid, x in sorted(r["cands"], key=lambda t: -scorer(t[1]))]
        first = next((i for i, cid in enumerate(ranked) if cid in r["gold"]), None)
        if first is not None:
            p1 += first == 0
            r3 += first < 3
            r10 += first < 10
            mrr += 1 / (first + 1)
    n = n or 1
    return {"P@1": p1 / n, "R@3": r3 / n, "R@10": r10 / n, "MRR": mrr / n}


def null_detection(rows, scorer):
    """Best threshold on the top score for deciding 'has a counterpart' (reported, optimistic)."""
    tops = [(max(scorer(x) for _, x in r["cands"]), bool(r["gold"])) for r in rows]
    best = (0.0, 0.0)
    for t, _ in tops:
        acc = sum((s >= t) == has for s, has in tops) / len(tops)
        best = max(best, (acc, t))
    base = max(sum(h for _, h in tops), sum(not h for _, h in tops)) / len(tops)
    return {"accuracy": best[0], "threshold": best[1], "majority_baseline": base}


def hungarian(cost):
    """Min-cost assignment for an n x m matrix (n <= m). Returns col index per row."""
    n, m = len(cost), len(cost[0])
    INF = float("inf")
    u, v, p, way = [0.0] * (n + 1), [0.0] * (m + 1), [0] * (m + 1), [0] * (m + 1)
    for i in range(1, n + 1):
        p[0] = i
        j0 = 0
        minv, used = [INF] * (m + 1), [False] * (m + 1)
        while True:
            used[j0] = True
            i0, delta, j1 = p[j0], INF, 0
            for j in range(1, m + 1):
                if not used[j]:
                    cur = cost[i0 - 1][j - 1] - u[i0] - v[j]
                    if cur < minv[j]:
                        minv[j], way[j] = cur, j0
                    if minv[j] < delta:
                        delta, j1 = minv[j], j
            for j in range(m + 1):
                if used[j]:
                    u[p[j]] += delta
                    v[j] -= delta
                else:
                    minv[j] -= delta
            j0 = j1
            if p[j0] == 0:
                break
        while True:
            j1 = way[j0]
            p[j0] = p[j1]
            j0 = j1
            if j0 == 0:
                break
    res = [None] * n
    for j in range(1, m + 1):
        if p[j]:
            res[p[j] - 1] = j - 1
    return res


def assignment_accuracy(rows, scorer, threshold):
    """Independent top-1 (with null below threshold) vs global 1:1 assignment with null."""
    def correct(r, cid):
        return (cid is None and not r["gold"]) or (cid is not None and cid in r["gold"])
    indep = 0
    for r in rows:
        cid, x = max(r["cands"], key=lambda t: scorer(t[1]))
        indep += correct(r, cid if scorer(x) >= threshold else None)
    cids = [cid for cid, _ in rows[0]["cands"]]
    n = len(rows)
    cost = []
    for i, r in enumerate(rows):
        s = [-scorer(x) for _, x in r["cands"]]
        nulls = [(-threshold if k == i else 1e6) for k in range(n)]  # one private null column per row
        cost.append(s + nulls)
    sol = hungarian(cost)
    glob = sum(correct(r, cids[c] if c < len(cids) else None) for r, c in zip(rows, sol))
    return {"independent_top1": indep / n, "global_1to1": glob / n}


# ------------------------------------------------------------------ main
def fmt(m):
    return " ".join(f"{k}={v:.2f}" for k, v in m.items())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("gold", nargs="*")
    ap.add_argument("--write-weights")
    ap.add_argument("--md")
    ap.add_argument("--embeddings-dir")
    ap.add_argument("--model", default="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2")
    args = ap.parse_args()
    paths = [Path(p) for p in args.gold] or sorted((SKILL / "references" / "gold").glob("*.json"))
    sets = {}
    for p in paths:
        rows, ncn = build(p, args.embeddings_dir, args.model)
        sets[p.stem] = rows
        print(f"[info] {p.stem}: JP {len(rows)} 条 (対応あり {sum(1 for r in rows if r['gold'])}) × CN {ncn} 条", file=sys.stderr)

    out = {"evaluated_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "gold_sets": list(sets), "features": FEATURES, "results": {}}
    L = ["# 対応候補スコアの評価", "",
         f"正解表: {', '.join(sets)}(作成者はエージェント、専門家レビュー前)", ""]
    if args.embeddings_dir:
        L += [f"埋め込みモデル: {args.model}。「手の重み + 埋め込み(s)」は align.py --embeddings と同じく、"
              "各条の候補ごとに標準化した (1-s)×手の重みのスコア + s×埋め込みの類似。", ""]
    L += [
         "指標は「対応のある日本の条」について、P@1 = 最上位の候補が正解、R@k = 上位k件に正解あり、MRR = 最初の正解の順位の逆数の平均。", ""]

    for name, rows in sets.items():
        res = {}
        for i, f in enumerate(FEATURES):
            if f != "concept_available":
                res[f"単一特徴: {f}"] = ranking_metrics(rows, single(i))
        res["手で決めた重み(現行)"] = ranking_metrics(rows, hand)
        if args.embeddings_dir:
            n0 = len(FEATURES)
            res["単一特徴: semantic(埋め込み)"] = ranking_metrics(rows, single(n0))
            for t, w_ in enumerate(SEM_WEIGHTS):
                res[f"手の重み + 埋め込み(s={w_})"] = ranking_metrics(rows, single(n0 + 1 + t))
        # 5-fold by JP article
        rnd = random.Random(42)
        order = rows[:]
        rnd.shuffle(order)
        folds = [order[k::5] for k in range(5)]
        agg = {"P@1": 0, "R@3": 0, "R@10": 0, "MRR": 0}
        tot = 0
        for k in range(5):
            train = [r for f in folds if f is not folds[k] for r in f]
            w, b = train_logreg(train)
            test = [r for r in folds[k] if r["gold"]]
            m = ranking_metrics(folds[k], logreg_scorer(w, b))
            for key in agg:
                agg[key] += m[key] * len(test)
            tot += len(test)
        res["学習した重み(同じ正解表で5分割交差検証)"] = {k: v / max(tot, 1) for k, v in agg.items()}
        out["results"][name] = res

    # cross-set
    names = list(sets)
    cross = {}
    if len(names) >= 2:
        for a in names:
            for b_ in names:
                if a == b_:
                    continue
                w, b = train_logreg(sets[a])
                cross[f"{a} で学習 → {b_} で評価"] = ranking_metrics(sets[b_], logreg_scorer(w, b))
                cross[f"(参考)手で決めた重み → {b_}"] = ranking_metrics(sets[b_], hand)
    out["cross_set"] = cross

    # final model on all data
    allrows = [r for rows in sets.values() for r in rows]
    w, b = train_logreg(allrows)
    final = logreg_scorer(w, b)
    out["learned"] = {"weights": dict(zip(FEATURES, [round(x, 4) for x in w])), "bias": round(b, 4),
                      "trained_on": names, "n_jp_articles": len(allrows)}
    # null detection + assignment
    extra = {}
    for name, rows in sets.items():
        nd = null_detection(rows, final)
        extra[name] = {"null_detection(参考・閾値は同じデータで選択)": nd,
                       "assignment": assignment_accuracy(rows, final, nd["threshold"])}
    out["assignment"] = extra

    for name, res in out["results"].items():
        L += [f"## {name}", "", "| 手法 | P@1 | R@3 | R@10 | MRR |", "|---|---|---|---|---|"]
        L += [f"| {k} | {m['P@1']:.2f} | {m['R@3']:.2f} | {m['R@10']:.2f} | {m['MRR']:.2f} |" for k, m in res.items()]
        L.append("")
    if cross:
        L += ["## 正解表をまたいだ検証(学習に使っていない正解表で評価)", "", "| 条件 | P@1 | R@3 | R@10 | MRR |", "|---|---|---|---|---|"]
        L += [f"| {k} | {m['P@1']:.2f} | {m['R@3']:.2f} | {m['R@10']:.2f} | {m['MRR']:.2f} |" for k, m in cross.items()]
        L.append("")
    L += ["## 学習した重み(全正解表で学習、ロジスティック回帰)", "", "| 特徴 | 係数 |", "|---|---|"]
    L += [f"| {k} | {v:+.3f} |" for k, v in out["learned"]["weights"].items()] + [f"| 切片 | {b:+.3f} |", ""]
    L += ["## 「対応なし」の判定と、全体最適な割当て", "",
          "| 正解表 | 対応なし判定の正解率 | 多数派を答えた場合 | 条ごとの最上位 | 全体で1対1に割当て |", "|---|---|---|---|---|"]
    for name, e in extra.items():
        nd, asg = e["null_detection(参考・閾値は同じデータで選択)"], e["assignment"]
        L.append(f"| {name} | {nd['accuracy']:.2f} | {nd['majority_baseline']:.2f} | {asg['independent_top1']:.2f} | {asg['global_1to1']:.2f} |")
    L.append("")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    if args.md:
        mark = "<!-- 以下は手で書いた節(evaluate.py は上書きしない) -->"
        old = Path(args.md).read_text(encoding="utf-8") if Path(args.md).exists() else ""
        tail = old[old.index(mark):] if mark in old else ""
        Path(args.md).write_text("\n".join(L) + "\n" + tail, encoding="utf-8")
    if args.write_weights:
        Path(args.write_weights).write_text(json.dumps(out["learned"], ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for line in L:
        print(line, file=sys.stderr)


if __name__ == "__main__":
    main()
