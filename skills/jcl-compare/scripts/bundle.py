#!/usr/bin/env python3
"""Find article-alignment candidates by having a model read the articles (flow B).

When embeddings are not available (embed.py --check says ready: false), the
correspondence candidates are chosen by a language model that reads both
sides: lightweight sub-agents (e.g. Claude Code with a Haiku sub-agent) or the
agent itself (e.g. claude.ai). No dictionaries are used, so it works in any
field of law. Flow B never mixes in embeddings (flow A, align.py). To keep token
use down, the comparison is not all articles x all articles: the agent first
narrows chapters to chapters with the outline (the law map), then each bundle holds
a few JP articles and only the CN articles of the matching chapters.

Because the map is written from chapter names, it can leave the right chapter out
when the two countries arrange their laws differently. Two safeguards:
  - make lists the CN chapters that no group of the map names ("map 外の章"). Leave
    a chapter out on purpose with {"jp": [], "cn": [...], "note": "why"}.
  - rescue re-checks, outside the map, the JP articles whose best candidate is weak
    (confidence < 0.5) or missing: compact bundles with only the opening of each CN
    article outside their pool. make prints the upper bound of that cost up front.

  bundle.py outline LAW.json ... [--articles] [-o outline.md] [--articles-file F]
      chapter outline of every law given (article ranges, JP captions, size in tokens)
      for the coarse narrowing. --articles adds the first characters of every article.
      For law sets with -o, the openings of the CN articles also go to a separate file
      (outline_articles.md next to it): read it for chapters whose names say too little.
  bundle.py make LAW.json ... --out-dir work/bundles [--map map.json] [--size 10]
                 [--chapter-jp 総則] [--chapter-cn 总则] [--top 3] [--split law|none]
                 [--subagent-overhead 55000] [--warn-tokens 150000] [--warn-total 1000000]
      writes bundle_NN.md (instructions + JP articles + CN candidate pool) and
      manifest.json, and prints the estimated token use (sub-agents / the agent itself),
      the CN chapters outside the map and the upper bound of the rescue step.
      Show all of it to the user and get their go-ahead before reading bundles.
  bundle.py merge work/bundles -o work/cand.json [--md work/cand.md] [--unit LAW] [--reader subagent|self]
      checks bundle_NN.answer.json against the bundles and writes a
      jcl-alignment-candidates/0.1 file (mode "llm", flow "llm"), the same shape align.py writes.
  bundle.py rescue work/bundles --candidates work/cand.json --out-dir work/rescue [--threshold 0.5]
                   [--size 30] [--excerpt 40]
      bundles for the JP articles whose best candidate is below --threshold (or missing),
      against the CN articles outside their pool (opening --excerpt characters only).
      Prints the estimate; within the upper bound make showed, go on; above it, ask.
  bundle.py merge work/rescue -o work/cand.json
      checks the rescue answers and adds them to the candidates file they came from
      (marked "rescued": true).

Law sets (one-to-many, many-to-many): give every law of both sides; which side a
file belongs to is read from its jurisdiction (the old "JP.json CN.json" order still
works). With more than one law on either side a map is required (no map would
compare every JP article with every CN article). Bundles are split into units, one
per JP law (--split law, the default for several JP laws): the estimate is shown per
unit, and the units are meant to be judged in separate runs (merge --unit, one
candidates file per unit), so that one run never has to hold the whole set.
--warn-tokens / --warn-total make the estimate carry a warning when one unit (tier 3)
or the whole job (tier 2) is too large; tell the user and suggest narrowing.

map.json (coarse narrowing, written by the agent from the outline):
  {"groups": [{"jp": ["総則"], "cn": ["总则", "法律责任"]},
              {"jp": ["10-14", "14-2"], "cn": ["第二章"]},
              {"jp": ["343AC0000000097"], "cn": ["生态环境法典:大气污染防治", "生态环境法典:法律责任"]}]}
  Each entry is a part / chapter / section name or number as the outline shows
  it ("第二章", "总则", "第一编 总则"; whitespace ignored; "第二编/第一章" when a code repeats
  chapter numbers in every part; "第二章" does not take in 第二章の二), a range of top-level
  article numbers ("10-14", the numbers in the outline's 番号 column), or one
  article number ("14-2" = 第十四条の二, "10-1" = 第十条之一). In a law set, put the
  law in front: its law id or title alone (the whole law), or "LAW:entry"
  ("大気汚染防止法:第二章"; "中华人民共和国" may be left out of a title). An entry without a
  law applies to every law of that side. A JP article that falls in several groups
  is compared with the union of their CN articles. JP articles in no group are
  compared with the whole CN scope (a warning says how many).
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
from jcl_common import (chapter_unit, dump_json, est_tokens, law_id, law_of_key, law_title, load_json,  # noqa: E402
                        load_law, load_sides, plan_pools, select_articles, short_title, unmapped_units)

SCHEMA = "jcl-alignment-candidates/0.1"
MANIFEST = "jcl-bundles/0.1"
OUT_PER_ARTICLE = 90      # answer JSON per JP article (ids, short reason, confidence)
MAIN_PER_BUNDLE = 400     # tier 2: what one hand-off and its reply add to the main context

INSTRUCTIONS = """# 条文対応の判定({bundle})

あなたは日本と中国の法令の条文の対応を判定します。下の「日本の条文」それぞれについて、「中国の候補」の中から
**同じ機能を担う条文**(誰に、何を求め、どんな効果があるかが近い条文)を最大 {top} つ選び、よく当たる順に並べてください。

