#!/usr/bin/env python3
"""Read helpers for normalized jcl-law files.

  lawtool.py info   LAW.json                      # metadata + structure outline
  lawtool.py show   LAW.json 1 2-2 30:31 ...      # print articles by num (or full id)
  lawtool.py search LAW.json WORD [WORD...]       # find articles containing any word
                                                  # (simplified/Japanese kanji are unified)
  lawtool.py range  LAW.json 1 15                 # print articles 1..15 (top-level num)
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jcl_common import iter_articles, load_law, norm_text, num_sort_key  # noqa: E402
from kanji_map import to_common  # noqa: E402


def path_str(a):
    return " / ".join(p.get("title_plain") or p.get("title") or "" for p in a.get("path") or [])


def show(a):
    head = f"■ {a.get('label') or a['num']} {a.get('caption') or ''}  [{a['id']}]"
    if a.get("deleted"):
        head += " (削除)"
    print(head)
    print(f"  ({path_str(a)})")
    print(a.get("text") or "")
    print()


def search_hits(law, words, include_suppl=True):
    keys = [to_common(norm_text(w)) for w in words]
    for a in iter_articles(law, include_suppl=include_suppl):
        t = to_common(norm_text(a.get("text") or ""))
        found = [w for w, k in zip(words, keys) if k and k in t]
        if found:
            yield a, found


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    cmd, law = sys.argv[1], load_law(sys.argv[2])
    args = sys.argv[3:]
    arts = list(iter_articles(law, include_suppl=True))
    if cmd == "info":
        L, s, n = law["law"], law["source"], law.get("normalization", {})
        print(f"{L.get('title')} ({law['jurisdiction']}) 状態={L.get('status')} 公布={L.get('promulgation_date')} "
              f"この版の施行={L.get('version_effective_date')}")
        print(f"出典: {s.get('database')} {s.get('endpoint')} 取得={s.get('retrieved_at')}")
        print(f"条数: {n.get('article_count')}  warnings: {n.get('warnings')}")
        last = None
        for a in law.get("articles") or []:
            p = path_str(a)
            if p != last:
                print(f"  {a.get('label') or a['num']}〜  {p}")
                last = p
    elif cmd == "show":
        idx = {a["num"]: a for a in law.get("articles") or []}
        ids = {a["id"]: a for a in arts}
        for k in args:
            a = ids.get(k) or idx.get(k)
            if a:
                show(a)
            else:
                print(f"(見つかりません: {k})\n")
    elif cmd == "range":
        lo, hi = int(args[0]), int(args[1])
        for a in law.get("articles") or []:
            if lo <= num_sort_key(a["num"])[0] <= hi:
                show(a)
    elif cmd == "search":
        n = 0
        for a, found in search_hits(law, args):
            n += 1
            print(f"{a.get('label') or a['num']} [{a['id']}] {path_str(a)}  hit={found}")
        print(f"-- {n} 条")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
