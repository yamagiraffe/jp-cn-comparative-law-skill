"""Shared helpers for the jcl-compare skill (Japan-China law comparison).

Standard library only. Imported by normalize.py / align.py / verify.py / report.py.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import unicodedata
from pathlib import Path

LAW_SCHEMA = "jcl-law/0.1"
COMPARISON_SCHEMA = "jcl-comparison/0.2"
COMPARISON_SCHEMAS = ("jcl-comparison/0.1", COMPARISON_SCHEMA)   # 0.1 = one law per country
SIDES = ("JP", "CN")
# law_type values of statutes (法律レベル). Other types (政令・省令・行政法规・部门规章 …) are
# subordinate legislation, which law sets do not include for now.
STATUTE_TYPES = {"JP": {"Act", "Constitution", "法律", "憲法"}, "CN": {"法律", "宪法", "法律解释", "有关法律问题和重大问题的决定"}}

# ---------------------------------------------------------------- report language
# Language of the source text on each side. A quote needs a reference
# translation when its side's language differs from the report language.
SOURCE_LANG = {"JP": "ja", "CN": "zh"}
DEFAULT_REPORT_LANG = "ja"   # comparisons written before report_language existed


def report_lang(comp: dict) -> str:
    """BCP 47 tag from comparison.report_language, reduced to its primary subtag
    ('zh-CN' -> 'zh', 'EN_us' -> 'en'). Missing -> 'ja' (older comparisons)."""
    tag = comp.get("report_language")
    if not isinstance(tag, str) or not tag.strip():
        return DEFAULT_REPORT_LANG
    return re.split(r"[-_]", tag.strip().lower(), maxsplit=1)[0]


_TRADITIONAL = re.compile(r"^zh[-_](hant|tw|hk|mo)\b", re.I)


def label_lang(comp: dict) -> str:
    """Key for report_labels.json. Like report_lang, but Traditional Chinese
    (zh-Hant / zh-TW / zh-HK / zh-MO) gets its own key, which has no built-in
    labels (the zh labels are Simplified), so report.py falls back."""
    tag = comp.get("report_language")
    if isinstance(tag, str) and _TRADITIONAL.match(tag.strip()):
        return "zh-hant"
    return report_lang(comp)


def needs_translation(side: str, lang: str) -> bool:
    return SOURCE_LANG.get(side) != lang


def field(d: dict, key: str, lang: str = DEFAULT_REPORT_LANG):
    """Read a free-text field written in the report language. New name first
    (summary / topic / translation); the older *_ja name only counts when the
    report language is Japanese (otherwise it is Japanese text in the wrong place)."""
    v = d.get(key)
    if v not in (None, "") or lang != "ja":
        return v
    return d.get(key + "_ja")

# ---------------------------------------------------------------- numerals
_DIGITS = {"〇": 0, "零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5,
           "六": 6, "七": 7, "八": 8, "九": 9}
_UNITS = {"十": 10, "百": 100, "千": 1000}


def kanji_to_int(s: str) -> int | None:
    """'百二十三' -> 123, '十' -> 10, '二〇' -> 20 (positional), '12' -> 12."""
    s = unicodedata.normalize("NFKC", s).strip()
    if not s:
        return None
    if s.isdigit():
        return int(s)
    if all(c in _DIGITS for c in s):  # positional form such as 二〇二六
        return int("".join(str(_DIGITS[c]) for c in s))
    total, cur = 0, 0
    for c in s:
        if c in _DIGITS:
            cur = _DIGITS[c]
        elif c in _UNITS:
            total += (cur or 1) * _UNITS[c]
            cur = 0
        else:
            return None
    return total + cur


def label_to_num(label: str) -> str | None:
    """Article label -> normalized num.

    '第二条の二' -> '2-2', '第十条之一' -> '10-1', '第3条' -> '3',
    '第二条の二の三' -> '2-2-3'.
    """
    m = re.match(r"^第(.+?)条((?:[の之][一二三四五六七八九十百〇零0-9０-９]+)*)", label)
    if not m:
        return None
    head = kanji_to_int(m.group(1))
    if head is None:
        return None
    parts = [str(head)]
    for b in re.findall(r"[の之]([一二三四五六七八九十百〇零0-9０-９]+)", m.group(2)):
        v = kanji_to_int(b)
        if v is None:
            return None
        parts.append(str(v))
    return "-".join(parts)


def num_sort_key(num: str):
    out = []
    for p in re.split(r"[-:]", str(num)):
        out.append(int(p) if p.isdigit() else 10**9)
    return out


# ---------------------------------------------------------------- text
_PUNCT = str.maketrans({
    "，": "、", ",": "、", "；": ";", "：": ":", "（": "(", "）": ")",
    "“": "「", "”": "」", "‘": "『", "’": "』", "〔": "(", "〕": ")",
    "．": "。", "｡": "。",
})


def norm_text(s: str) -> str:
    """Normalization used ONLY for matching/verification, never for display."""
    s = unicodedata.normalize("NFKC", s or "")
    s = s.translate(_PUNCT)
    s = re.sub(r"\s+", "", s)
    return s


def sha256(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def article_text(article: dict) -> str:
    """Flatten an article (paragraphs > items > subitems) into display text."""
    lines = []

    def items(xs, depth):
        for it in xs or []:
            label = it.get("label") or ""
            lines.append(("  " * depth) + (label + " " if label else "") + (it.get("text") or ""))
            items(it.get("subitems"), depth + 1)

    for p in article.get("paragraphs") or []:
        lines.append(p.get("text") or "")
        items(p.get("items"), 1)
    return "\n".join(l for l in lines if l.strip())


def iter_articles(law: dict, include_suppl: bool = False):
    for a in law.get("articles") or []:
        yield a
    if include_suppl:
        for s in law.get("supplementary") or []:
            for a in s.get("articles") or []:
                yield a


def path_matches(article: dict, needle: str | None) -> bool:
    """True if `needle` names one of the article's parts/chapters/sections.

    Matches the number label ("第二章"), the title ("劳动合同的订立"), the plain title,
    or label + title, ignoring whitespace, so "第二章", "总则" and "第一编 总则" all work on
    both JP paths (number inside title) and CN paths (number in label)."""
    if not needle:
        return True
    key = re.sub(r"\s+", "", needle)
    # A bare number label ("第二章") names that chapter only: not 第二章の二 (JP) and not "第十二章".
    numkey = re.fullmatch(r"第[0-9０-９一二三四五六七八九十百千〇零两]+[編编章節节款目]", key)
    for p in article.get("path") or []:
        label, title, plain = (re.sub(r"\s+", "", p.get(k) or "") for k in ("label", "title", "title_plain"))
        if numkey:
            if label == key or re.match(re.escape(key) + r"(?![の之0-9０-９一二三四五六七八九十百千〇零两])", title):
                return True
            continue
        if any(key in x for x in (label, title, plain, label + title, label + plain) if x):
            return True
    return False


def load_json(path: str | Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def dump_json(obj, path: str | Path | None):
    text = json.dumps(obj, ensure_ascii=False, indent=2)
    if path in (None, "-"):
        print(text)
    else:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(text + "\n", encoding="utf-8")


def article_index(law: dict) -> dict:
    """id -> article, including supplementary provisions."""
    return {a["id"]: a for a in iter_articles(law, include_suppl=True) if a.get("id")}


def ref_label(law: dict, article: dict) -> str:
    title = (law.get("law") or {}).get("title") or ""
    return f"{title} {article.get('label') or article.get('num')}"


def load_law(path: str | Path) -> dict:
    """Load a jcl-law file; run normalize.enrich on the fly if it was not normalized yet."""
    doc = load_json(path)
    if "normalization" not in doc or any("id" not in a for a in doc.get("articles") or []):
        from normalize import enrich  # local import to avoid a cycle
        doc, _, _ = enrich(doc)
    return doc


# ---------------------------------------------------------------- law sets
# jcl-comparison/0.2 lets each side hold several laws (a "law set"). Article ids
# already carry the law id (JP:<law_id>:art<num>), so they stay unique across a set.

def law_entries(comp: dict, side: str) -> list[dict]:
    """comparison.laws[side] as a list of entries ({"file": ..., ...}).
    jcl-comparison/0.1 has a single object there; it counts as a set of one."""
    v = (comp.get("laws") or {}).get(side)
    if v is None:
        return []
    return [v] if isinstance(v, dict) else [x for x in v if isinstance(x, dict)] if isinstance(v, list) else []


def resolve(base: Path, f: str) -> Path:
    return (base / f) if f and not Path(f).is_absolute() else Path(f or "")


def law_id(law: dict) -> str:
    return str((law.get("source") or {}).get("law_id") or "")


def law_title(law: dict) -> str:
    return str((law.get("law") or {}).get("title") or "")


def is_statute(law: dict) -> bool:
    t = (law.get("law") or {}).get("law_type")
    return t is None or t in STATUTE_TYPES.get(law.get("jurisdiction"), set())


def short_title(title: str) -> str:
    """'中华人民共和国劳动合同法' -> '劳动合同法' (for labels; the full title stays in the law table)."""
    return re.sub(r"^中华人民共和国", "", title or "")


def article_law_id(aid: str) -> str:
    """'JP:405AC0000000091:art3' -> '405AC0000000091'."""
    parts = str(aid).split(":")
    return parts[1] if len(parts) >= 3 else ""


def law_of_key(key: str, laws: list[dict]):
    """Split a law-qualified selector into (law or None, rest).

    'LAWID' or 'TITLE' -> (that law, ''), 'LAWID:第二章' / 'TITLE:10-14' -> (that law, '第二章' / '10-14'),
    anything else -> (None, key), i.e. the selector applies to every law of the side.
    Titles are compared without whitespace; the '中华人民共和国' prefix may be left out."""
    key = str(key).strip()
    head, sep, rest = key.partition(":")
    for cand, tail in ((key, ""), (head, rest) if sep else (None, None)):
        if cand is None:
            continue
        c = re.sub(r"\s+", "", cand)
        for law in laws:
            t = re.sub(r"\s+", "", law_title(law))
            if c and c in (law_id(law), t, short_title(t)):
                return law, tail.strip()
    return None, key


def selects(a: dict, key: str) -> bool:
    """Does one selector (no law part) pick article `a`?  '16' / '14-2' (one article), '10-14' (range of
    top-level numbers), or a part / chapter / section name or number ('第二章', '总则'; '第二编/第一章'
    when a chapter number repeats in every part of a code)."""
    key = str(key).strip()
    if not key:
        return True
    if str(a.get("num")) == key:
        return True
    m = re.fullmatch(r"(\d+)\s*-\s*(\d+)", key)
    if m and int(m.group(1)) <= int(m.group(2)):
        t = re.match(r"\d+", str(a.get("num") or ""))
        return bool(t) and int(m.group(1)) <= int(t.group()) <= int(m.group(2))
    if re.fullmatch(r"[\d\s:-]+", key):
        return False
    if "/" in key:  # "第二编/第一章": every level must match (a chapter number alone matches it in every part)
        return all(path_matches(a, part) for part in key.split("/") if part.strip())
    return path_matches(a, key)


def select_articles(laws: list[dict], keys, include_deleted: bool = False) -> list[dict]:
    """Articles of a law set picked by any of `keys` (law-qualified selectors, see law_of_key), in set order."""
    picked = set()
    for k in keys or []:
        law, rest = law_of_key(k, laws)
        for lw in ([law] if law else laws):
            for a in lw.get("articles") or []:
                if (include_deleted or not a.get("deleted")) and selects(a, rest):
                    picked.add(a["id"])
    return [a for lw in laws for a in lw.get("articles") or [] if a["id"] in picked]


def unknown_law_keys(keys, laws: list[dict]) -> list[str]:
    """Selectors of the form 'X:...' whose X looks like a law id / title but names no law of the set."""
    bad = []
    for k in keys or []:
        law, rest = law_of_key(k, laws)
        head = str(k).split(":", 1)[0]
        if law is None and ":" in str(k) and not re.fullmatch(r"[\d\s-]+", head):
            bad.append(str(k))
        elif law is None and re.search(r"(法|法律|法典|条例|规定|办法|規則|令)$", str(k).strip()) \
                and not select_articles(laws, [k]):
            bad.append(str(k))  # looks like a law title, but no law of the set and no chapter has that name
    return bad


def load_sides(paths) -> dict:
    """Load jcl-law files and sort them by jurisdiction: {"JP": [(path, law), ...], "CN": [...]}.
    The order of the files on the command line is kept within a side."""
    out = {s: [] for s in SIDES}
    for p in paths:
        law = load_law(p)
        side = law.get("jurisdiction")
        if side not in out:
            raise SystemExit(f"{p}: jurisdiction が JP / CN ではありません(jcl-law ファイルを指定)")
        if any(law_id(law) == law_id(x) for _, x in out[side]):
            raise SystemExit(f"{p}: {law_title(law)} が2回指定されています(版違いも含め、1つの法令は1回だけ)")
        out[side].append((str(p), law))
    for s in SIDES:
        if not out[s]:
            raise SystemExit(f"{s} の法令ファイルがありません(日本と中国の jcl-law ファイルを1つ以上ずつ指定)")
    return out


def plan_pools(jlaws: list[dict], claws: list[dict], J: list[dict], C: list[dict], groups) -> tuple[dict, list[str]]:
    """Candidate pool for each JP article from a coarse map (law map / map.json groups).

    groups: [{"jp": [selector, ...], "cn": [selector, ...]}, ...]; selectors as in select_articles
    (law id or title, optionally ':' + chapter / number / range). A group with "jp": [] only records
    CN chapters left out on purpose (see unmapped_units); it adds nothing to any pool. A JP article in several groups gets
    the union of their CN articles; JP articles in no group get the whole of C.
    Returns ({jp id: set of cn ids}, warnings). Raises SystemExit on a group that picks no CN article."""
    jset, cset = {a["id"] for a in J}, {a["id"] for a in C}
    pools, warns = {a["id"]: set() for a in J}, []
    for i, g in enumerate(groups or []):
        if not isinstance(g, dict):
            raise SystemExit(f"map の groups[{i}] は {{\"jp\": [...], \"cn\": [...]}} の形で書いてください")
        for side, k, laws in (("日本", "jp", jlaws), ("中国", "cn", claws)):
            bad = unknown_law_keys(g.get(k), laws)
            if bad:
                raise SystemExit(f"map の groups[{i}].{k} に、指定した{side}の法令にない法令があります: {bad}")
        js = [a["id"] for a in select_articles(jlaws, g.get("jp")) if a["id"] in jset]
        cs = {a["id"] for a in select_articles(claws, g.get("cn")) if a["id"] in cset}
        if "jp" in g and not g.get("jp"):  # {"jp": [], "cn": [...], "note": ...}: chapters left out on purpose
            if not (g.get("note") or "").strip():
                warns.append(f"map の groups[{i}] は日本側が空です。外した理由を note に書く(書かないと外したことにならない)")
            continue
        if not js:
            warns.append(f"map の groups[{i}] に当たる日本の条文がありません: {g.get('jp')}")
            continue
        if not cs:
            raise SystemExit(f"map の groups[{i}] に当たる中国の条文がありません: {g.get('cn')}"
                             "(outline の「法令」「編・章・節」「番号」の値で書く)")
        for j in js:
            pools[j] |= cs
    rest = [j for j in pools if not pools[j]]
    if rest and groups:
        warns.append(f"map に入っていない日本の条文 {len(rest)} 条は、中国側の対象範囲全体と比べます")
    for j in rest:
        pools[j] = set(cset)
    return pools, warns


def est_tokens(text: str) -> int:
    """Rough token count: CJK and other non-ASCII characters ~1 token each, ASCII ~4 characters per token."""
    non_ascii = sum(1 for ch in text if ord(ch) > 127)
    ascii_ = sum(1 for ch in text if ord(ch) <= 127 and not ch.isspace())
    return non_ascii + math.ceil(ascii_ / 4)


# ------------------------------------------------------------------ chapter-level units (law map coverage)
CHAPTER_LEVELS = ("part", "subpart", "chapter")   # 編・分編・章; sections (節) and below are folded into their chapter
JP_UNIT_NUM = re.compile(r"第[0-9０-９一二三四五六七八九十百千]+[編章](?:の[一二三四五六七八九十]+)?")


def chapter_unit(a: dict, law: dict) -> tuple[str, str]:
    """(selector, display) of the chapter-level unit an article belongs to.

    The selector is law-qualified and works in map.json / law_map ("生态环境法典:第二编/第三分编/第八章",
    "大気汚染防止法:第二章の二"); an article outside any chapter gets the law title alone."""
    title = short_title(law_title(law))
    labels, shown = [], []
    for p in a.get("path") or []:
        if p.get("level") not in CHAPTER_LEVELS:
            continue
        t = re.sub(r"\s+", " ", p.get("title") or "").strip()
        label = (p.get("label") or "").strip()
        if not label:
            m = JP_UNIT_NUM.match(re.sub(r"\s+", "", t))
            label = m.group() if m else re.sub(r"\s+", "", p.get("title_plain") or t)
        labels.append(label)
        shown.append(t if t.startswith(label) else f"{label} {p.get('title_plain') or t}".strip())
    if not labels:
        return title, title
    return f"{title}:{'/'.join(labels)}", f"{title} {' / '.join(shown)}"


def units_of(laws: list[dict], arts: list[dict]) -> list[dict]:
    """Chapter-level units of `arts` in law order: [{"chapter", "display", "ids", "first", "last"}]."""
    owner = {a["id"]: lw for lw in laws for a in lw.get("articles") or []}
    out, index = [], {}
    for a in arts:
        sel, disp = chapter_unit(a, owner[a["id"]])
        if sel not in index:
            index[sel] = len(out)
            out.append({"chapter": sel, "display": disp, "ids": [], "first": a.get("label") or a.get("num")})
        u = out[index[sel]]
        u["ids"].append(a["id"])
        u["last"] = a.get("label") or a.get("num")
    return out


def exclusion_groups(groups) -> list[dict]:
    """map / law_map entries that leave chapters out on purpose: {"jp": [], "cn": [...], "note": "why"}."""
    return [g for g in groups or [] if isinstance(g, dict) and "jp" in g and not g.get("jp") and g.get("cn")]


def unmapped_units(laws: list[dict], arts: list[dict], groups, k: str = "cn") -> tuple[list[dict], list[dict]]:
    """Chapter-level units of `arts` that no group of the map names on side `k`.

    Returns (unmapped, excluded): excluded = units left out by an exclusion group with a note
    (not warned about); unmapped = the rest. Each unit: {"chapter", "display", "articles", "first", "last"}."""
    covered, excluded_ids, notes = set(), set(), {}
    for g in groups or []:
        if not isinstance(g, dict):
            continue
        ids = {a["id"] for a in select_articles(laws, g.get(k))}
        if g in exclusion_groups(groups) and (g.get("note") or "").strip():
            excluded_ids |= ids
            for i in ids:
                notes.setdefault(i, g["note"].strip())
        elif g.get("jp") or k == "jp":
            covered |= ids
    unmapped, excluded, full = [], [], {}
    units = units_of(laws, arts)
    for u in units:
        rest = [i for i in u["ids"] if i not in covered]
        if not rest:
            continue
        row = {"chapter": u["chapter"], "display": u["display"], "articles": len(rest), "first": u["first"], "last": u["last"]}
        if all(i in excluded_ids for i in rest):
            excluded.append({**row, "note": notes[rest[0]]})
        else:
            unmapped.append(row)
            full[u["chapter"]] = len(rest) == len(u["ids"])
    return collapse_units(unmapped, units, full), excluded


def collapse_units(rows: list[dict], units: list[dict], full: dict) -> list[dict]:
    """Show a whole part / subpart once when every chapter in it is entirely unmapped
    ("生态环境法典:第三编" instead of its ten chapters). Picks the widest such prefixes."""
    def prefixes(sel):
        law, _, path = sel.partition(":")
        parts = path.split("/") if path else []
        return [f"{law}:{'/'.join(parts[:n])}" for n in range(1, len(parts))]

    under = {}
    for u in units:
        for p in prefixes(u["chapter"]):
            under.setdefault(p, []).append(u["chapter"])
    for u in units:  # articles directly under a part (no chapter) belong to that part too
        if u["chapter"] in under:
            under[u["chapter"]].insert(0, u["chapter"])
    whole = {p for p, kids in under.items() if len(kids) > 1 and all(full.get(k) for k in kids)}
    by_sel = {r["chapter"]: r for r in rows}
    out, done = [], set()
    for r in rows:
        top = next((p for p in prefixes(r["chapter"]) + [r["chapter"]] if p in whole), None)
        if top is None:
            out.append(r)
        elif top not in done:
            done.add(top)
            ks = [by_sel[k] for k in under[top]]
            depth = top.count("/") + 1
            out.append({"chapter": top, "display": " / ".join(ks[0]["display"].split(" / ")[:depth]),
                        "articles": sum(k["articles"] for k in ks), "first": ks[0]["first"], "last": ks[-1]["last"]})
    return out