- 条番号・見出し・字が同じというだけで選ばない。条文の働きで判断する。
- 一部だけ重なる条文も候補にしてよい(confidence を下げる)。
- 候補の中に同じ機能の条文がなければ candidates を空にし、no_counterpart を true にする。
- 条文に書かれていないことを推測しない。why は条文から言えることを日本語30字以内で。
- confidence は 0〜1(条文だけで明らかなら 0.8 以上)。

結果は次の形の JSON **だけ**を、ファイル `{answer}` に書いてください(説明文は不要)。
日本の条文はすべて入れ、id は下に書かれたものをそのまま使ってください。

```json
{{"bundle": "{bundle}", "answers": [
  {{"jp": "{jp_example}", "no_counterpart": false,
   "candidates": [{{"cn": "{cn_example}", "confidence": 0.8, "why": "…"}}]}}
]}}
```

## 日本の条文({n_jp} 条)

{jp_block}

## 中国の候補({n_cn} 条)

{cn_block}
"""

RESCUE_INSTRUCTIONS = """# 条文対応の拾い直し({bundle})

下の「日本の条文」は、章で絞った候補の中によい対応が見つからなかった条文です(確信度が低いか、候補なし)。
「中国の条文(冒頭だけ)」は、その絞り込みから外れていた章の条文で、各条文の冒頭 {excerpt} 字だけを載せています。
日本の条文それぞれについて、**同じ機能を担いそうな条文**を最大 {top} つ選んでください。なければ candidates を空にします。

- 冒頭だけで判断するので、選んだ条文は後で全文を読んで確かめる前提です。迷うものは confidence を 0.5 未満にする。
- 条番号・字が同じというだけで選ばない。条文の働き(誰に、何を求め、どんな効果があるか)で判断する。
- why は条文から言えることを日本語30字以内で。

結果は次の形の JSON **だけ**を、ファイル `{answer}` に書いてください(説明文は不要)。
日本の条文はすべて入れ、id は下に書かれたものをそのまま使ってください。

```json
{{"bundle": "{bundle}", "answers": [
  {{"jp": "{jp_example}", "no_counterpart": false,
   "candidates": [{{"cn": "{cn_example}", "confidence": 0.4, "why": "…"}}]}}
]}}
```

## 日本の条文({n_jp} 条)

{jp_block}

## 中国の条文(冒頭だけ、{n_cn} 条)

