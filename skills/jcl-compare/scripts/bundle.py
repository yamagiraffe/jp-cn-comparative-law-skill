#!/usr/bin/env python3
"""Find article-alignment candidates by having a model read the articles (tiers 2 and 3).

When embeddings are not available (embed.py --check says ready: false), the
correspondence candidates are chosen by a language model that reads both
sides: lightweight sub-agents (tier 2, e.g. Claude Code with a Haiku sub-agent)
or the agent itself (tier 3, e.g. claude.ai). No dictionaries are used, so it
works in any field of law. To keep token use down, the comparison is not
all articles x all articles: the agent first narrows chapters to chapters with
the outline, then each bundle holds a few JP articles and only the CN articles
of the matching chapters.

  bundle.py outline JP.json CN.json [--articles] [-o outline.md]
      chapter outline of both laws (article ranges, JP captions, size in tokens)
      for the coarse narrowing. --articles adds the first characters of every article.
  bundle.py make JP.json CN.json --out-dir work/bundles [--map map.json] [--size 10]
                 [--chapter-jp 総則] [--chapter-cn 总则] [--top 3] [--subagent-overhead 55000]
      writes bundle_NN.md (instructions + JP articles + CN candidate pool) and
      manifest.json, and prints the estimated token use for tier 2 and tier 3.
      Show that estimate to the user and get their go-ahead before reading bundles.
  bundle.py merge work/bundles -o work/cand.json [--md work/cand.md]
      checks bundle_NN.answer.json against the bundles and writes a
      jcl-alignment-candidates/0.1 file (mode "llm"), the same shape align.py writes.

map.json (coarse narrowing, written by the agent from the outline):
  {"groups": [{"jp": ["総則"], "cn": ["总则", "法律责任"]},
              {"jp": ["10-14", "14-2"], "cn": ["第二章"]}]}
  Each entry is a part / chapter / section name or number as the outline shows
  it ("第二章", "总则", "第一编 总则"; whitespace ignored), a range of top-level
  article numbers ("10-14", the numbers in the outline's 番号 column), or one
  article number ("14-2" = 第十四条の二, "10-1" = 第十条之一). A JP article that
  falls in several groups is compared with the union of their CN articles.
  JP articles in no group are compared with the whole CN scope (a warning says how many).
Token figures are estimates (about 1 token per CJK character), good to +-30%.
A sub-agent costs a fixed amount besides its bundle (measured about 55,000 tokens
for a Claude Code general-purpose sub-agent), so fewer, larger bundles are
cheaper in tier 2; tier 3 has no such fixed cost but keeps everything it read
in the agent's own context.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jcl_common import dump_json, load_json, load_law, path_matches  # noqa: E402

SCHEMA = "jcl-alignment-candidates/0.1"
MANIFEST = "jcl-bundles/0.1"
OUT_PER_ARTICLE = 90      # answer JSON per JP article (ids, short reason, confidence)
MAIN_PER_BUNDLE = 400     # tier 2: what one hand-off and its reply add to the main context

INSTRUCTIONS = """# 条文対応の判定({bundle})

あなたは日本と中国の法令の条文の対応を判定します。下の「日本の条」それぞれについて、「中国の候補」の中から
**同じ機能を担う条**(誰に、何を求め、どんな効果があるかが近い条)を最大 {top} つ選び、よく当たる順に並べてください。

- 条番号・見出し・字が同じというだけで選ばない。条文の働きで判断する。
- 一部だけ重なる条も候補にしてよい(confidence を下げる)。
- 候補の中に同じ機能の条がなければ candidates を空にし、no_counterpart を true にする。
- 条文に書かれていないことを推測しない。why は条文から言えることを日本語30字以内で。
- confidence は 0〜1(条文だけで明らかなら 0.8 以上)。

結果は次の形の JSON **だけ**を、ファイル `{answer}` に書いてください(説明文は不要)。
日本の条はすべて入れ、id は下に書かれたものをそのまま使ってください。

```json
{{"bundle": "{bundle}", "answers": [
  {{"jp": "{jp_example}", "no_counterpart": false,
   "candidates": [{{"cn": "{cn_example}", "confidence": 0.8, "why": "…"}}]}}
]}}
```

## 日本の条({n_jp} 条)

{jp_block}

## 中国の候補({n_cn} 条)

