#!/usr/bin/env python3
"""Normalize fetched JP / CN law data into the common jcl-law/0.1 format.

Accepted inputs (auto-detected):
  * jcl-law/0.1 JSON produced by the fetch skills      -> validated + enriched
  * e-Gov法令API v2 law_data JSON (has "law_full_text") -> converted
  * e-Gov standard law XML (<Law>...</Law>)            -> converted
  * Chinese statute plain text (第一章/第一条 ...)        -> parsed (--format cn-text)

Enrichment adds to every article: id, text (flattened display text), sha256,
char_count. Original wording is never modified.

Usage:
  normalize.py INPUT [-o OUT.json] [--format auto|jcl|egov-json|egov-xml|cn-text]
               [--title ... --law-id ... --endpoint ... --retrieved-at ...
                --promulgation-date ... --effective-date ... --status ... --issuing-body ...]
Exit code 0 = ok, 2 = errors (file still written when possible), warnings go to
"normalization.warnings" and stderr.
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jcl_common import (LAW_SCHEMA, article_text, dump_json, iter_articles,  # noqa: E402
                        kanji_to_int, label_to_num, load_json, num_sort_key, sha256)

TOOL_VERSION = "0.1.0"
STATUS_VALUES = {"in_force", "not_yet_in_force", "amended", "repealed", "unknown"}
CN_SXX = {"1": "repealed", "2": "amended", "3": "in_force", "4": "not_yet_in_force"}
LEVELS = {"编": "part", "分编": "subpart", "章": "chapter", "节": "section",
          "編": "part", "節": "section", "款": "subsection", "目": "division"}

# ======================================================= e-Gov (JSON / XML)
EGOV_LEVEL = {"Part": "part", "Chapter": "chapter", "Section": "section",
              "Subsection": "subsection", "Division": "division"}


def xml_to_node(el: ET.Element) -> dict:
    children = []
    if el.text and el.text.strip():
        children.append(el.text)
    for c in el:
        children.append(xml_to_node(c))
        if c.tail and c.tail.strip():
            children.append(c.tail)
    return {"tag": el.tag, "attr": dict(el.attrib), "children": children}


def node_text(n) -> str:
    """Concatenate text, skipping ruby readings (<Rt>)."""
    if isinstance(n, str):
        return n
    if n.get("tag") == "Rt":
        return ""
    return "".join(node_text(c) for c in n.get("children", []))


def kids(n, tag=None):
    return [c for c in n.get("children", []) if isinstance(c, dict) and (tag is None or c["tag"] == tag)]


def first(n, tag):
    k = kids(n, tag)
    return k[0] if k else None


def sentence_text(n) -> str:
    """Text of a *Sentence container: Sentence(s) and Column(s)."""
    if n is None:
        return ""
    cols = kids(n, "Column")
    if cols:
        return "　".join(sentence_text(c) for c in cols)
    sents = kids(n, "Sentence")
    if sents:
        return "".join(node_text(s) for s in sents)
    return node_text(n)


def egov_items(parent, level=0) -> list:
    tag = "Item" if level == 0 else f"Subitem{level}"
    out = []
    for it in kids(parent, tag):
        title_tag = "ItemTitle" if level == 0 else f"Subitem{level}Title"
        sent_tag = "ItemSentence" if level == 0 else f"Subitem{level}Sentence"
        label = node_text(first(it, title_tag) or {"children": []}).strip()
        num = it["attr"].get("Num", "").replace("_", "-")
        entry = {"num": num, "label": label, "text": sentence_text(first(it, sent_tag)).strip()}
        subs = egov_items(it, level + 1)
        if subs:
            entry["subitems"] = subs
        out.append(entry)
    return out


def egov_article(a) -> dict:
    num = a["attr"].get("Num", "").replace("_", "-")
    label = node_text(first(a, "ArticleTitle") or {"children": []}).strip()
    caption = node_text(first(a, "ArticleCaption") or {"children": []}).strip() or None
    paras = []
    for p in kids(a, "Paragraph"):
        paras.append({
            "num": p["attr"].get("Num", str(len(paras) + 1)),
            "text": sentence_text(first(p, "ParagraphSentence")).strip(),
            "items": egov_items(p),
        })
    deleted = a["attr"].get("Delete") == "true" or (
        len(paras) == 1 and paras[0]["text"] in ("削除", "削除。") and not paras[0]["items"])
    return {"num": num, "label": label or None, "caption": caption, "path": [],
            "paragraphs": paras, "deleted": bool(deleted)}


def egov_walk(n, path, out):
    for c in kids(n):
        tag = c["tag"]
        if tag == "Article":
            art = egov_article(c)
            art["path"] = list(path)
            out.append(art)
        elif tag in EGOV_LEVEL:
            title = node_text(first(c, tag + "Title") or {"children": []}).strip()
            egov_walk(c, path + [{"level": EGOV_LEVEL[tag], "num": c["attr"].get("Num", "").replace("_", "-"),
                                  "title": re.sub(r"^第.+?[編章節款目]\s*", "", title) or title}], out)


def egov_law(law_node: dict, meta: dict) -> dict:
    body = first(law_node, "LawBody") or law_node
    title = node_text(first(body, "LawTitle") or {"children": []}).strip()
    law_num = node_text(first(law_node, "LawNum") or {"children": []}).strip()
    main = first(body, "MainProvision") or body
    articles = []
    egov_walk(main, [], articles)
    if not articles:  # laws without Article elements (rare): treat paragraphs as one article
        paras = [{"num": p["attr"].get("Num", "1"), "text": sentence_text(first(p, "ParagraphSentence")).strip(),
                  "items": egov_items(p)} for p in kids(main, "Paragraph")]
        if paras:
            articles.append({"num": "1", "label": None, "caption": None, "path": [], "paragraphs": paras, "deleted": False})
    suppl = []
    for s in kids(body, "SupplProvision"):
        label = node_text(first(s, "SupplProvisionLabel") or {"children": []}).strip()
        amend = s["attr"].get("AmendLawNum")
        if amend:
            label = f"{label}({amend})"
        arts = []
        egov_walk(s, [], arts)
        if not arts:
            paras = [{"num": p["attr"].get("Num", "1"), "text": sentence_text(first(p, "ParagraphSentence")).strip(),
                      "items": egov_items(p)} for p in kids(s, "Paragraph")]
            arts = [{"num": "1", "label": None, "caption": None, "path": [], "paragraphs": paras, "deleted": False}] if paras else []
        suppl.append({"label": label, "amend_law_num": amend, "articles": arts})
    law = {
        "title": meta.get("title") or title,
        "law_number": meta.get("law_number") or law_num or None,
        "law_type": meta.get("law_type") or law_node.get("attr", {}).get("LawType"),
        "promulgation_date": meta.get("promulgation_date"),
        "version_effective_date": meta.get("version_effective_date"),
        "last_amended_by": meta.get("last_amended_by"),
        "status": meta.get("status") or "unknown",
        "issuing_body": meta.get("issuing_body"),
    }
    return {"law": law, "articles": articles, "supplementary": suppl}


def from_egov_json(d: dict, args) -> dict:
    lf = d["law_full_text"]
    info = d.get("law_info") or {}
    rev = d.get("revision_info") or {}
    meta = cli_meta(args)
    meta.setdefault("title", rev.get("law_title"))
    meta.setdefault("law_number", info.get("law_num"))
    meta.setdefault("law_type", info.get("law_type"))
    meta.setdefault("promulgation_date", info.get("promulgation_date"))
    meta.setdefault("version_effective_date", rev.get("amendment_enforcement_date"))
    meta.setdefault("last_amended_by", rev.get("amendment_law_title"))
    st = rev.get("current_revision_status") or rev.get("repeal_status")
    meta.setdefault("status", {"CurrentEnforced": "in_force", "UnEnforced": "not_yet_in_force",
                               "PreviousEnforced": "amended", "Repeal": "repealed"}.get(st, "unknown"))
    meta = {k: v for k, v in meta.items() if v}
    doc = egov_law(lf, meta)
    doc["source"] = {
        "database": "e-Gov法令API v2", "endpoint": args.endpoint, "retrieved_at": args.retrieved_at,
        "law_id": info.get("law_id") or args.law_id, "revision_id": rev.get("law_revision_id"),
        "format": "json",
    }
    return finish(doc, "JP", "ja")


def from_egov_xml(text: str, args) -> dict:
    root = ET.fromstring(text)
    law_el = root if root.tag == "Law" else root.find(".//Law")
    if law_el is None:
        raise SystemExit("XML に <Law> 要素がありません")
    doc = egov_law(xml_to_node(law_el), {k: v for k, v in cli_meta(args).items() if v})
    doc["source"] = {"database": "e-Gov法令API", "endpoint": args.endpoint, "retrieved_at": args.retrieved_at,
                     "law_id": args.law_id, "revision_id": None, "format": "xml"}
    return finish(doc, "JP", "ja")


# ======================================================= Chinese plain text
CN_NUM = r"[一二三四五六七八九十百千零〇两0-9０-９]+"
RE_HEAD = re.compile(rf"^第({CN_NUM})(分编|编|章|节)\s*(.*)$")
RE_ART = re.compile(rf"^(第({CN_NUM})条(?:之({CN_NUM}))?)[\s　]*(.*)$")
RE_ITEM = re.compile(r"^([（(]([一二三四五六七八九十百]+)[）)])\s*(.*)$")
RE_SUBITEM = re.compile(r"^(([0-9０-９]+)[\.．、])\s*(.*)$")


def parse_cn_text(text: str, args) -> dict:
    lines = [l.strip().replace("　", " ").strip() for l in text.splitlines()]
    lines = [l for l in lines if l]
    first_art = next((i for i, l in enumerate(lines) if RE_ART.match(l)), None)
    if first_art is None:
        raise SystemExit("「第X条」の行が見つかりません")
    # The real structure headings are the contiguous heading lines right before
    # the first article; everything earlier is title / 目录 / 题注.
    start = first_art
    while start > 0 and RE_HEAD.match(lines[start - 1]):
        start -= 1
    preamble = lines[:start]
    order = {"part": 0, "subpart": 1, "chapter": 2, "section": 3}
    path: list = []
    articles: list = []
    cur = None
    for l in lines[start:]:
        m = RE_HEAD.match(l)
        if m:
            level = LEVELS[m.group(2)]
            path = [p for p in path if order[p["level"]] < order[level]]
            path.append({"level": level, "num": str(kanji_to_int(m.group(1))), "title": m.group(3).strip()})
            cur = None
            continue
        m = RE_ART.match(l)
        if m:
            num = label_to_num(m.group(1)) or m.group(1)
            cur = {"num": num, "label": m.group(1), "caption": None, "path": list(path),
                   "paragraphs": [], "deleted": False}
            articles.append(cur)
            if m.group(4).strip():
                cur["paragraphs"].append({"num": "1", "text": m.group(4).strip(), "items": []})
            continue
        if cur is None:
            continue  # stray text between headings (e.g. 附则 heading text) is ignored
        mi = RE_ITEM.match(l)
        if mi and cur["paragraphs"]:
            cur["paragraphs"][-1]["items"].append(
                {"num": str(kanji_to_int(mi.group(2))), "label": mi.group(1), "text": mi.group(3).strip()})
            continue
        ms = RE_SUBITEM.match(l)
        if ms and cur["paragraphs"] and cur["paragraphs"][-1]["items"]:
            cur["paragraphs"][-1]["items"][-1].setdefault("subitems", []).append(
                {"num": str(int(ms.group(2).translate(str.maketrans("０１２３４５６７８９", "0123456789")))),
                 "label": ms.group(1), "text": ms.group(3).strip()})
            continue
        cur["paragraphs"].append({"num": str(len(cur["paragraphs"]) + 1), "text": l, "items": []})
    meta = cli_meta(args)
    title = meta.get("title") or next((p for p in preamble if "法" in p or "条例" in p or "规定" in p), None)
    notes = [p for p in preamble if p.startswith(("（", "(")) and p.endswith(("）", ")"))]
    law = {
        "title": title, "law_number": None, "law_type": meta.get("law_type"),
        "promulgation_date": meta.get("promulgation_date"),
        "version_effective_date": meta.get("version_effective_date"),
        "last_amended_by": meta.get("last_amended_by") or ("\n".join(notes) or None),
        "status": meta.get("status") or "unknown", "issuing_body": meta.get("issuing_body"),
    }
    doc = {"law": law, "articles": articles, "supplementary": [],
           "source": {"database": "国家法律法规数据库", "endpoint": args.endpoint,
                      "retrieved_at": args.retrieved_at, "law_id": args.law_id, "revision_id": None,
                      "format": "text"}}
    return finish(doc, "CN", "zh-Hans")


# ======================================================= common
def cli_meta(args) -> dict:
    return {"title": args.title, "law_type": args.law_type, "promulgation_date": args.promulgation_date,
            "version_effective_date": args.effective_date, "status": args.status,
            "issuing_body": args.issuing_body, "last_amended_by": None, "law_number": None}


def finish(doc: dict, jur: str, lang: str) -> dict:
    out = {"schema": LAW_SCHEMA, "jurisdiction": jur, "language": lang}
    out.update(doc)
    return out


def enrich(doc: dict) -> tuple[dict, list, list]:
    """Validate a jcl-law document and add ids / flattened text / hashes."""
    warnings, errors = [], []
    jur = doc.get("jurisdiction")
    if jur not in ("JP", "CN"):
        errors.append(f"jurisdiction が JP/CN ではありません: {jur!r}")
    doc.setdefault("language", "ja" if jur == "JP" else "zh-Hans")
    src = doc.setdefault("source", {})
    law = doc.setdefault("law", {})
    for k in ("database", "endpoint", "retrieved_at", "law_id"):
        if not src.get(k):
            warnings.append(f"source.{k} が空です(出典の再確認ができません)")
    if not law.get("title"):
        errors.append("law.title が空です")
    for k in ("promulgation_date", "version_effective_date"):
        if not law.get(k):
            warnings.append(f"law.{k} が空です(どの版かを報告に明記できません)")
    # status
    raw_sxx = src.get("sxx")
    if law.get("status") not in STATUS_VALUES:
        mapped = CN_SXX.get(str(law.get("status") or raw_sxx or ""))
        if mapped:
            law["status"] = mapped
        else:
            warnings.append(f"law.status が不明な値です: {law.get('status')!r} → unknown")
            law["status"] = "unknown"
    if law["status"] != "in_force":
        warnings.append(f"この法令の状態は {law['status']} です(現行法ではない可能性)")
    # freshness
    ra = src.get("retrieved_at")
    if ra:
        try:
            t = dt.datetime.fromisoformat(ra.replace("Z", "+00:00"))
            if t.tzinfo is None:
                t = t.replace(tzinfo=dt.timezone.utc)
            age = (dt.datetime.now(dt.timezone.utc) - t).days
            if age > 30:
                warnings.append(f"取得から {age} 日経過しています。再取得を推奨")
        except ValueError:
            warnings.append(f"source.retrieved_at が ISO8601 ではありません: {ra}")
    lid = src.get("law_id") or re.sub(r"\s+", "", law.get("title") or "law")
    # articles
    seen = {}

    def do(arts, prefix):
        for a in arts:
            a.setdefault("paragraphs", [])
            a.setdefault("path", [])
            a.setdefault("deleted", False)
            if not a.get("num") and a.get("label"):
                a["num"] = label_to_num(a["label"])
            if not a.get("num"):
                errors.append(f"条番号が取れない条文があります: {a.get('label')!r}")
                a["num"] = f"x{len(seen)}"
            a["num"] = str(a["num"]).replace("_", "-")
            a["id"] = f"{jur}:{lid}:{prefix}{a['num']}"
            if a["id"] in seen:
                errors.append(f"条番号が重複しています: {a['id']}")
            seen[a["id"]] = a
            a["text"] = article_text(a)
            a["sha256"] = sha256(a["text"])
            a["char_count"] = len(a["text"])
            if not a["text"].strip() and not a["deleted"]:
                warnings.append(f"本文が空の条文: {a['id']}")

    do(doc.get("articles") or [], "art")
    for i, s in enumerate(doc.get("supplementary") or []):
        if not s.get("articles") and s.get("paragraphs"):  # 条立てでない附則
            s["articles"] = [{"num": "1", "label": s.get("label"), "caption": None, "path": [],
                              "paragraphs": s.pop("paragraphs"), "deleted": False}]
        do(s.get("articles") or [], f"suppl{i + 1}:art")
    # path titles: keep original, add a plain title without "第一章　" prefix
    for a in iter_articles(doc, include_suppl=True):
        for p in a.get("path") or []:
            t = p.get("title") or ""
            plain = re.sub(r"^第[^\s　]+?[編编章節节款目][\s　]*", "", t).strip()
            p["title_plain"] = plain or t
            if not p.get("num"):
                m = re.match(r"^第(.+?)(?:分编|[編编章節节款目])", t)
                if m and kanji_to_int(m.group(1)) is not None:
                    p["num"] = str(kanji_to_int(m.group(1)))
    # numbering gaps in main provisions (only top-level numbers, ranges allowed)
    tops = sorted({num_sort_key(a["num"])[0] for a in doc.get("articles") or [] if a["num"][:1].isdigit()})
    covered = set()
    for a in doc.get("articles") or []:
        if ":" in a["num"]:
            lo, hi = (num_sort_key(x)[0] for x in a["num"].split(":")[:2])
            covered.update(range(lo, hi + 1))
    covered.update(tops)
    if tops:
        missing = [n for n in range(tops[0], tops[-1] + 1) if n not in covered]
        if missing:
            warnings.append(f"条番号に欠番があります(取得漏れの可能性): {missing[:20]}")
    if not doc.get("articles"):
        errors.append("条文が 0 件です")
    body = "\n".join(a["text"] for a in iter_articles(doc, include_suppl=True))
    doc["normalization"] = {
        "tool": f"jcl-compare/normalize.py {TOOL_VERSION}",
        "normalized_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "article_count": len(doc.get("articles") or []),
        "content_sha256": sha256(body),
        "warnings": warnings, "errors": errors,
    }
    doc["schema"] = LAW_SCHEMA
    return doc, warnings, errors


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input")
    ap.add_argument("-o", "--output", default="-")
    ap.add_argument("--format", default="auto", choices=["auto", "jcl", "egov-json", "egov-xml", "cn-text"])
    for k in ("title", "law-id", "law-type", "endpoint", "retrieved-at", "promulgation-date",
              "effective-date", "status", "issuing-body"):
        ap.add_argument(f"--{k}")
    args = ap.parse_args()
    raw = Path(args.input).read_text(encoding="utf-8-sig")
    fmt = args.format
    if fmt == "auto":
        s = raw.lstrip()
        if s.startswith("{"):
            d = load_json(args.input)
            fmt = "egov-json" if "law_full_text" in d else "jcl"
        elif s.startswith("<"):
            fmt = "egov-xml"
        else:
            fmt = "cn-text"
    if fmt == "jcl":
        doc = load_json(args.input)
    elif fmt == "egov-json":
        doc = from_egov_json(load_json(args.input), args)
    elif fmt == "egov-xml":
        doc = from_egov_xml(raw, args)
    else:
        doc = parse_cn_text(raw, args)
    doc, warnings, errors = enrich(doc)
    dump_json(doc, args.output)
    for w in warnings:
        print(f"[warn] {w}", file=sys.stderr)
    for e in errors:
        print(f"[error] {e}", file=sys.stderr)
    print(f"[info] {doc['law'].get('title')}: {doc['normalization']['article_count']} 条", file=sys.stderr)
    sys.exit(2 if errors else 0)


if __name__ == "__main__":
    main()