{cn_block}
"""


def chapter_of(a) -> str:
    """Path with numbers, as map.json can name it: CN keeps the number in label, JP inside title."""
    parts = []
    for p in a.get("path") or []:
        if p.get("label"):
            parts.append(f"{p['label']} {p.get('title_plain') or p.get('title') or ''}".strip())
        else:
            parts.append(re.sub(r"\s+", " ", p.get("title") or p.get("title_plain") or ""))
    return " / ".join(parts)


def articles(laws, chapter=None):
    """Articles of a law set (not deleted), restricted to `chapter` (a selector, may name a law) if given."""
    if chapter:
        return select_articles(laws, [chapter])
    return [a for lw in laws for a in lw.get("articles") or [] if not a.get("deleted")]


def render(a, with_chapter=True, law=None) -> str:
    """`law`: {law id: title} when bundles mix laws, so each article shows which law it belongs to."""
    lname = f"{short_title(law.get(a['id'].split(':')[1], ''))} " if law else ""
    head = f"### {lname}{a.get('label') or a['num']} {a.get('caption') or ''}".rstrip() + f"  `{a['id']}`"
    ch = chapter_of(a)
    return head + (f"\n({ch})" if with_chapter and ch else "") + "\n" + (a.get("text") or "").strip()


# ------------------------------------------------------------------ outline
def outline(law, detail: bool):
    groups = []
    for a in articles([law]):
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
            head = re.sub(r"\s+", "", a.get("text") or "")[:24]
            g["items"].append(f"{a.get('label')} {head}…")
    return groups


def first_article_text(law) -> str:
    """Opening of the first article (usually the purpose clause), for matching laws to laws."""
    arts = articles([law])
    return re.sub(r"\s+", "", arts[0].get("text") or "")[:120] if arts else ""


def cmd_outline(args):
    sides = load_sides(args.laws)
    multi = any(len(v) > 1 for v in sides.values())
    L = []
    if multi:
        L += ["# 法令群の一覧(法令どうしの大まかな対応を決める)", "",
              "map では法令を「法令ID」か「題名」で、章などを「題名:第二章」の形で書ける。", "",
              "| 国 | 法令 | 法令ID | 種類 | 条数 | 約トークン | 第1条の冒頭 |", "|---|---|---|---|---|---|---|"]
        for side, name in (("JP", "日本"), ("CN", "中国")):
            for _, law in sides[side]:
                arts = articles([law])
                L.append(f"| {name} | {law_title(law)} | {law_id(law)} | {(law.get('law') or {}).get('law_type') or '?'} | "
                         f"{len(arts)} | {sum(est_tokens(a.get('text') or '') for a in arts):,} | {first_article_text(law)}… |")
        L.append("")
    for side, name in (("JP", "日本"), ("CN", "中国")):
        for _, law in sides[side]:
            gs = outline(law, args.articles)
            total = sum(g["tokens"] for g in gs)
            L += [f"# {name}: {law_title(law)}({sum(g['count'] for g in gs)} 条、本文 約{total:,} トークン)"
                  + (f" 法令ID {law_id(law)}" if multi else ""), "",
                  "| 編・章・節 | 条の範囲 | 番号(map 用) | 条数 | 約トークン | 見出し・冒頭 |", "|---|---|---|---|---|---|"]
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
    af = args.articles_file or (str(Path(args.output).with_name("outline_articles.md")) if multi and args.output else None)
    if af:
        owner = {a["id"]: lw for _, lw in sides["CN"] for a in lw.get("articles") or []}
        A = ["# 中国の各条文の冒頭(章の名前だけでは map を決めにくい章を見るため)", "",
             "必要な章だけ読む。条文の全文は lawtool.py show で読む。"]
        for _, law in sides["CN"]:
            A += ["", f"## {law_title(law)}", compact_block(articles([law]), owner, 40)]
        Path(af).write_text("\n".join(A) + "\n", encoding="utf-8")
        print(f"[info] 中国の各条文の冒頭: {af}(約{est_tokens(chr(10).join(A)):,} トークン。章名で判断できない章だけ読む)",
              file=sys.stderr)


# ------------------------------------------------------------------ make
def bundle_plan(J, C, pools):
    """[(jp articles, cn pool)]: JP articles with the same pool are bundled together, in JP order."""
    order = {c["id"]: i for i, c in enumerate(C)}
    cmap = {c["id"]: c for c in C}
    out, index = [], {}
    for a in J:
        key = frozenset(pools[a["id"]])
        if key not in index:
            index[key] = len(out)
            out.append(([], sorted((cmap[c] for c in key), key=lambda c: order[c["id"]])))
        out[index[key]][0].append(a)
    return out


def compact_block(cs, owner, excerpt: int) -> str:
    """CN articles outside a pool, grouped by chapter, one line each: id, label, opening `excerpt` characters."""
    L, cur = [], None
    for c in cs:
        sel, disp = chapter_unit(c, owner[c["id"]])
        if disp != cur:
            cur = disp
            L += ["", f"#### {disp}"]
        L.append(f"- `{c['id']}` {c.get('label') or c['num']} {re.sub(r'\s+', '', c.get('text') or '')[:excerpt]}")
    return "\n".join(L).strip()


def rescue_bundles(JS, C, pools, owner, args, titles, multi, out=None, start=0):
    """Rescue bundles for the JP articles JS: each against the CN articles of C outside its pool (openings only).
    JP articles with the same pool share bundles of up to args.size. With `out`, the files are written."""
    order = {c["id"]: i for i, c in enumerate(C)}
    groups, index = [], {}
    for a in JS:
        rest = frozenset(c["id"] for c in C if c["id"] not in pools.get(a["id"], set()))
        if not rest:
            continue  # its pool was the whole CN scope: nothing outside to look at
        if rest not in index:
            index[rest] = len(groups)
            cmap = {c["id"]: c for c in C}
            groups.append(([], sorted((cmap[i] for i in rest), key=lambda c: order[c["id"]])))
        groups[index[rest]][0].append(a)
    bundles, k = [], start
    for js, cs in groups:
        cn_block = compact_block(cs, owner, args.excerpt)
        for i in range(0, len(js), args.size_rescue):
            k += 1
            part = js[i:i + args.size_rescue]
            name = f"rescue_{k:02d}"
            text = RESCUE_INSTRUCTIONS.format(bundle=name, top=args.top, excerpt=args.excerpt,
                                              answer=(out / f"{name}.answer.json") if out else f"{name}.answer.json",
                                              jp_example=part[0]["id"], cn_example=cs[0]["id"], n_jp=len(part), n_cn=len(cs),
                                              jp_block="\n\n".join(render(a, law=titles if multi else None) for a in part),
                                              cn_block=cn_block)
            if out:
                (out / f"{name}.md").write_text(text, encoding="utf-8")
            bundles.append({"name": name, "file": f"{name}.md", "answer": f"{name}.answer.json",
                            "unit": part[0]["id"].split(":")[1], "jp": [a["id"] for a in part],
                            "cn_pool": [c["id"] for c in cs],
                            "input_tokens": est_tokens(text), "output_tokens": OUT_PER_ARTICLE * len(part)})
    return bundles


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
    sides = load_sides(args.laws)
    jlaws, claws = [x for _, x in sides["JP"]], [x for _, x in sides["CN"]]
    multi = len(jlaws) > 1 or len(claws) > 1
    J, C = articles(jlaws, args.chapter_jp), articles(claws, args.chapter_cn)
    if not J or not C:
        sys.exit("比較対象の条文が 0 件です(--chapter 指定を確認)")
    if args.size < 1 or args.top < 1:
        sys.exit("--size と --top は 1 以上")
    groups = (load_json(args.map).get("groups") or []) if args.map else []
    if multi and not groups:
        sys.exit("法令群どうしの比較では map が必要です。bundle.py outline で法令と章を見て、"
                 "日本の法令(・章)ごとに対応しそうな中国の法令・章を map.json に書いてから make を実行してください")
    pools, warns = plan_pools(jlaws, claws, J, C, groups)
    for w in warns:
        print(f"[warn] {w}", file=sys.stderr)
    unmapped, excluded = unmapped_units(claws, C, groups, "cn") if groups else ([], [])
    split = args.split or ("law" if len(jlaws) > 1 else "none")
    owner = {a["id"]: lw for lw in jlaws + claws for a in lw.get("articles") or []}
    titles = {law_id(lw): law_title(lw) for lw in jlaws + claws}
    if split == "law":
        units = [(law_id(lw), law_title(lw), [a for a in J if a["id"].split(":")[1] == law_id(lw)]) for lw in jlaws]
        units = [u for u in units if u[2]]
    else:
        units = [("all", " + ".join(law_title(lw) for lw in jlaws), J)]
    out = Path(args.out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    olds = list(out.glob("bundle_*.answer.json"))
    if olds:
        print(f"[warn] {out} にある以前の答え {len(olds)} 件を消します(束を作り直すため)。判定済みの単位を残すなら別の --out-dir に make する",
              file=sys.stderr)
    for old in list(out.glob("bundle_*.md")) + olds:
        old.unlink()  # answers to earlier bundles must not pass as answers to these
    bundles, k, unit_rows = [], 0, []
    for uid, utitle, UJ in units:
        mine = []
        for js, cs in bundle_plan(UJ, C, pools):
            cn_block = "\n\n".join(render(a, law=titles if multi else None) for a in cs)
            for i in range(0, len(js), args.size):
                k += 1
                part = js[i:i + args.size]
                name = f"bundle_{k:02d}"
                text = INSTRUCTIONS.format(bundle=name, top=args.top, answer=out / f"{name}.answer.json",
                                           jp_example=part[0]["id"], cn_example=cs[0]["id"], n_jp=len(part), n_cn=len(cs),
                                           jp_block="\n\n".join(render(a, law=titles if multi else None) for a in part),
                                           cn_block=cn_block)
                (out / f"{name}.md").write_text(text, encoding="utf-8")
                b = {"name": name, "file": f"{name}.md", "answer": f"{name}.answer.json", "unit": uid,
                     "jp": [a["id"] for a in part], "cn_pool": [a["id"] for a in cs],
                     "input_tokens": est_tokens(text), "output_tokens": OUT_PER_ARTICLE * len(part)}
                bundles.append(b)
                mine.append(b)
        worst = rescue_bundles(UJ, C, pools, owner, args, titles, multi)  # if every JP article needed the rescue step
        unit_rows.append({"id": uid, "title": utitle, "jp_articles": len(UJ), "bundles": [b["name"] for b in mine],
                          "estimate": estimate(mine, args.subagent_overhead),
                          "rescue_upper_bound": estimate(worst, args.subagent_overhead)})
    est = estimate(bundles, args.subagent_overhead)
    unnarrowed = est_tokens("\n\n".join(render(a, law=titles if multi else None) for a in C)) * math.ceil(len(J) / args.size)
    warnings = []
    for u in unit_rows:
        t3 = u["estimate"]["tier3_self"]["input_tokens"]
        if t3 > args.warn_tokens:
            warnings.append(f"「{u['title']}」の束だけで約{t3:,} トークン(エージェント自身が1回の実行で読む量の下限)。"
                            f"目安 {args.warn_tokens:,} を超えています。この単位をさらに章で分ける(--chapter-jp を付け、別の --out-dir に make する)、"
                            "map を狭める、サブエージェントか埋め込み(系統A)を使う、のどれかをユーザーに提案すること")
    if est["tier2_subagents"]["input_tokens"] > args.warn_total:
        warnings.append(f"全体でサブエージェント 約{est['tier2_subagents']['input_tokens']:,} / エージェント自身 約{est['tier3_self']['input_tokens']:,} "
                        f"トークン。目安 {args.warn_total:,} を超えています。範囲を狭めるか埋め込みを準備することをユーザーに提案し、"
                        "了承なしに進めないこと")
    rel = lambda f: os.path.relpath(Path(f).resolve(), out)  # noqa: E731  (work/ can be moved as a whole)
    entry = lambda f, law: {"file": rel(f), "title": law_title(law), "law_id": law_id(law)}  # noqa: E731
    rescue_t3 = sum(u["rescue_upper_bound"]["tier3_self"]["input_tokens"] for u in unit_rows)
    rescue_t2 = sum(u["rescue_upper_bound"]["tier2_subagents"]["input_tokens"] for u in unit_rows)
    manifest = {"schema": MANIFEST, "kind": "bundles", "jp": [entry(f, x) for f, x in sides["JP"]],
                "cn": [entry(f, x) for f, x in sides["CN"]],
                "top": args.top, "size": args.size, "split": split, "map": groups, "units": unit_rows,
                "chapter_jp": args.chapter_jp, "chapter_cn": args.chapter_cn,
                "unmapped_cn": unmapped, "excluded_cn": excluded,
                "rescue": {"size": args.size_rescue, "excerpt": args.excerpt,
                           "upper_bound": {"tier2_input_tokens": rescue_t2, "tier3_input_tokens": rescue_t3}},
                "bundles": bundles, "estimate": est, "unnarrowed_cn_tokens": unnarrowed, "warnings": warnings}
    dump_json(manifest, out / "manifest.json")
    t2, t3 = est["tier2_subagents"], est["tier3_self"]
    print(json.dumps({"bundles": len(bundles), "jp_articles": len(J), "estimate": est,
                      "units": [{"id": u["id"], "title": u["title"], "bundles": len(u["bundles"]),
                                 "tier2_input_tokens": u["estimate"]["tier2_subagents"]["input_tokens"],
                                 "tier3_input_tokens": u["estimate"]["tier3_self"]["input_tokens"]} for u in unit_rows],
                      "warnings": warnings, "unnarrowed_cn_tokens": unnarrowed,
                      "unmapped_cn": [{"chapter": u["chapter"], "articles": u["articles"]} for u in unmapped],
                      "rescue_upper_bound": manifest["rescue"]["upper_bound"], "manifest": str(out / "manifest.json")},
                     ensure_ascii=False, indent=1))
    print(f"[info] 束 {len(bundles)} 個(日本 {len(J)} 条)。推定トークン(±30%):\n"
          f"  サブエージェント: 入力 約{t2['input_tokens']:,} / 出力 約{t2['output_tokens']:,}"
          f"(メインの文脈への追加 約{t2['main_context_tokens']:,})\n"
          f"  エージェント自身: 入力 約{t3['input_tokens']:,} / 出力 約{t3['output_tokens']:,}"
          f"(すべてメインの文脈に入る。以後のターンでも読み直されるので下限の目安)\n"
          f"  参考: 絞らなければ中国側の条文だけで 約{unnarrowed:,}", file=sys.stderr)
    if len(unit_rows) > 1:
        print("[info] 単位ごと(1単位ずつ別の実行で判定し、merge --unit で単位ごとの候補ファイルを作る):", file=sys.stderr)
        for u in unit_rows:
            e = u["estimate"]
            print(f"  {u['title']}({u['id']}): 束 {len(u['bundles'])} 個、サブエージェント 約{e['tier2_subagents']['input_tokens']:,}"
                  f" / エージェント自身 約{e['tier3_self']['input_tokens']:,}", file=sys.stderr)
    for w in warnings:
        print(f"[warn] トークンが多すぎます: {w}", file=sys.stderr)
    if unmapped:
        n = sum(u["articles"] for u in unmapped)
        print(f"[warn] map のどの組にも入っていない中国の編・章が {len(unmapped)} 個({n} 条)あります。これらの条文は束の候補に出ません。"
              "ユーザーに示し、組に加えるか、外す理由を {\"jp\": [], \"cn\": [...], \"note\": \"…\"} で map に書くこと:", file=sys.stderr)
        for u in unmapped[:30]:
            print(f"  {u['chapter']}({u['display']}、{u['first']}〜{u['last']}、{u['articles']} 条)", file=sys.stderr)
        if len(unmapped) > 30:
            print(f"  … ほか {len(unmapped) - 30} 個(manifest.json の unmapped_cn)", file=sys.stderr)
    if excluded:
        print(f"[info] 理由つきで外した中国の編・章: {len(excluded)} 個", file=sys.stderr)
    print(f"[info] 拾い直し(bundle.py rescue)の上限: サブエージェント 約{rescue_t2:,} / エージェント自身 約{rescue_t3:,} トークン"
          "(日本の全条文の確信度が低かった場合。実際は確信度 0.5 未満の条文だけなので、ふつうはずっと少ない)。"
          "束の推定と一緒にユーザーに示して了承を得る", file=sys.stderr)


def write_llm_md(out, path):
    """Markdown view of a flow-B candidates file (also after rescue)."""
    uid = out.get("unit")
    L = [f"# 対応候補: {out['jp']['title']} × {out['cn']['title']}(モデルの判定)", "",
         "モデルが条文を読んで選んだ候補。必ず両条文を読んで確定すること。中国側の「選ばれなかった条文」は、"
         "日本側に対応がない可能性がある(ただし束の候補プールに入っていた範囲でだけ)。"
         + ("「拾い直し」の印の候補は、map の外の条文の冒頭だけで選んだもの。" if out.get("rescue") else ""), "",
         "## 日本の各条文 → 中国の候補", ""]
    for r in out["jp_to_cn"]:
        mark = " (対応なし)" if r["no_clear_counterpart"] else ""
        L.append(f"- **{r['label']}** {r['caption'] or ''}{mark}: " +
                 "; ".join(f"{c['label']}({c['score']:.1f}{'、拾い直し' if c.get('rescued') else ''}: {c['why'] or ''})"
                           for c in r["candidates"]))
    L += ["", "## 中国側でどの日本の条文にも選ばれなかった条文", ""]
    L.append("(単位ごとの結果なので判定しない。ほかの単位の日本の法令が選ぶかもしれない)" if uid else
             "、".join(r["label"] for r in out["cn_to_jp"] if r["no_clear_counterpart"]) or "なし")
    Path(path).write_text("\n".join(L) + "\n", encoding="utf-8")


def llm_mutual(jp_to_cn, cn_to_jp):
    """Pairs that are each other's best candidate (by confidence; ties: the earlier listed)."""
    best_jp = {r["id"]: r["candidates"][0]["id"] for r in cn_to_jp if r["candidates"]}
    return [{"jp": r["id"], "jp_label": r["label"], "cn": r["candidates"][0]["id"], "cn_label": r["candidates"][0]["label"],
             "confidence": r["candidates"][0]["score"]}
            for r in jp_to_cn if r["candidates"] and best_jp.get(r["candidates"][0]["id"]) == r["id"]]