{cn_block}
"""


def est_tokens(text: str) -> int:
    """Rough token count: CJK and other non-ASCII characters ~1 token each, ASCII ~4 characters per token."""
    non_ascii = sum(1 for ch in text if ord(ch) > 127)
    ascii_ = sum(1 for ch in text if ord(ch) <= 127 and not ch.isspace())
    return non_ascii + math.ceil(ascii_ / 4)


def chapter_of(a) -> str:
    """Path with numbers, as map.json can name it: CN keeps the number in label, JP inside title."""
    parts = []
    for p in a.get("path") or []:
        if p.get("label"):
            parts.append(f"{p['label']} {p.get('title_plain') or p.get('title') or ''}".strip())
        else:
            parts.append(re.sub(r"\s+", " ", p.get("title") or p.get("title_plain") or ""))
    return " / ".join(parts)


def articles(law, chapter=None):
    return [a for a in law.get("articles") or [] if not a.get("deleted") and path_matches(a, chapter)]


def top_num(a):
    m = re.match(r"\d+", str(a.get("num") or ""))
    return int(m.group()) if m else None


def selects(a, key: str) -> bool:
    key = str(key).strip()
    if str(a.get("num")) == key:  # one article: "16", "14-2", "10-1"
        return True
    m = re.fullmatch(r"(\d+)\s*-\s*(\d+)", key)
    if m and int(m.group(1)) <= int(m.group(2)):  # range of top-level numbers
        n = top_num(a)
        return n is not None and int(m.group(1)) <= n <= int(m.group(2))
    if re.fullmatch(r"[\d\s:-]+", key):
        return False
    return path_matches(a, key)


def render(a, with_chapter=True) -> str:
    head = f"### {a.get('label') or a['num']} {a.get('caption') or ''}".rstrip() + f"  `{a['id']}`"
    ch = chapter_of(a)
    return head + (f"\n({ch})" if with_chapter and ch else "") + "\n" + (a.get("text") or "").strip()


# ------------------------------------------------------------------ outline
def outline(law, detail: bool):
    groups = []
    for a in articles(law):
        ch = chapter_of(a) or "(章なし)"
        if not groups or groups[-1]["chapter"] != ch:
            groups.append({"chapter": ch, "first": a.get("label") or a["num"], "first_num": a["num"],
                           "count": 0, "tokens": 0, "items": []})
        g = groups[-1]
        g["last"] = a.get("label") or a["num"]
        g["last_num"] = a["num"]
        g["count"] += 1
        g["tokens"] += est_tokens(a.get("text") or "")
        if a.get("caption"):
            g["items"].append(f"{a.get('label')}{a['caption']}")
        elif detail:
            g["items"].append(f"{a.get('label')} {re.sub(r'\s+', '', a.get('text') or '')[:24]}…")
    return groups


def cmd_outline(args):
    L = []
    for side, path in (("日本", args.jp), ("中国", args.cn)):
        law = load_law(path)
        gs = outline(law, args.articles)
        total = sum(g["tokens"] for g in gs)
        L += [f"# {side}: {law['law']['title']}({sum(g['count'] for g in gs)} 条、本文 約{total:,} トークン)", "",
              "| 編・章・節 | 条 | 番号(map 用) | 条数 | 約トークン | 見出し・冒頭 |", "|---|---|---|---|---|---|"]
        for g in gs:
            items = "、".join(g["items"][:40]) + (" …" if len(g["items"]) > 40 else "")
            L.append(f"| {g['chapter']} | {g['first']}〜{g['last']} | {g['first_num']}-{g['last_num']} | {g['count']} | "
                     f"{g['tokens']:,} | {items} |")
        L.append("")
    text = "\n".join(L)
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
    else:
        print(text)


# ------------------------------------------------------------------ make
def plan_groups(J, C, groups):
    """[(jp articles, cn pool)]. A JP article in several groups gets the union of their CN articles;
    JP articles with the same pool are bundled together; unassigned ones go against the whole CN scope."""
    pools = {a["id"]: set() for a in J}
    for i, g in enumerate(groups):
        if not isinstance(g, dict):
            sys.exit(f"map の groups[{i}] は {{\"jp\": [...], \"cn\": [...]}} の形で書いてください")
        js = [a for a in J if any(selects(a, k) for k in g.get("jp") or [])]
        cs = {a["id"] for a in C if any(selects(a, k) for k in g.get("cn") or [])}
        if not js:
            print(f"[warn] map の groups[{i}] に当たる日本の条がありません: {g.get('jp')}", file=sys.stderr)
            continue
        if not cs:
            sys.exit(f"map の groups[{i}] に当たる中国の条がありません: {g.get('cn')}"
                     "(outline の「編・章・節」か「番号」の値で書く)")
        for a in js:
            pools[a["id"]] |= cs
    rest = [a for a in J if not pools[a["id"]]]
    if rest and groups:
        print(f"[warn] map に入っていない日本の条 {len(rest)} 条は、中国側の対象範囲全体と比べます", file=sys.stderr)
    for a in rest:
        pools[a["id"]] = {c["id"] for c in C}
    order = {c["id"]: i for i, c in enumerate(C)}
    out, index = [], {}
    for a in J:
        key = frozenset(pools[a["id"]])
        if key not in index:
            index[key] = len(out)
            out.append(([], [c for c in C if c["id"] in key]))
        out[index[key]][0].append(a)
    for js, cs in out:
        cs.sort(key=lambda c: order[c["id"]])
    return out


def estimate(bundles, overhead):
    inp = sum(b["input_tokens"] for b in bundles)
    outp = sum(b["output_tokens"] for b in bundles)
    return {
        "bundles": len(bundles),
        "tier2_subagents": {"input_tokens": inp + overhead * len(bundles), "output_tokens": outp,
                            "main_context_tokens": MAIN_PER_BUNDLE * len(bundles),
                            "note": f"サブエージェント1回あたりの固定分 {overhead:,} トークンを含む(--subagent-overhead)"},
        "tier3_self": {"input_tokens": inp, "output_tokens": outp, "main_context_tokens": inp + outp,
                       "note": "下限の目安。読んだ条文はエージェント自身の文脈に残り、以後の各ターンでも読み直されるので、"
                               "実際の消費はこれより多い"},
    }


def cmd_make(args):
    jp, cn = load_law(args.jp), load_law(args.cn)
    if jp.get("jurisdiction") != "JP" or cn.get("jurisdiction") != "CN":
        sys.exit("1つ目に JP、2つ目に CN の jcl-law ファイルを指定してください")
    J, C = articles(jp, args.chapter_jp), articles(cn, args.chapter_cn)
    if not J or not C:
        sys.exit("比較対象の条文が 0 件です(--chapter 指定を確認)")
    if args.size < 1 or args.top < 1:
        sys.exit("--size と --top は 1 以上")
    groups = (load_json(args.map).get("groups") or []) if args.map else []
    plan = plan_groups(J, C, groups)
    out = Path(args.out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    for old in list(out.glob("bundle_*.md")) + list(out.glob("bundle_*.answer.json")):
        old.unlink()  # answers to earlier bundles must not pass as answers to these
    bundles, k = [], 0
    for js, cs in plan:
        cn_block = "\n\n".join(render(a) for a in cs)
        for i in range(0, len(js), args.size):
            k += 1
            part = js[i:i + args.size]
            name = f"bundle_{k:02d}"
            text = INSTRUCTIONS.format(bundle=name, top=args.top, answer=out / f"{name}.answer.json",
                                       jp_example=part[0]["id"], cn_example=cs[0]["id"], n_jp=len(part), n_cn=len(cs),
                                       jp_block="\n\n".join(render(a) for a in part), cn_block=cn_block)
            (out / f"{name}.md").write_text(text, encoding="utf-8")
            bundles.append({"name": name, "file": f"{name}.md", "answer": f"{name}.answer.json",
                            "jp": [a["id"] for a in part], "cn_pool": [a["id"] for a in cs],
                            "input_tokens": est_tokens(text), "output_tokens": OUT_PER_ARTICLE * len(part)})
    est = estimate(bundles, args.subagent_overhead)
    unnarrowed = sum(est_tokens(a.get("text") or "") for a in C) * math.ceil(len(J) / args.size)
    rel = lambda f: os.path.relpath(Path(f).resolve(), out)  # noqa: E731  (work/ can be moved as a whole)
    manifest = {"schema": MANIFEST, "jp": {"file": rel(args.jp), "title": jp["law"]["title"]},
                "cn": {"file": rel(args.cn), "title": cn["law"]["title"]},
                "top": args.top, "size": args.size, "map": groups, "bundles": bundles, "estimate": est,
                "unnarrowed_cn_tokens": unnarrowed}
    dump_json(manifest, out / "manifest.json")
    t2, t3 = est["tier2_subagents"], est["tier3_self"]
    print(json.dumps({"bundles": len(bundles), "jp_articles": len(J), "estimate": est,
                      "unnarrowed_cn_tokens": unnarrowed, "manifest": str(out / "manifest.json")},
                     ensure_ascii=False, indent=1))
    print(f"[info] 束 {len(bundles)} 個(日本 {len(J)} 条)。推定トークン(±30%):\n"
          f"  段階2 サブエージェント: 入力 約{t2['input_tokens']:,} / 出力 約{t2['output_tokens']:,}"
          f"(メインの文脈への追加 約{t2['main_context_tokens']:,})\n"
          f"  段階3 エージェント自身: 入力 約{t3['input_tokens']:,} / 出力 約{t3['output_tokens']:,}"
          f"(すべてメインの文脈に入る。以後のターンでも読み直されるので下限の目安)\n"
          f"  参考: 章で絞らなければ中国側の条文だけで 約{unnarrowed:,}", file=sys.stderr)


# ------------------------------------------------------------------ merge
def cmd_merge(args):
    d = Path(args.dir)
    man = load_json(d / "manifest.json")
    if man.get("schema") != MANIFEST:
        sys.exit(f"{d}/manifest.json が {MANIFEST} ではありません(bundle.py make で作る)")
    jp, cn = load_law(d / man["jp"]["file"]), load_law(d / man["cn"]["file"])
    jidx = {a["id"]: a for a in jp.get("articles") or []}
    cidx = {a["id"]: a for a in cn.get("articles") or []}
    problems, rows = [], {}
    for b in man["bundles"]:
        p = d / b["answer"]
        if not p.exists():
            problems.append(f"{b['answer']} がありません({b['file']} の判定が未了)")
            continue
        try:
            ans = load_json(p)
        except json.JSONDecodeError as e:
            problems.append(f"{b['answer']}: JSON として読めません({e})")
            continue
        pool = set(b["cn_pool"])
        if not isinstance(ans, dict) or not isinstance(ans.get("answers"), list):
            problems.append(f"{b['answer']}: {{\"bundle\": ..., \"answers\": [...]}} の形ではありません")
            continue
        if ans.get("bundle") not in (None, b["name"]):
            problems.append(f"{b['answer']}: bundle が {ans.get('bundle')!r} です({b['name']} の答えではない)")
            continue
        got = {}
        for a in ans["answers"]:
            jid = a.get("jp") if isinstance(a, dict) else None
            if jid not in b["jp"]:
                problems.append(f"{b['answer']}: この束にない日本の条 {jid}")
                continue
            if jid in got:
                problems.append(f"{b['answer']}: 日本の条 {jid} の答えが2つあります")
                continue
            cands, seen = [], set()
            raw = a.get("candidates") or []
            if not isinstance(raw, list):
                problems.append(f"{b['answer']}: {jid} の candidates がリストではありません")
                continue
            if len(raw) > man.get("top", 3):
                problems.append(f"{b['answer']}: {jid} の候補が {len(raw)} 件あります(最大 {man.get('top', 3)} 件)")
            for c in raw[: man.get("top", 3)]:
                cid = c.get("cn") if isinstance(c, dict) else None
                conf = c.get("confidence") if isinstance(c, dict) else None
                if cid not in pool:
                    problems.append(f"{b['answer']}: {jid} の候補 {cid} は候補プールにありません")
                elif cid in seen:
                    problems.append(f"{b['answer']}: {jid} の候補 {cid} が重複しています")
                elif isinstance(conf, bool) or not isinstance(conf, (int, float)) or not 0 <= conf <= 1:
                    problems.append(f"{b['answer']}: {jid} の候補 {cid} の confidence は 0〜1 の数値にする(今は {conf!r})")
                else:
                    seen.add(cid)
                    cands.append({"cn": cid, "confidence": float(conf), "why": str(c.get("why") or "")})
            got[jid] = {"no_counterpart": not cands, "candidates": cands}
        for jid in b["jp"]:
            if jid not in got:
                problems.append(f"{b['answer']}: 日本の条 {jid} の答えがありません")
        rows.update(got)
    if problems:
        print("\n".join(f"[error] {x}" for x in problems), file=sys.stderr)
        sys.exit("答えのファイルを直すか、判定し直してから merge を再実行してください")

    def lab(a):
        return a.get("label") or a["num"]

    def excerpt(a):
        return re.sub(r"\s+", " ", a.get("text") or "")[:90]

    inverse = {}
    for jid, r in rows.items():
        for rank, c in enumerate(r["candidates"]):
            inverse.setdefault(c["cn"], []).append((jid, c["confidence"], rank, c["why"]))
    jp_to_cn, mutual = [], []
    for b in man["bundles"]:
        for jid in b["jp"]:
            a, r = jidx[jid], rows[jid]
            cands = [{"id": c["cn"], "label": lab(cidx[c["cn"]]), "score": c["confidence"],
                      "detail": {"confidence": c["confidence"]}, "why": c["why"],
                      "excerpt": excerpt(cidx[c["cn"]])} for c in r["candidates"]]
            jp_to_cn.append({"id": jid, "label": lab(a), "caption": a.get("caption"), "chapter": chapter_of(a),
                             "excerpt": excerpt(a), "no_clear_counterpart": r["no_counterpart"], "candidates": cands})
            if cands:
                best = max(inverse[cands[0]["id"]], key=lambda t: (t[1], -t[2]))
                if best[0] == jid:
                    mutual.append({"jp": jid, "jp_label": lab(a), "cn": cands[0]["id"], "cn_label": cands[0]["label"],
                                   "confidence": cands[0]["score"]})
    pooled = [cid for cid in dict.fromkeys(c for b in man["bundles"] for c in b["cn_pool"])]
    cn_to_jp = []
    for cid in pooled:
        hits = sorted(inverse.get(cid, []), key=lambda t: (-t[1], t[2]))
        cn_to_jp.append({"id": cid, "label": lab(cidx[cid]), "chapter": chapter_of(cidx[cid]), "excerpt": excerpt(cidx[cid]),
                         "no_clear_counterpart": not hits,
                         "candidates": [{"id": j, "label": lab(jidx[j]), "score": conf, "detail": {"confidence": conf},
                                         "why": why, "excerpt": excerpt(jidx[j])} for j, conf, _, why in hits]})
    out = {"schema": SCHEMA, "jp": {"file": str((d / man["jp"]["file"]).resolve()), "title": man["jp"]["title"],
                                    "articles": len(jp_to_cn)},
           "cn": {"file": str((d / man["cn"]["file"]).resolve()), "title": man["cn"]["title"], "articles": len(pooled)},
           "mode": "llm", "approach": None,
           "method": "モデルが条文を読んで選んだ候補(bundle.py、章で絞った束ごと)。score はモデルの確信度。候補であり確定ではない",
           "embedding_model": None, "map": man.get("map"), "mutual_best": mutual,
           "jp_to_cn": jp_to_cn, "cn_to_jp": cn_to_jp}
    dump_json(out, args.output)
    if args.md:
        L = [f"# 対応候補: {man['jp']['title']} × {man['cn']['title']}(モデルの判定)", "",
             "モデルが条文を読んで選んだ候補。必ず両条文を読んで確定すること。中国側の「選ばれなかった条」は、"
             "日本側に対応がない可能性がある(ただし束の候補プールに入っていた範囲でだけ)。", "",
             "## 日本の各条 → 中国の候補", ""]
        for r in jp_to_cn:
            mark = " (対応なし)" if r["no_clear_counterpart"] else ""
            L.append(f"- **{r['label']}** {r['caption'] or ''}{mark}: " +
                     "; ".join(f"{c['label']}({c['score']:.1f}: {c['why'] or ''})" for c in r["candidates"]))
        L += ["", "## 中国側でどの日本の条にも選ばれなかった条", ""]
        L.append("、".join(r["label"] for r in cn_to_jp if r["no_clear_counterpart"]) or "なし")
        Path(args.md).write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"[info] 日本 {len(jp_to_cn)} 条の候補を統合(対応なし {sum(r['no_clear_counterpart'] for r in jp_to_cn)} 条、"
          f"相互に最上位 {len(mutual)} 組)", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("outline", help="chapter outline of both laws for the coarse narrowing")
    o.add_argument("jp")
    o.add_argument("cn")
    o.add_argument("--articles", action="store_true", help="also list the first characters of articles without captions")
    o.add_argument("-o", "--output")
    o.set_defaults(fn=cmd_outline)
    m = sub.add_parser("make", help="write bundles and print the token estimate")
    m.add_argument("jp")
    m.add_argument("cn")
    m.add_argument("--out-dir", required=True)
    m.add_argument("--map")
    m.add_argument("--size", type=int, default=10, help="JP articles per bundle")
    m.add_argument("--top", type=int, default=3)
    m.add_argument("--chapter-jp")
    m.add_argument("--chapter-cn")
    m.add_argument("--subagent-overhead", type=int, default=55000,
                   help="tokens one sub-agent spends besides the bundle (its own instructions and tools, re-read on "
                        "each of its turns). Measured about 55,000 for a Claude Code general-purpose sub-agent")
    m.set_defaults(fn=cmd_make)
    g = sub.add_parser("merge", help="check the answers and write a candidates file")
    g.add_argument("dir")
    g.add_argument("-o", "--output", default="-")
    g.add_argument("--md")
    g.set_defaults(fn=cmd_merge)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
