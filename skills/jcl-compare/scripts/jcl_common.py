"""Shared helpers for the jcl-compare skill (Japan-China law comparison).

Standard library only. Imported by normalize.py / align.py / verify.py / report.py.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path

LAW_SCHEMA = "jcl-law/0.1"
COMPARISON_SCHEMA = "jcl-comparison/0.1"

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