def collect_answers(d, man, bundles) -> dict:
    """Check the answer files of `bundles` and return {jp id: {no_counterpart, candidates}} (exits on problems)."""
    problems, rows = [], {}
    for b in bundles:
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
                problems.append(f"{b['answer']}: この束にない日本の条文 {jid}")
                continue
            if jid in got:
                problems.append(f"{b['answer']}: 日本の条文 {jid} の答えが2つあります")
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
                problems.append(f"{b['answer']}: 日本の条文 {jid} の答えがありません")
        rows.update(got)
    if problems:
        print("\n".join(f"[error] {x}" for x in problems), file=sys.stderr)
        sys.exit("答えのファイルを直すか、判定し直してから merge を再実行してください")
    return rows


# ------------------------------------------------------------------ merge
def cmd_merge(args):
    d = Path(args.dir)
    man = load_json(d / "manifest.json")
    if man.get("schema") != MANIFEST:
        sys.exit(f"{d}/manifest.json が {MANIFEST} ではありません(bundle.py make で作る)")
    ents = {k: (man[k] if isinstance(man[k], list) else [man[k]]) for k in ("jp", "cn")}  # 0.7.0 manifests: one law
    jlaws = [load_law(d / e["file"]) for e in ents["jp"]]
    claws = [load_law(d / e["file"]) for e in ents["cn"]]
    jidx = {a["id"]: a for lw in jlaws for a in lw.get("articles") or []}
    cidx = {a["id"]: a for lw in claws for a in lw.get("articles") or []}
    bundles = man["bundles"]
    if man.get("kind") == "rescue":
        return merge_rescue(d, man, args, jlaws, claws, jidx, cidx)
    uid = None
    if args.unit:
        law, rest = law_of_key(args.unit, jlaws)
        uid = law_id(law) if law and not rest else args.unit
        bundles = [b for b in bundles if b.get("unit") == uid]
        if not bundles:
            sys.exit(f"単位 {args.unit} の束がありません(manifest.json の units を見る)")
        if law and not rest:
            ents["jp"] = [e for e in ents["jp"] if e.get("law_id") == uid] or ents["jp"]
    rows = collect_answers(d, man, bundles)

    multi = len(jlaws) > 1 or len(claws) > 1
    titles = {law_id(lw): short_title(law_title(lw)) for lw in jlaws + claws}

    def lab(a):
        return (f"{titles.get(a['id'].split(':')[1], '')} " if multi else "") + (a.get("label") or a["num"])

    def excerpt(a):
        return re.sub(r"\s+", " ", a.get("text") or "")[:90]

    inverse = {}
    for jid, r in rows.items():
        for rank, c in enumerate(r["candidates"]):
            inverse.setdefault(c["cn"], []).append((jid, c["confidence"], rank, c["why"]))
    jp_to_cn, mutual = [], []
    for b in bundles:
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
    pooled = [cid for cid in dict.fromkeys(c for b in bundles for c in b["cn_pool"])]
    cn_to_jp = []
    for cid in pooled:
        hits = sorted(inverse.get(cid, []), key=lambda t: (-t[1], t[2]))
        cn_to_jp.append({"id": cid, "label": lab(cidx[cid]), "chapter": chapter_of(cidx[cid]), "excerpt": excerpt(cidx[cid]),
                         # with --unit, other JP laws may still pick this CN article: no verdict
                         "no_clear_counterpart": None if uid else not hits,
                         "candidates": [{"id": j, "label": lab(jidx[j]), "score": conf, "detail": {"confidence": conf},
                                         "why": why, "excerpt": excerpt(jidx[j])} for j, conf, _, why in hits]})
    def side(es, n):
        files = [str((d / e["file"]).resolve()) for e in es]
        return {"file": files[0], "files": files, "title": " + ".join(e["title"] for e in es), "articles": n}

    out = {"schema": SCHEMA, "jp": side(ents["jp"], len(jp_to_cn)), "cn": side(ents["cn"], len(pooled)),
           "unit": uid,
           "mode": "llm", "flow": "llm", "reader": args.reader, "rescue": None, "approach": None,
           "method": "モデルが条文を読んで選んだ候補(bundle.py、章で絞った束ごと)。score はモデルの確信度。候補であり確定ではない"
                     + (f"。単位 {uid} だけの結果: cn_to_jp と mutual_best はほかの単位の答えを含まない" if uid else ""),
           "embedding_model": None, "map": man.get("map"), "mutual_best": mutual,
           "jp_to_cn": jp_to_cn, "cn_to_jp": cn_to_jp}
    dump_json(out, args.output)
    if args.md:
        write_llm_md(out, args.md)
    print(f"[info] 日本 {len(jp_to_cn)} 条の候補を統合(対応なし {sum(r['no_clear_counterpart'] for r in jp_to_cn)} 条、"
          f"相互に最上位 {len(mutual)} 組)", file=sys.stderr)


def cmd_rescue(args):
    d = Path(args.dir)
    man = load_json(d / "manifest.json")
    if man.get("schema") != MANIFEST or man.get("kind") == "rescue":
        sys.exit(f"{d}/manifest.json は bundle.py make の束のフォルダのものを指定してください")
    rs = man.get("rescue") or {}
    args.size_rescue = args.size_rescue or rs.get("size") or 30
    args.excerpt = args.excerpt or rs.get("excerpt") or 40
    args.top = man.get("top", 3)
    jlaws = [load_law(d / e["file"]) for e in man["jp"]]
    claws = [load_law(d / e["file"]) for e in man["cn"]]
    multi = len(jlaws) > 1 or len(claws) > 1
    titles = {law_id(lw): law_title(lw) for lw in jlaws + claws}
    owner = {a["id"]: lw for lw in jlaws + claws for a in lw.get("articles") or []}
    jidx = {a["id"]: a for lw in jlaws for a in lw.get("articles") or []}
    C = articles(claws, man.get("chapter_cn"))
    pools = {j: set(b["cn_pool"]) for b in man["bundles"] for j in b["jp"]}
    cand = load_json(args.candidates)
    if cand.get("mode") != "llm":
        sys.exit("拾い直しは系統B(bundle.py merge の候補ファイル)用です。埋め込みの系統Aは全条文を比べているので要りません")
    weak = []
    for r in cand.get("jp_to_cn") or []:
        top = max((c.get("score") or 0 for c in r.get("candidates") or []), default=None)
        if r["id"] in pools and (top is None or top < args.threshold):
            weak.append(jidx[r["id"]])
    out = Path(args.out_dir).resolve()
    if out == d.resolve():
        sys.exit("--out-dir は束のフォルダとは別にしてください")
    out.mkdir(parents=True, exist_ok=True)
    if (out / "manifest.json").exists():
        prev = load_json(out / "manifest.json")
        if prev.get("kind") == "rescue" and \
                (out / prev["base"]["candidates"]).resolve() != Path(args.candidates).resolve():
            sys.exit(f"{out} は別の候補ファイル({prev['base']['candidates']})の拾い直しです。単位ごとに別の --out-dir "
                     "(work/rescue/<法令> など)にしてください")
    for old in list(out.glob("rescue_*.md")) + list(out.glob("rescue_*.answer.json")):
        old.unlink()
    bundles = rescue_bundles(weak, C, pools, owner, args, titles, multi, out=out)
    covered = {j for b in bundles for j in b["jp"]}
    whole_pool = [a["id"] for a in weak if a["id"] not in covered]
    est = estimate(bundles, args.subagent_overhead)
    units = {b["unit"] for b in bundles} | {a["id"].split(":")[1] for a in weak}
    bound = sum(u["rescue_upper_bound"]["tier3_self"]["input_tokens"] for u in man.get("units") or [] if u["id"] in units) \
        or sum(u["rescue_upper_bound"]["tier3_self"]["input_tokens"] for u in man.get("units") or [])
    rel = lambda f: os.path.relpath(Path(f).resolve(), out)  # noqa: E731
    manifest = {"schema": MANIFEST, "kind": "rescue", "jp": [{**e, "file": rel(d / e["file"])} for e in man["jp"]],
                "cn": [{**e, "file": rel(d / e["file"])} for e in man["cn"]], "top": args.top,
                "base": {"bundles": rel(d), "candidates": rel(args.candidates)}, "threshold": args.threshold,
                "excerpt": args.excerpt, "weak_jp": sorted(covered, key=[a["id"] for a in weak].index),
                "weak_jp_whole_pool": whole_pool, "bundles": bundles, "estimate": est,
                "upper_bound_tier3": bound}
    dump_json(manifest, out / "manifest.json")
    t2, t3 = est["tier2_subagents"], est["tier3_self"]
    print(json.dumps({"weak_jp_articles": len(weak), "bundles": len(bundles), "estimate": est,
                      "upper_bound_tier3": bound, "manifest": str(out / "manifest.json")}, ensure_ascii=False, indent=1))
    print(f"[info] 確信度 {args.threshold} 未満か候補なしの日本の条文 {len(weak)} 条のうち {len(covered)} 条 → 拾い直しの束 {len(bundles)} 個"
          + (f"(残り {len(whole_pool)} 条は候補プールが中国側全体だったので対象外)" if whole_pool else "") + "。推定トークン:\n"
          f"  サブエージェント: 入力 約{t2['input_tokens']:,} / エージェント自身: 入力 約{t3['input_tokens']:,}"
          f"(make で示した上限 約{bound:,})", file=sys.stderr)
    same = (args.size_rescue, args.excerpt) == (rs.get("size"), rs.get("excerpt"))
    if not same:
        print("[warn] --size / --excerpt が make のときと違うので、make で示した上限とは比べられません。"
              "推定をユーザーに示し、了承を得てから読むこと", file=sys.stderr)
    elif t3["input_tokens"] > bound * 1.05:  # answer paths differ in length between the two runs
        print("[warn] 了承を得た上限を超えています。推定をユーザーに示し、了承を得てから読むこと", file=sys.stderr)
    if not bundles:
        print("[info] 拾い直す条文はありません(候補プールが中国側全体だった条文は対象外)", file=sys.stderr)


def merge_rescue(d, man, args, jlaws, claws, jidx, cidx):
    """Add the rescue answers to the candidates file they came from (rescued candidates are marked)."""
    rows = collect_answers(d, man, man["bundles"])
    base = d / man["base"]["candidates"]
    cand = load_json(base)
    multi = len(jlaws) > 1 or len(claws) > 1
    titles = {law_id(lw): short_title(law_title(lw)) for lw in jlaws + claws}

    def lab(a):
        return (f"{titles.get(a['id'].split(':')[1], '')} " if multi else "") + (a.get("label") or a["num"])

    def excerpt(a):
        return re.sub(r"\s+", " ", a.get("text") or "")[:90]

    added = 0
    by_cn = {r["id"]: r for r in cand.get("cn_to_jp") or []}
    for r in cand.get("jp_to_cn") or []:
        got = rows.get(r["id"])
        if not got or not got["candidates"]:
            continue
        have = {c["id"] for c in r["candidates"]}
        for c in got["candidates"]:
            if c["cn"] in have:
                continue
            added += 1
            r["candidates"].append({"id": c["cn"], "label": lab(cidx[c["cn"]]), "score": c["confidence"],
                                    "detail": {"confidence": c["confidence"]}, "why": c["why"],
                                    "excerpt": excerpt(cidx[c["cn"]]), "rescued": True})
            row = by_cn.get(c["cn"])
            if row is None:
                row = {"id": c["cn"], "label": lab(cidx[c["cn"]]), "chapter": chapter_of(cidx[c["cn"]]),
                       "excerpt": excerpt(cidx[c["cn"]]), "no_clear_counterpart": None, "candidates": []}
                by_cn[c["cn"]] = row
                cand.setdefault("cn_to_jp", []).append(row)
            a = jidx[r["id"]]
            row["candidates"].append({"id": r["id"], "label": lab(a), "score": c["confidence"],
                                      "detail": {"confidence": c["confidence"]}, "why": c["why"],
                                      "excerpt": excerpt(a), "rescued": True})
            if row.get("no_clear_counterpart"):
                row["no_clear_counterpart"] = False
        r["candidates"].sort(key=lambda c: -(c.get("score") or 0))
        r["no_clear_counterpart"] = False
    for row in cand.get("cn_to_jp") or []:
        row["candidates"].sort(key=lambda c: -(c.get("score") or 0))
    cand["mutual_best"] = llm_mutual(cand.get("jp_to_cn") or [], cand.get("cn_to_jp") or [])
    cand.setdefault("cn", {})["articles"] = len(cand.get("cn_to_jp") or [])
    first = cand.get("rescue") is None
    cand["rescue"] = {"threshold": man.get("threshold"), "excerpt": man.get("excerpt"),
                      "jp_articles": len(man.get("weak_jp") or []), "bundles": len(man["bundles"]),
                      "added_candidates": added}
    if first:
        cand["method"] = (cand.get("method") or "") + "。確信度の低い条文は map の外の中国の条文(冒頭だけ)から拾い直した(rescued: true)"
    dump_json(cand, base if args.output == "-" else args.output)
    if args.md:
        write_llm_md(cand, args.md)
    print(f"[info] 拾い直し: 日本 {len(rows)} 条を判定、候補を {added} 件追加(rescued: true)", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    o = sub.add_parser("outline", help="chapter outline of both laws for the coarse narrowing")
    o.add_argument("laws", nargs="+", help="jcl-law files of both countries (side read from jurisdiction)")
    o.add_argument("--articles", action="store_true", help="also list the first characters of articles without captions")
    o.add_argument("-o", "--output")
    o.add_argument("--articles-file", help="write the openings of the CN articles here "
                                          "(default for law sets with -o: outline_articles.md next to it)")
    o.set_defaults(fn=cmd_outline)
    m = sub.add_parser("make", help="write bundles and print the token estimate")
    m.add_argument("laws", nargs="+", help="jcl-law files of both countries (side read from jurisdiction)")
    m.add_argument("--out-dir", required=True)
    m.add_argument("--map")
    m.add_argument("--size", type=int, default=10, help="JP articles per bundle")
    m.add_argument("--top", type=int, default=3)
    m.add_argument("--chapter-jp")
    m.add_argument("--chapter-cn")
    m.add_argument("--subagent-overhead", type=int, default=55000,
                   help="tokens one sub-agent spends besides the bundle (its own instructions and tools, re-read on "
                        "each of its turns). Measured about 55,000 for a Claude Code general-purpose sub-agent")
    m.add_argument("--split", choices=("law", "none"),
                   help="units judged in separate runs: one per JP law (default when there are several JP laws) or none")
    m.add_argument("--warn-tokens", type=int, default=150000,
                   help="warn when one unit's tier-3 reading (the lower bound) exceeds this")
    m.add_argument("--warn-total", type=int, default=1000000, help="warn when the whole tier-2 job exceeds this")
    m.add_argument("--size-rescue", type=int, default=30, help="JP articles per rescue bundle (for the upper bound)")
    m.add_argument("--excerpt", type=int, default=40, help="characters of each CN article shown in rescue bundles")
    m.set_defaults(fn=cmd_make)
    g = sub.add_parser("merge", help="check the answers and write a candidates file")
    g.add_argument("dir")
    g.add_argument("-o", "--output", default="-")
    g.add_argument("--md")
    g.add_argument("--unit", help="merge only this unit (a JP law id or title, see manifest units); the others may be unanswered")
    g.add_argument("--reader", choices=("subagent", "self"), help="who read the bundles (recorded in the candidates file)")
    g.set_defaults(fn=cmd_merge)
    r = sub.add_parser("rescue", help="re-check weak JP articles against the CN articles outside their pool")
    r.add_argument("dir", help="the bundles folder of make (its manifest.json)")
    r.add_argument("--candidates", required=True, help="the candidates file merge wrote for these bundles")
    r.add_argument("--out-dir", required=True)
    r.add_argument("--threshold", type=float, default=0.5, help="re-check JP articles whose best confidence is below this")
    r.add_argument("--size", dest="size_rescue", type=int, help="JP articles per rescue bundle (default: as in make)")
    r.add_argument("--excerpt", type=int, help="characters of each CN article (default: as in make)")
    r.add_argument("--subagent-overhead", type=int, default=55000)
    r.set_defaults(fn=cmd_rescue)
    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
