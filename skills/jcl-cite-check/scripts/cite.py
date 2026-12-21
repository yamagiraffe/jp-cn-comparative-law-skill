#!/usr/bin/env python3
"""Find the statute citations in a document, check them against the official text, and list them.

  cite.py extract DOC [--default-law NAME] [--alias SHORT=FULL ...] [-o cites.json]
  cite.py check   cites.json LAW.json ... [--alias SHORT=FULL ...] [--lang ja|en|zh] [-o checked.json] [--md checked.md]
  cite.py list    cites.json [LAW.json ...] [--alias SHORT=FULL ...] [--style list|table|appendix]
                  [--order law|appearance] [--numerals arabic|kanji] [--lang ja|en|zh] [--format md|text] [-o list.md]

DOC: .md / .txt / .docx (body, footnotes, endnotes) / .pptx (slides, notes). Convert other
formats (PDF, .doc, .key) to text first. LAW.json: jcl-law/0.1 files from the fetch skills
(jcl-fetch-jp fetch_articles.py, jcl-fetch-cn flk.py).

What "extract" recognizes (JP and CN, kanji or Arabic numerals, full- or half-width):
  環境基本法第14条第1項第2号 / 環境基本法（平成五年法律第九十一号）第三条 / 労基法36条1項
  《中华人民共和国生态环境法典》第五条第二款 / 劳动合同法第39条第（二）项 / 第十条之一 / 第14条の2
  ranges (第3条から第5条まで, 第3条〜第5条, 第三条至第五条), lists (第3条、第5条及び第7条),
  同法 / 同条, abbreviations defined in the document (（以下「基本法」という。）, （以下简称《X》）),
  and a quotation (「…」, “…”) right after the citation, or right before it when the citation is in
  brackets: 「…」（環境基本法第3条）.
A citation without a law name takes the law of the previous citation in the same paragraph
(law_from "context"), then --default-law ("default"); otherwise the law is unknown.
Citations inside quotation marks are skipped (they are part of a quoted text).

The script never fetches anything: the agent fetches the laws listed in cites.json["laws"]
with the fetch skills and passes the files to check / list. Python 3.10+, stdlib only.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

_COMPARE = Path(__file__).resolve().parents[2] / "jcl-compare" / "scripts"
sys.path.insert(0, str(_COMPARE))
from jcl_common import article_text, kanji_to_int, load_law, norm_text, num_sort_key  # noqa: E402
from kanji_map import to_common  # noqa: E402

SCHEMA = "jcl-citations/0.1"
CHECK_SCHEMA = "jcl-citation-check/0.1"

# ============================================================ document text

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


def _docx_paras(xml: bytes):
    """Each w:p once; a text box's paragraphs (nested w:p) are yielded on their own, not inside the outer one."""
    root = ET.fromstring(xml)

    def walk(el, parts):
        for ch in el:
            if ch.tag == W + "p":
                continue
            if ch.tag == W + "t" and ch.text:
                parts.append(ch.text)
            elif ch.tag == W + "tab":
                parts.append("\t")
            elif ch.tag in (W + "br", W + "cr"):
                parts.append("\n")
            walk(ch, parts)

    for p in root.iter(W + "p"):
        parts = []
        walk(p, parts)
        yield "".join(parts)


def _docx_notes(xml: bytes, tag: str):
    root = ET.fromstring(xml)
    for n in root.iter(W + tag):
        nid = n.get(W + "id")
        if nid is None or int(nid) < 1:  # separators
            continue
        text = "".join(el.text or "" for el in n.iter(W + "t"))
        yield nid, text


def _pptx_paras(xml: bytes):
    root = ET.fromstring(xml)
    for p in root.iter(A + "p"):
        yield "".join(el.text or "" for el in p.iter(A + "t"))


REL = "{http://schemas.openxmlformats.org/package/2006/relationships}"
RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
P_NS = "{http://schemas.openxmlformats.org/presentationml/2006/main}"


def _rels(z: zipfile.ZipFile, part: str) -> dict:
    """part's relationships: rId -> zip path of the target."""
    d, f = part.rsplit("/", 1)
    name = f"{d}/_rels/{f}.rels"
    if name not in z.namelist():
        return {}
    out = {}
    for r in ET.fromstring(z.read(name)).iter(REL + "Relationship"):
        t = r.get("Target") or ""
        parts = (t.lstrip("/") if t.startswith("/") else f"{d}/{t}").split("/")
        norm = []
        for x in parts:
            if x == "..":
                norm and norm.pop()
            elif x not in ("", "."):
                norm.append(x)
        out[r.get("Id")] = ("/".join(norm), r.get("Type") or "")
    return out


def _pptx_slides(z: zipfile.ZipFile) -> list[tuple[str, str | None]]:
    """Slides in display order (presentation.xml sldIdLst) with their notes part."""
    names = set(z.namelist())
    order = []
    if "ppt/presentation.xml" in names:
        rels = _rels(z, "ppt/presentation.xml")
        for s in ET.fromstring(z.read("ppt/presentation.xml")).iter(P_NS + "sldId"):
            t = rels.get(s.get(RID))
            if t and t[0] in names:
                order.append(t[0])
    if not order:
        order = sorted((n for n in names if re.match(r"ppt/slides/slide\d+\.xml$", n)),
                       key=lambda n: int(re.search(r"(\d+)\.xml$", n).group(1)))
    out = []
    for sl in order:
        notes = [t for t, typ in _rels(z, sl).values() if typ.endswith("/notesSlide") and t in names]
        out.append((sl, notes[0] if notes else None))
    return out


def read_blocks(path: Path) -> tuple[str, list[dict]]:
    """Document -> (format, blocks). A block is one paragraph with its location."""
    suf = path.suffix.lower()
    blocks = []
    if suf == ".docx":
        with zipfile.ZipFile(path) as z:
            names = set(z.namelist())
            for i, t in enumerate(_docx_paras(z.read("word/document.xml")), 1):
                blocks.append({"loc": {"part": "body", "para": i}, "text": t})
            for fname, tag, part in (("word/footnotes.xml", "footnote", "footnote"),
                                     ("word/endnotes.xml", "endnote", "endnote")):
                if fname in names:
                    for nid, t in _docx_notes(z.read(fname), tag):
                        blocks.append({"loc": {"part": part, "note": int(nid)}, "text": t})
        return "docx", [b for b in blocks if b["text"].strip()]
    if suf == ".pptx":
        with zipfile.ZipFile(path) as z:
            for no, (slide, notes) in enumerate(_pptx_slides(z), 1):
                for i, t in enumerate(_pptx_paras(z.read(slide)), 1):
                    blocks.append({"loc": {"part": "slide", "slide": no, "para": i}, "text": t})
                if notes:
                    for i, t in enumerate(_pptx_paras(z.read(notes)), 1):
                        blocks.append({"loc": {"part": "notes", "slide": no, "para": i}, "text": t})
        return "pptx", [b for b in blocks if b["text"].strip()]
    if suf in (".pdf", ".doc", ".key", ".odt", ".rtf", ".pages"):
        sys.exit(f"{path.name}: convert to .txt / .md / .docx / .pptx first (e.g. pdftotext), then run extract on it")
    text = path.read_text(encoding="utf-8-sig")
    for i, line in enumerate(text.splitlines(), 1):
        if line.strip():
            blocks.append({"loc": {"part": "text", "line": i}, "text": line})
    return ("md" if suf in (".md", ".markdown") else "text"), blocks


def loc_str(loc: dict, lang: str = "ja") -> str:
    L = LABELS[lang]["loc"]
    p = loc.get("part")
    if p == "text":
        return L["line"].format(n=loc["line"])
    if p == "body":
        return L["para"].format(n=loc["para"])
    if p in ("footnote", "endnote"):
        return L[p].format(n=loc["note"])
    if p == "slide":
        return L["slide"].format(n=loc["slide"])
    if p == "notes":
        return L["notes"].format(n=loc["slide"])
    return json.dumps(loc, ensure_ascii=False)


# ============================================================ citation patterns

NUM_CH = "0-9０-９〇零一二两三四五六七八九十百千"
NUM = rf"[{NUM_CH}]+"
SP = r"[ \u3000]*"
KANJI_NUM = "〇零一二两三四五六七八九十百千"
BRANCH = (rf"(?:{SP}之{SP}{NUM}(?![{NUM_CH}])|{SP}の{SP}(?:[0-9０-９]+(?![0-9０-９])"
          # JP 枝番 start at の二, so a kanji one starting with 一 is a word (の一部, の一定, の一般, の一方)
          rf"|[二三四五六七八九十百千][{KANJI_NUM}]*(?![{KANJI_NUM}部分つ人])))")
ART = rf"(?P<dai>第{SP})?(?P<art>{NUM}){SP}条(?P<branch>{BRANCH}*)(?![件約理])"
PARA = rf"(?:{SP}(?:第{SP})?(?P<para>{NUM}){SP}(?P<punit>[項款]))?"
ITEM = rf"(?:{SP}(?:第{SP})?[（(]?(?P<item>{NUM})[)）]?{SP}(?P<iunit>[号項项]))?"
MORE_ITEM = re.compile(rf"^{SP}(?:及び|並びに|又は|若しくは|、|・|，|,|和|及|与|或者|以及){SP}第{SP}[（(]?(?P<item>{NUM})[)）]?{SP}(?P<iunit>[号项])")
PARA_RANGE = re.compile(rf"^{SP}(?:から|ないし|乃至|〜|～|~|至){SP}第{SP}(?P<para>{NUM}){SP}[項款](?:{SP}(?:まで|止))?")
MORE_PARA = re.compile(rf"^{SP}(?:及び|並びに|又は|若しくは|、|・|，|,|和|及|与|或者|以及){SP}第{SP}(?P<para>{NUM}){SP}(?P<punit>[項款])"
                       rf"(?:{SP}第{SP}[（(]?(?P<item>{NUM})[)）]?{SP}(?P<iunit>[号项]))?")
TAIL = r"(?P<tail>(?:前段|後段|本文|ただし書き?|但し?書き?|柱書き?|但书|前半段|后半段))?"
CITE = re.compile(rf"(?:(?P<same>同条|该条|本条)|{ART})" + PARA + ITEM + TAIL)
RANGE_SEP = re.compile(rf"^{SP}(?:から|ないし|乃至|〜|～|~|至|－|-|–|—){SP}$")
RANGE_END = re.compile(rf"^{SP}(?:まで|止)")
SAME_LAW = re.compile(r"(?:(?<![一-鿿々])(?:同|本|该|該|当該)|この)(?P<kind>法律|法典|法|条例|規則|规则|施行令|施行規則|令|条約|规定|办法)"
                      r"(?P<deriv>施行令|施行規則)?$")
NOT_LAW = re.compile(r"^(?:法|方法|手法|用法|文法|寸法|作法|技法|療法|疗法|製法|论法|論法|説法|说法|看法|办法|做法|"
                     r"違法|违法|合法|不法|適法|立法|司法|執法|执法|守法|護法|护法|命令|法令|政令|省令|指令|号令|"
                     r"[同本该該]法|この法律)$")
SAME_ART = re.compile(rf"(?:同条|本条|该条){SP}$")
LAW_SUFFIX = (r"(?:法律|法典|憲法|宪法|施行令|施行規則|法|政令|省令|府令|令|規則|規程|条例|規約|条約|公约|協定|协定|"
              r"规定|规则|办法|细则|决定|解释|通则)")
NAME_CHARS = r"[^0-9０-９\s、，,。．.；;：:\"'“”‘’「」『』《》〈〉（）()\[\]【】<>|*_#]"
BRACKET_NAME = re.compile(rf"[《「『“〈]([^《》「」『』“”〈〉]{{2,60}})[》」』”〉]{SP}$")
PLAIN_NAME = re.compile(rf"({NAME_CHARS}{{1,60}}?{LAW_SUFFIX}){SP}$")
LAW_NUMBER = re.compile(r"[（(]((?:明治|大正|昭和|平成|令和)[^（）()]{1,20}?号)[^（）()]*[)）]" + SP + "$")
PAREN_TAIL = re.compile(r"[（(][^（）()]{1,40}[)）]" + SP + "$")
_OPEN = {"「": "」", "『": "』", "“": "”"}
QUOTE_SPANS = re.compile(r"「[^「」]*」|『[^『』]*』|“[^“”]*”|\"[^\"\n]*\"")
ALIAS_JP = re.compile(rf"([《「『]?{NAME_CHARS}{{2,60}}?{LAW_SUFFIX}[》」』]?)[（(][^（）()]*?以下{SP}[「『《“]([^」』》”]{{1,30}})[」』》”]{SP}(?:という|と略す|と呼ぶ)")
ALIAS_CN = re.compile(rf"([《“]?{NAME_CHARS}{{2,60}}?{LAW_SUFFIX}[》”]?)[（(][^（）()]*?以下(?:简称|称){SP}[《“「]([^》”」]{{1,30}})[》”」]")
# sentence words before a JP law name; never cut inside titles (に関する, の, 及び, における … are title words)
JP_CUT = re.compile(r"(?:について|に関して|において|によつて|によって|に基づき|に基づく|に規定する|に定める|には|では|とは|"
                    r"又は|若しくは|は|が|を|も|や|と)(?=[一-鿿゠-ヿ])")
JP_JOIN = re.compile(r"(?:及び|並びに|・)(?=[一-鿿゠-ヿ])")
CN_LEAD = re.compile(r"^(?:根据|依照|依据|按照|违反|适用|参见|参照|另见|详见|关于|对于|对(?!外)|由|在|按|见|即|和|与|以及|及其|及|或者|或|并)+")
CN_FULL = "中华人民共和国"


def to_int(s: str) -> int | None:
    return kanji_to_int(unicodedata.normalize("NFKC", s).strip())


def law_key(name: str) -> str:
    """Key to compare law names: NFKC, no spaces, no 中华人民共和国 prefix, no brackets,
    simplified and Japanese character forms unified (环境保护法 = 環境保護法)."""
    s = unicodedata.normalize("NFKC", name or "")
    s = re.sub(r"\s+", "", s).strip("《》「」『』“”〈〉")
    s = re.sub(r"^(?:中华人民共和国|中華人民共和国)", "", s)
    return to_common(s)


def guess_side(name: str, cites: list[dict]) -> str | None:
    if name.startswith((CN_FULL, "中華人民共和国")) or to_common(name) != name and not re.search(r"[ぁ-ゟ゠-ヿ]", name):
        return "CN"
    if re.search(r"[ぁ-ゟ゠-ヿ]", name):
        return "JP"
    units = {c.get("punit") for c in cites} | {c.get("iunit") for c in cites}
    if units & {"款", "项"}:
        return "CN"
    if units & {"項", "号"}:
        return "JP"
    if any("《" in (c.get("text") or "") for c in cites):
        return "CN"
    return None


def trim_name(raw: str) -> str:
    """Cut the words of the sentence that precede the law name."""
    t = raw
    if re.search(r"[ぁ-ゟ]", t):
        cuts = [m.end() for m in JP_CUT.finditer(t)]
        if cuts:
            t = t[cuts[-1]:]
        # 民法及び刑法 -> 刑法, but 廃棄物の処理及び清掃に関する法律 stays whole
        for m in reversed(list(JP_JOIN.finditer(t))):
            if re.search(LAW_SUFFIX + "$", t[:m.start()]):
                t = t[m.end():]
                break
        t = re.sub(r"^[ぁ-ゟ]+", "", t)   # たとえば民法, いわゆる独禁法
    t = CN_LEAD.sub("", t)
    # a CN name with 中华人民共和国 inside: start there (…依照中华人民共和国…法)
    i = max(t.find(CN_FULL), t.find("中華人民共和国"))
    if i > 0:
        t = t[i:]
    return t if len(t) >= 2 else raw


def find_law_name(before: str) -> tuple[str | None, str | None, str]:
    """Text right before a citation -> (law name, law number, how). how: bracket / plain / same / ''."""
    number = None
    m = LAW_NUMBER.search(before)
    if m:
        number = m.group(1)
        before = before[:m.start()]
    else:
        m = PAREN_TAIL.search(before)   # （2018年修正） etc.
        if m and re.search(LAW_SUFFIX + r"$", before[:m.start()].rstrip()):
            before = before[:m.start()]
    m = SAME_LAW.search(before.rstrip())
    if m:
        kind = m.group("kind")
        return (m.group("deriv") or (kind if kind in ("施行令", "施行規則") else None), number,
                f"same:{m.start()}:{m.group('deriv') or kind}")
    m = PAREN_TAIL.search(before)   # 《民法典》(2020年修正)
    if m and before[:m.start()].rstrip().endswith("》"):
        before = before[:m.start()]
    m = BRACKET_NAME.search(before)
    if m:
        return m.group(1).strip(), number, "bracket:" + str(m.start())
    m = PLAIN_NAME.search(before)
    if m:
        name = trim_name(m.group(1))
        if re.search(LAW_SUFFIX + "$", name) and not NOT_LAW.search(name):
            return name, number, "plain"
    return None, number, ""


def derived(base: str, kind: str | None) -> str:
    """同施行令 / 同法施行規則: X法 -> X法施行令, X法施行規則 -> X法施行令; X法施行令 stays (the same 施行令)."""
    if not kind or base.endswith(kind):
        return base
    return re.sub(r"(?:施行令|施行規則)$", "", base) + kind


def written_types(written: str, side: str | None) -> set | None:
    """law_type values the written kind allows (None = not checked: 規則, 条例, 办法 … are ambiguous)."""
    written = to_common(unicodedata.normalize("NFKC", written))   # 宪法 -> 憲法, 办法 -> 弁法
    if side == "JP":
        for pat, types in ((r"憲法$", {"Constitution"}), (r"施行規則$", {"MinisterialOrdinance", "Rule"}),   # 委員会規則 too
                           (r"(?:省令|府令)$", {"MinisterialOrdinance"}),
                           (r"施行令$", {"CabinetOrder", "ImperialOrder"}), (r"政令$", {"CabinetOrder"}),
                           (r"令$", {"CabinetOrder", "MinisterialOrdinance", "ImperialOrder"}), (r"法律?$", {"Act"})):
            if re.search(pat, written):
                return types
    if side == "CN" and written.endswith("憲法"):
        return {"宪法"}
    if side == "CN" and re.search(r"(?:法典|法律|(?<![弁辦方])法)$", written):
        return {"法律"}
    return None


def cite_num(m: re.Match, last_art: str | None = None) -> dict | None:
    if m.group("same"):
        if not last_art or not (m.group("para") or m.group("item")):
            return None
        head = None
        parts = last_art.split("-")
    else:
        head = to_int(m.group("art"))
        parts = None
    if parts is None and head is None:
        return None
    if parts is None:
        parts = [str(head)]
    for b in re.findall(NUM, m.group("branch") or ""):
        v = to_int(b)
        if v is None:
            return None
        parts.append(str(v))
    out = {"num": "-".join(parts)}
    if m.group("para"):
        out["paragraph"] = str(to_int(m.group("para")))
        out["punit"] = m.group("punit")
    if m.group("item"):
        out["item"] = str(to_int(m.group("item")))
        out["iunit"] = m.group("iunit")
    if m.group("tail"):
        out["part"] = m.group("tail")
    return out


def quote_spans(text: str) -> list[tuple[int, int]]:
    """Outermost 「…」『…』“…” spans, nesting-aware (a citation inside any of them is quoted text)."""
    spans, stack = [], []
    for i, ch in enumerate(text):
        if ch in _OPEN:
            stack.append((ch, i))
        elif stack and ch == _OPEN[stack[-1][0]]:
            _, j = stack.pop()
            if not stack:
                spans.append((j, i + 1))
    spans += [(q.start(), q.end()) for q in re.finditer(r'"[^"\n]*"', text)]
    return spans


def quote_after(text: str, start: int, stop: int) -> tuple[str, int] | None:
    """First 「…」 / “…” after the citation, before the next citation and the end of the sentence."""
    seg = text[start:stop]
    m = re.search(r"[「“\"『]", seg)
    if not m:
        return None
    if re.search(r"[。．.！？!?]", seg[:m.start()]) or m.start() > 30:
        return None
    close = {"「": "」", "“": "”", "\"": "\"", "『": "』"}[m.group()]
    j = seg.find(close, m.end())
    if j < 0:
        return None
    q = seg[m.end():j]
    return (q, start + j + 1) if len(q) >= 4 else None


def quote_before(text: str, cite_start: int) -> str | None:
    """「…」（環境基本法第3条） / “…”（《X》第5条）: the citation is in brackets right after a quote."""
    m = re.search(r"([」”\"』])" + SP + r"[（(]" + SP + "$", text[:cite_start])
    if not m:
        return None
    open_ = {"」": "「", "”": "“", "\"": "\"", "』": "『"}[m.group(1)]
    i = text.rfind(open_, 0, m.start())
    if i < 0:
        return None
    q = text[i + 1:m.start()]
    return q if len(q) >= 4 else None


def extract_blocks(blocks: list[dict], default_law: str | None, aliases: dict) -> list[dict]:
    cites = []
    last_law = None            # (name, from) for 同法
    last_art = None
    for b in blocks:
        text = b["text"]
        for m in ALIAS_JP.finditer(text):
            aliases.setdefault(m.group(2), m.group(1).strip("《》「」『』“”"))
        for m in ALIAS_CN.finditer(text):
            aliases.setdefault(m.group(2), m.group(1).strip("《》「」『』“”"))
        spans = quote_spans(text)
        para_law = None
        prev_end = 0
        prev_cite = None
        matches = [m for m in CITE.finditer(text)]
        for k, m in enumerate(matches):
            if any(s < m.start() < e - 1 for s, e in spans):
                continue
            n = cite_num(m, last_art)
            if n is None:
                continue
            before = text[prev_end:m.start()]
            # range end: 第3条から第5条まで
            if prev_cite is not None and RANGE_SEP.match(before) and not m.group("same") \
                    and (m.group("dai") is not None or not prev_cite.get("_dai")):
                prev_cite["article"]["num_to"] = n["num"]
                prev_cite["text"] = text[prev_cite["_start"]:m.end()]
                tail = RANGE_END.match(text[m.end():])
                prev_end = m.end() + (tail.end() if tail else 0)
                prev_cite["text"] = text[prev_cite["_start"]:prev_end]
                prev_cite["_end"] = prev_end
                continue
            suppl = bool(re.search(r"附[則则]" + SP + "$", before))
            if suppl:
                before = re.sub(r"附[則则]" + SP + "$", "", before)
            name, number, how = find_law_name(before)
            start = m.start()
            if how.startswith("bracket") or how == "plain":
                law = {"name": name, "from": "explicit"}
                if name in aliases:
                    law = {"name": aliases[name], "as_written": name, "from": "alias"}
                if how.startswith("bracket"):
                    start = prev_end + int(how.split(":")[1])
                else:
                    start = prev_end + before.rfind(name) if name in before else m.start()
            elif how.startswith("same"):
                if last_law:
                    law = dict(last_law, **{"from": "same"})
                    if derived(last_law["name"], name) != last_law["name"]:   # 同法施行令 / 同施行規則
                        law = {"name": derived(last_law["name"], name), "from": "same"}
                elif default_law:
                    law = {"name": derived(default_law, name), "from": "default"}
                else:
                    law = {"name": None, "from": "unknown"}
                _, pos, kind = how.split(":")
                start = prev_end + int(pos)
                law["kind"] = kind   # 同令 -> 令, checked against law_type
            elif m.group("same"):
                law = dict(last_law, **{"from": "same"}) if last_law else {"name": None, "from": "unknown"}
            elif m.group("dai") is None:
                continue  # "36条" with no law name before it: too weak to count as a citation
            elif para_law:
                law = {"name": para_law["name"], "from": "context"}
            elif default_law:
                law = {"name": default_law, "from": "default"}
            else:
                law = {"name": None, "from": "unknown"}
            if number:
                law["law_number"] = number
            nxt = matches[k + 1].start() if k + 1 < len(matches) else len(text)
            q = quote_after(text, m.end(), nxt)
            quote = None
            end = m.end()
            if q:
                quote, _ = q
            else:
                qb = quote_before(text, start)
                if qb:
                    quote = qb
            art = {"num": n["num"]}
            if suppl:
                art["supplementary"] = True
            for f in ("paragraph", "item", "part"):
                if f in n:
                    art[f] = n[f]
            c = {"loc": b["loc"], "text": text[start:end], "law": law, "article": art,
                 "punit": n.get("punit"), "iunit": n.get("iunit"),
                 "context": text[max(0, start - 20):min(len(text), end + 40)], "_start": start, "_end": end,
                 "_dai": m.group("dai") is not None or bool(m.group("same"))}
            if quote:
                c["quote"] = quote
            cites.append(c)
            prev_cite = c
            prev_end = end
            # 第1項から第3項まで: one citation per paragraph
            mr = PARA_RANGE.match(text[prev_end:]) if art.get("paragraph") and not art.get("item") else None
            if mr and (to_int(mr.group("para")) or 0) > int(art["paragraph"]):
                added = [dict(c, article=dict(art, paragraph=str(k2)), law=dict(law)) for k2 in
                         range(int(art["paragraph"]) + 1, min(to_int(mr.group("para")), int(art["paragraph"]) + 50) + 1)]
                cites += added
                c["text"] = text[start:prev_end + mr.end()]
                for x in added:
                    x["text"] = c["text"]
                prev_end += mr.end()
            # 第16条第1項及び第2項 / 第五条第一款、第二款 / 第14条第1号、第2号: more paragraphs or items
            while True:
                mp = MORE_PARA.match(text[prev_end:])
                mi = None if mp else MORE_ITEM.match(text[prev_end:])
                if mp and art.get("paragraph"):
                    extra = {"num": art["num"], "paragraph": str(to_int(mp.group("para")))}
                    if mp.group("item"):
                        extra["item"] = str(to_int(mp.group("item")))
                elif mi and art.get("item"):
                    mp = mi
                    extra = {k3: v for k3, v in art.items() if k3 in ("num", "paragraph", "supplementary")}
                    extra["item"] = str(to_int(mi.group("item")))
                else:
                    break
                s0 = prev_end + mp.group(0).find("第")
                prev_end += mp.end()
                cites.append({"loc": b["loc"], "text": text[s0:prev_end], "law": dict(law), "article": extra,
                              "punit": mp.groupdict().get("punit") or c.get("punit"), "iunit": mp.group("iunit"),
                              "context": text[max(0, s0 - 20):min(len(text), prev_end + 40)],
                              "_start": s0, "_end": prev_end})
            if law.get("name"):
                para_law = {"name": law["name"]}
                last_law = {k2: v for k2, v in law.items() if k2 in ("name", "as_written", "law_number")}
            last_art = n["num"]
    for i, c in enumerate(cites, 1):
        c["id"] = f"C{i:03d}"
        c.pop("_start", None)
        c.pop("_end", None)
        c.pop("_dai", None)
        if c.get("punit") is None:
            c.pop("punit")
        if c.get("iunit") is None:
            c.pop("iunit")
    return cites


def summarize_laws(cites: list[dict]) -> list[dict]:
    laws = {}
    for c in cites:
        name = c["law"].get("name")
        key = law_key(name) if name else ""
        r = laws.setdefault(key, {"name": name, "key": key, "count": 0, "first": c["id"], "articles": set(),
                                  "law_number": None, "_cites": []})
        r["count"] += 1
        r["_cites"].append(c)
        r["articles"].add(c["article"]["num"])
        if c["article"].get("num_to"):
            r["articles"].add(c["article"]["num_to"])
        r["law_number"] = r["law_number"] or c["law"].get("law_number")
    out = []
    for r in laws.values():
        arts = sorted(r.pop("articles"), key=num_sort_key)
        cs = r.pop("_cites")
        r["side_guess"] = guess_side(r["name"], cs) if r["name"] else None
        r["articles"] = arts
        out.append(r)
    out.sort(key=lambda r: (r["name"] is None, r["first"]))
    return out


def cmd_extract(args):
    path = Path(args.doc)
    fmt, blocks = read_blocks(path)
    aliases = dict(parse_aliases(args.alias))
    cites = extract_blocks(blocks, args.default_law, aliases)
    doc = {"schema": SCHEMA,
           "document": {"path": str(path), "format": fmt, "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                        "blocks": len(blocks)},
           "default_law": args.default_law, "aliases": aliases,
           "laws": summarize_laws(cites), "citations": cites}
    dump(doc, args.out)
    unknown = sum(1 for c in cites if not c["law"].get("name"))
    print(f"{len(cites)} citations, {len(doc['laws'])} laws"
          + (f", {unknown} without a law name (use --default-law or check them by hand)" if unknown else ""),
          file=sys.stderr)
    for r in doc["laws"]:
        if r["name"]:
            print(f"  {r['name']}  [{r['side_guess'] or '?'}]  {r['count']}x  arts {','.join(r['articles'])}",
                  file=sys.stderr)


# ============================================================ law files

def parse_aliases(pairs) -> list[tuple[str, str]]:
    out = []
    for p in pairs or []:
        if "=" not in p:
            sys.exit(f"--alias needs SHORT=FULL: {p}")
        a, b = p.split("=", 1)
        out.append((a.strip(), b.strip()))
    return out


class Laws:
    def __init__(self, paths, aliases: dict):
        self.laws = []
        self.by_key = {}
        for p in paths or []:
            law = load_law(p)
            self.laws.append(law)
            L = law.get("law") or {}
            keys = [L.get("title"), L.get("law_number"), *(L.get("abbrev") or [])]
            for k in keys:
                if k:
                    prev = self.by_key.setdefault(law_key(k), law)
                    if prev is not law and k == L.get("title"):
                        print(f"warning: two files for {k}; using the first ({(prev.get('law') or {}).get('version_effective_date')})",
                              file=sys.stderr)
        for short, full in aliases.items():
            law = self.by_key.get(law_key(full))
            if law:
                self.by_key.setdefault(law_key(short), law)

    def find(self, law_ref: dict):
        for k in (law_ref.get("name"), law_ref.get("as_written"), law_ref.get("law_number")):
            if k and law_key(k) in self.by_key:
                return self.by_key[law_key(k)]
        return None


def articles_of(law: dict) -> dict:
    return {a["num"]: a for a in law.get("articles") or []}


def find_article(law: dict, num: str):
    idx = articles_of(law)
    if num in idx:
        return idx[num]
    key = num_sort_key(num)
    for a in law.get("articles") or []:  # bulk-deleted ranges "30:31"
        if ":" in a["num"]:
            lo, hi = (num_sort_key(x) for x in a["num"].split(":"))
            if lo <= key <= hi:
                return a
    return None


def in_range(law: dict, lo: str, hi: str) -> list[dict]:
    a, b = num_sort_key(lo), num_sort_key(hi)
    return [x for x in law.get("articles") or [] if a <= num_sort_key(x["num"].split(":")[0]) <= b]


def para_of(article: dict, n: str | None):
    if not n:
        return None
    for p in article.get("paragraphs") or []:
        if str(p.get("num")) == n:
            return p
    return None


def item_of(container: dict, n: str | None):
    for it in container.get("items") or []:
        if str(it.get("num")) == n:
            return it
    return None


# ============================================================ check

def _plain(s: str) -> str:
    return norm_text(re.sub(r"<[^>]+>", "", s or ""))


def quote_status(quote: str, source: str, side: str) -> str:
    """exact / variant (same apart from simplified vs Japanese forms) / translation / mismatch."""
    src = _plain(source)
    pieces = [p for p in re.split(r"(?:…+|⋯+|\.{3,}|[（(〔]略[)）〕]|[（(〔]中略[)）〕]|中略)", quote) if _plain(p)]
    if not pieces:
        return "mismatch"

    def ordered(pcs, s, f=lambda x: x):
        pos = 0
        s = f(s)
        for p in pcs:
            i = s.find(f(_plain(p)), pos)
            if i < 0:
                return False
            pos = i + len(f(_plain(p)))
        return True

    if ordered(pieces, src):
        return "exact"
    if ordered(pieces, src, to_common):
        return "variant"
    has_kana = re.search(r"[ぁ-ゟ゠-ヿ]", quote)
    if (side == "CN" and has_kana) or (side == "JP" and not has_kana and re.search(r"[A-Za-z]{3}", quote) is None
                                       and to_common(quote) != quote):
        return "translation"
    if re.search(r"[A-Za-z]{4}", quote) and not re.search(r"[A-Za-z]{4}", source):
        return "translation"
    return "mismatch"


def check_one(c: dict, laws: Laws) -> dict:
    issues = []

    def add(level, code, **kw):
        issues.append({"level": level, "code": code, **kw})

    def lab(num):
        return {"ja": art_label(num, side or "JP", "arabic", "ja"), "zh": art_label(num, "CN", "arabic", "zh"),
                "en": art_label(num, side or "JP", "arabic", "en")}

    law_ref = c["law"]
    res = {"id": c["id"], "loc": c["loc"], "text": c["text"], "law": law_ref, "article": c["article"]}
    if law_ref.get("from") in ("context", "default", "same"):
        add("info", "law_inferred_" + law_ref["from"])
    if not law_ref.get("name"):
        add("error", "law_unknown")
        return dict(res, status="error", issues=issues)
    law = laws.find(law_ref)
    if law is None:
        add("error", "law_not_loaded")
        return dict(res, status="error", issues=issues)
    L = law.get("law") or {}
    side = law.get("jurisdiction")
    res["resolved"] = {"title": L.get("title"), "law_id": (law.get("source") or {}).get("law_id"), "side": side,
                       "status": L.get("status"), "version_effective_date": L.get("version_effective_date")}
    if L.get("status") not in ("in_force", None):
        add("warning", "law_not_current", status=L.get("status"))
    if law_ref.get("law_number") and L.get("law_number") and \
            norm_text(law_ref["law_number"]) != norm_text(L["law_number"]):
        n1, n2 = (re.sub(r"\s+", "", unicodedata.normalize("NFKC", "".join(
            str(to_int(x)) if re.fullmatch(NUM, x) else x
            for x in re.findall(NUM + f"|[^{NUM_CH}]+", s.replace("元年", "1年").replace("第", "")))))
                  for s in (law_ref["law_number"], L["law_number"]))
        if n1 != n2:
            add("error", "law_number_mismatch", written=law_ref["law_number"], source=L["law_number"])
    # the kind as written in the document; a name taken from context / --default-law was not written here
    written = law_ref.get("kind") or law_ref.get("as_written") or \
        (law_ref["name"] if law_ref.get("from") not in ("context", "default") else None)
    allowed = written_types(written, side) if written else None
    if allowed and L.get("law_type") and L["law_type"] not in allowed \
            and written_types(L.get("title") or "", side) != allowed:
        add("warning", "law_type_mismatch", written=written, law_type=L.get("law_type_ja") or L["law_type"])
    units = (c.get("punit"), c.get("iunit"))
    if side == "CN" and "項" in units[:1]:
        add("warning", "unit_jp_in_cn")
    if side == "JP" and ("款" in units[:1] or "项" in units):
        add("warning", "unit_cn_in_jp")
    art_ref = c["article"]
    if art_ref.get("supplementary"):
        add("warning", "suppl_not_checked")
        for i in issues:
            i.setdefault("side", side)
        return dict(res, status="warning", issues=issues)
    nums = [art_ref["num"]] + ([art_ref["num_to"]] if art_ref.get("num_to") else [])
    source_text = ""
    for num in nums:
        a = find_article(law, num)
        if a is None:
            last = (law.get("articles") or [{}])[-1].get("num")
            add("error", "article_missing", num=num, label=lab(num), last=lab(last) if last else None)
            continue
        if a.get("deleted"):
            add("error", "article_deleted", num=num, label=lab(num))
            continue
        res.setdefault("labels", []).append(a.get("label") or a["num"])
        source_text = a.get("text") or article_text(a)
    if art_ref.get("num_to"):
        if num_sort_key(art_ref["num_to"]) <= num_sort_key(art_ref["num"]):
            add("warning", "range_reversed")
        arts = in_range(law, art_ref["num"], art_ref["num_to"])
        source_text = "\n".join(x.get("text") or article_text(x) for x in arts)
    elif source_text and art_ref.get("paragraph"):
        a = find_article(law, art_ref["num"])
        p = para_of(a, art_ref["paragraph"])
        if p is None:
            add("error", "paragraph_missing", num=art_ref["num"], label=lab(art_ref["num"]), paragraph=art_ref["paragraph"],
                count=len(a.get("paragraphs") or []))
        else:
            source_text = (p.get("text") or "") + "\n" + "\n".join(
                (it.get("text") or "") for it in p.get("items") or [])
            if art_ref.get("item"):
                it = item_of(p, art_ref["item"])
                if it is None:
                    add("error", "item_missing", num=art_ref["num"], label=lab(art_ref["num"]), paragraph=art_ref["paragraph"],
                        item=art_ref["item"], count=len(p.get("items") or []))
                else:
                    source_text = (it.get("text") or "") + "\n" + "\n".join(
                        s.get("text") or "" for s in it.get("subitems") or [])
    elif source_text and art_ref.get("item"):
        a = find_article(law, art_ref["num"])
        ps = [p for p in a.get("paragraphs") or [] if item_of(p, art_ref["item"])]
        if len(a.get("paragraphs") or []) <= 1 or ps:
            if not ps:
                add("error", "item_missing", num=art_ref["num"], label=lab(art_ref["num"]), paragraph=None, item=art_ref["item"],
                    count=sum(len(p.get("items") or []) for p in a.get("paragraphs") or []))
            else:
                it = item_of(ps[0], art_ref["item"])
                source_text = (it.get("text") or "")
        else:
            add("error", "item_missing", num=art_ref["num"], label=lab(art_ref["num"]), paragraph=None, item=art_ref["item"], count=0)
    if c.get("quote") and source_text:
        st = quote_status(c["quote"], source_text, side)
        # a quote that is not in the cited paragraph may still be in the article: say so
        if st == "mismatch" and (art_ref.get("paragraph") or art_ref.get("item")):
            a = find_article(law, art_ref["num"])
            if a and quote_status(c["quote"], a.get("text") or article_text(a), side) in ("exact", "variant"):
                st = "other_paragraph"
        res["quote"] = {"text": c["quote"], "result": st}
        level = {"exact": None, "variant": "info", "translation": "info",
                 "other_paragraph": "warning", "mismatch": "error"}[st]
        if level:
            add(level, "quote_" + st)
    for i in issues:
        i.setdefault("side", side)
    status = "error" if any(i["level"] == "error" for i in issues) else \
        "warning" if any(i["level"] == "warning" for i in issues) else "ok"
    return dict(res, status=status, issues=issues)


def cmd_check(args):
    doc = load_json(args.cites)
    aliases = dict(doc.get("aliases") or {}, **dict(parse_aliases(args.alias)))
    laws = Laws(args.laws, aliases)
    results = [check_one(c, laws) for c in doc["citations"]]
    used = {id(laws.find(r["law"])) for r in results if r["law"].get("name")}
    law_rows = []
    for law in laws.laws:
        L, S = law.get("law") or {}, law.get("source") or {}
        law_rows.append({"side": law.get("jurisdiction"), "title": L.get("title"), "law_number": L.get("law_number"),
                         "status": L.get("status"), "version_effective_date": L.get("version_effective_date"),
                         "retrieved_at": S.get("retrieved_at"), "database": S.get("database"),
                         "url": S.get("web_url") or S.get("detail_url") or S.get("endpoint"),
                         "used": id(law) in used})
    counts = {k: sum(1 for r in results if r["status"] == k) for k in ("ok", "warning", "error")}
    out = {"schema": CHECK_SCHEMA, "document": doc.get("document"), "lang": args.lang, "summary": counts,
           "laws": law_rows, "results": results}
    dump(out, args.out)
    if args.md:
        Path(args.md).parent.mkdir(parents=True, exist_ok=True)
        Path(args.md).write_text(check_md(out, args.lang), encoding="utf-8")
    print(f"ok {counts['ok']}, warning {counts['warning']}, error {counts['error']}", file=sys.stderr)


def msg(issue: dict, lang: str) -> str:
    t = LABELS[lang]["msg"].get(issue["code"], issue["code"])
    kw = {k: v for k, v in issue.items() if k not in ("level", "code")}
    for k in ("label", "last"):
        if isinstance(kw.get(k), dict):
            kw[k] = kw[k][lang]
    side = issue.get("side")
    kw["punit"] = {"ja": "款" if side == "CN" else "項", "zh": "款", "en": "paragraph"}[lang]
    kw["iunit"] = {"ja": "项" if side == "CN" else "号", "zh": "项", "en": "item"}[lang]
    if "status" in kw:
        kw["status"] = LABELS[lang]["status"].get(kw["status"], kw["status"])
    try:
        return t.format(**kw)
    except (KeyError, IndexError):
        return t


def check_md(out: dict, lang: str) -> str:
    T = LABELS[lang]
    lines = [f"# {T['check_title']}", ""]
    d = out.get("document") or {}
    lines.append(T["check_doc"].format(path=Path(d.get("path") or "").name))
    s = out["summary"]
    lines += [T["check_summary"].format(**s), "", f"## {T['laws_heading']}", "",
              "| " + " | ".join(T["laws_cols"]) + " |", "|" + "---|" * len(T["laws_cols"])]
    for r in out["laws"]:
        title = (r["title"] or "") + (f"（{r['law_number']}）" if r.get("law_number") else "")
        lines.append(f"| {title} | {T['status'].get(r['status'], r['status'] or '')} | "
                     f"{r.get('version_effective_date') or ''} | {(r.get('retrieved_at') or '')[:19]} | "
                     f"{r.get('url') or ''} |")
    icon = {"ok": "✓", "warning": "⚠", "error": "✗"}
    for status in ("error", "warning", "ok"):
        rows = [r for r in out["results"] if r["status"] == status]
        if not rows:
            continue
        lines += ["", f"## {icon[status]} {T['heading'][status]} ({len(rows)})", "",
                  "| " + " | ".join(T["result_cols"]) + " |", "|" + "---|" * len(T["result_cols"])]
        for r in rows:
            law = (r.get("resolved") or {}).get("title") or r["law"].get("name") or T["unknown_law"]
            notes = "<br>".join(msg(i, lang) for i in r["issues"]) or "—"
            if r.get("quote") and r["quote"]["result"] == "exact":
                notes = (notes + "<br>" if notes != "—" else "") + T["msg"]["quote_exact"]
            text = r["text"].replace("|", "\\|")
            notes = notes.replace("|", "\\|")
            lines.append(f"| {r['id']} | {loc_str(r['loc'], lang)} | {text} | {law} | {notes} |")
    lines += ["", T["check_footer"], ""]
    return "\n".join(lines)


# ============================================================ list

KANJI = "〇一二三四五六七八九"


def int_to_kanji(n: int, cn: bool = False) -> str:
    if n == 0:
        return "〇" if not cn else "零"
    out = ""
    zero = False
    for unit, v in (("千", 1000), ("百", 100), ("十", 10), ("", 1)):
        d = n // v % 10
        if d == 0:
            if out and cn and n % v:
                zero = True
            continue
        if zero:
            out += "零"
            zero = False
        if unit and d == 1 and not (cn and (unit in ("千", "百") or (unit == "十" and out))):
            out += unit
        else:
            out += KANJI[d] + unit
    return out


def art_label(num: str, side: str, numerals: str, lang: str) -> str:
    parts = num.split(":")[0].split("-")
    if lang == "en":
        return "Art. " + "-".join(parts)
    cn = side == "CN"
    f = (lambda x: int_to_kanji(int(x), cn)) if numerals == "kanji" else (lambda x: x)
    head = f"第{f(parts[0])}条"
    for b in parts[1:]:
        head += ("之" if cn else "の") + f(b)
    return head


def cite_label(art: dict, side: str, numerals: str, lang: str, item_label: str | None = None) -> str:
    cn = side == "CN"
    f = (lambda x: int_to_kanji(int(x), cn)) if numerals == "kanji" and lang != "en" else (lambda x: x)
    s = art_label(art["num"], side, numerals, lang)
    if art.get("supplementary"):
        s = {"en": "Suppl. ", "zh": "附则"}.get(lang, "附则" if cn else "附則") + s
    if lang == "en":
        if art.get("paragraph"):
            s += f"({art['paragraph']})"
        if art.get("item"):
            s += f"({art['item']})" if art.get("paragraph") else f", item {art['item']}"
    else:
        if art.get("paragraph"):
            s += f"第{f(art['paragraph'])}" + ("款" if cn else "項")
        if art.get("item"):
            s += (f"第（{int_to_kanji(int(art['item']), True)}）项" if cn else f"第{f(art['item'])}号")
    if art.get("part") and lang != "en":
        s += art["part"]
    if art.get("num_to"):
        to = art_label(art["num_to"], side, numerals, lang)
        s += {"en": f"–{to.replace('Art. ', '')}", "zh": f"至{to}"}.get(lang, f"〜{to}") if lang != "ja" or not cn \
            else f"至{to}"
    return s


def cite_sort(art: dict):
    return (num_sort_key(art["num"]), int(art.get("paragraph") or 0), int(art.get("item") or 0),
            num_sort_key(art.get("num_to") or "0"))


def law_heading(name: str, law: dict | None, side: str | None, lang: str, numbered: bool = True) -> str:
    if law is None:
        return name
    L = law.get("law") or {}
    t = L.get("title") or name
    if side == "CN" or law.get("jurisdiction") == "CN":
        return f"《{t}》"
    return t + (f"（{L['law_number']}）" if L.get("law_number") and numbered else "")


def cmd_list(args):
    doc = load_json(args.cites)
    aliases = dict(doc.get("aliases") or {}, **dict(parse_aliases(args.alias)))
    laws = Laws(args.laws, aliases)
    T = LABELS[args.lang]
    groups = {}
    unknown = []
    for c in doc["citations"]:
        if not c["law"].get("name"):
            unknown.append(c)
            continue
        law = laws.find(c["law"])
        key = ("file", id(law)) if law else ("name", law_key(c["law"]["name"]))
        g = groups.setdefault(key, {"name": c["law"]["name"], "law": law, "cites": [], "first": c["id"]})
        g["cites"].append(c)
    order = list(groups.values())
    side_of = {r["key"]: r.get("side_guess") for r in doc.get("laws") or []}
    for g in order:
        g["side"] = (g["law"] or {}).get("jurisdiction") or side_of.get(law_key(g["name"]))
    if args.order == "law":
        order.sort(key=lambda g: ({"JP": 0, "CN": 1}.get(g["side"], 2), g["first"]))
    md = args.format == "md"
    out = []
    title = T["list_title"][args.style]
    out += [f"# {title}" if md else title, ""]
    multi_side = len({g["side"] for g in order}) > 1

    def uniq_sorted(cs):
        seen, arts = set(), []
        for c in cs:
            k = json.dumps(c["article"], sort_keys=True)
            if k not in seen:
                seen.add(k)
                arts.append(c["article"])
        if args.order == "law":
            arts.sort(key=cite_sort)
        def k(a):
            return (a["num"], bool(a.get("supplementary")))
        whole = {k(a) for a in arts if not (a.get("paragraph") or a.get("item") or a.get("num_to") or a.get("part"))}
        return [a for a in arts if k(a) not in whole or not (a.get("paragraph") or a.get("item") or a.get("part"))]

    cur_side = None
    if args.style == "table":
        cols = T["table_cols"]
        out += ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)] if md else ["\t".join(cols)]
    for g in order:
        side = g["side"] or "JP"
        head = law_heading(g["name"], g["law"], g["side"], args.lang)
        if multi_side and g["side"] != cur_side and args.style != "table":
            cur_side = g["side"]
            h = T["side"].get(g["side"] or "", T["side"]["?"])
            if out[-1] != "":
                out.append("")
            out += [f"## {h}" if md else f"【{h}】", ""]
        arts = uniq_sorted(g["cites"])
        if args.style == "list":
            labels = T["sep"].join(cite_label(a, side, args.numerals, args.lang) for a in arts)
            out.append(f"- {head} {labels}" if md else f"{head} {labels}")
        elif args.style == "table":
            for a in arts:
                where = T["sep"].join(dict.fromkeys(loc_str(c["loc"], args.lang) for c in g["cites"]
                                                    if c["article"] == a))
                row = [head, cite_label(a, side, args.numerals, args.lang), where]
                out.append("| " + " | ".join(x.replace("|", "\\|") for x in row) + " |" if md else "\t".join(row))
        else:  # appendix
            out += [(f"### {head}" if md else f"■ {head}"), ""]
            if g["law"] is None:
                out += [T["appendix_no_file"], ""]
                for a in arts:
                    out.append(("- " if md else "") + cite_label(a, side, args.numerals, args.lang))
                out.append("")
                continue
            L, S = g["law"].get("law") or {}, g["law"].get("source") or {}
            out += [T["appendix_version"].format(
                date=L.get("version_effective_date") or T["unknown"],
                status=T["status"].get(L.get("status"), L.get("status") or T["unknown"]),
                retrieved=(S.get("retrieved_at") or "")[:10], db=S.get("database") or "",
                url=S.get("web_url") or S.get("detail_url") or S.get("endpoint") or ""), ""]
            done = set()
            for a in arts:
                if a.get("supplementary"):
                    out += [cite_label(a, side, args.numerals, args.lang) + " " + T["suppl_not_printed"], ""]
                    continue
                rng = in_range(g["law"], a["num"], a["num_to"]) if a.get("num_to") else \
                    [x for x in [find_article(g["law"], a["num"])] if x]
                if not rng:
                    out += [cite_label(a, side, args.numerals, args.lang) + " " + T["not_found"], ""]
                    continue
                for art in rng:
                    if art["num"] in done:
                        continue
                    done.add(art["num"])
                    out += appendix_article(art, g["law"], md, T) + [""]
    if unknown:
        out += ["", (f"## {T['unknown_heading']}" if md else f"【{T['unknown_heading']}】"), ""]
        for c in unknown:
            out.append(("- " if md else "") + f"{c['text']}（{loc_str(c['loc'], args.lang)}）")
    text = "\n".join(out).rstrip() + "\n"
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)


def appendix_article(art: dict, law: dict, md: bool, T: dict) -> list[str]:
    """One article as printed in a statute book: (caption) / 第六条　text / ２　text / 　一　item."""
    label = art.get("label") or art["num"]
    jp = law.get("jurisdiction") == "JP"
    head = f"**{label}**" if md else label
    if art.get("deleted"):
        return [f"{head}　{T['deleted']}"]
    lines = [art["caption"]] if art.get("caption") else []
    paras = art.get("paragraphs") or []

    def items(xs, depth):
        for it in xs or []:
            lab = it.get("label") or ""
            lines.append(("　" * depth) + (lab + "　" if lab and jp else lab) + (it.get("text") or ""))
            items(it.get("subitems"), depth + 1)

    for i, p in enumerate(paras):
        if i == 0:
            prefix = head + "　"
        elif jp:
            prefix = (p.get("label") or str(p.get("num")).translate(
                str.maketrans("0123456789", "０１２３４５６７８９"))) + "　"
        else:
            prefix = ""
        lines.append(prefix + (p.get("text") or ""))
        items(p.get("items"), 1)
    if not paras:
        lines.append(head)
    if md:  # hard line breaks inside one Markdown paragraph
        lines = [l + "  " for l in lines[:-1]] + lines[-1:]
    return lines


# ============================================================ labels (fixed strings, ja / en / zh)

LABELS = {
    "ja": {
        "sep": "、", "unknown": "不明", "unknown_law": "(法令名不明)",
        "loc": {"line": "{n}行目", "para": "第{n}段落", "footnote": "脚注{n}", "endnote": "文末脚注{n}",
                "slide": "スライド{n}", "notes": "スライド{n}のノート"},
        "status": {"in_force": "現行", "not_yet_in_force": "未施行", "amended": "改正前の版", "repealed": "廃止",
                   "unknown": "不明"},
        "side": {"JP": "日本法", "CN": "中国法", "?": "国の不明な法令"},
        "check_title": "条文引用のチェック結果",
        "check_doc": "対象文書: {path}",
        "check_summary": "問題なし {ok} 件 / 要確認 {warning} 件 / 誤り {error} 件",
        "laws_heading": "照合に使った法令と版",
        "laws_cols": ["法令", "状態", "この版の施行日", "取得日時", "出典"],
        "heading": {"error": "誤り", "warning": "要確認", "ok": "問題なし"},
        "result_cols": ["ID", "場所", "引用", "法令", "結果"],
        "check_footer": "照合は公式データベースから取得した上記の版に対して機械的に行ったものです。条文の解釈や、引用が論旨を支えているかは判定していません。",
        "list_title": {"list": "引用条文一覧", "table": "引用条文一覧", "appendix": "参照条文"},
        "table_cols": ["法令", "条文", "出現箇所"],
        "unknown_heading": "法令名を特定できなかった引用",
        "appendix_version": "(この版の施行日 {date}、{status}。{db} から {retrieved} 取得。{url})",
        "appendix_no_file": "(条文を取得していないため本文なし)",
        "not_found": "(この版に見つかりません)",
        "suppl_not_printed": "(附則の条文は載せていません)",
        "deleted": "削除",
        "msg": {
            "law_inferred_context": "法令名は同じ段落の直前の引用から推定",
            "law_inferred_default": "法令名は指定された既定の法令",
            "law_inferred_same": "「同法」「同条」を直前の引用から解決",
            "law_unknown": "法令名を特定できない(文書中に法令名がない)",
            "law_not_loaded": "この法令の条文を取得していないため照合できない",
            "law_not_current": "法令が現行でない({status})。後継法・現行版を確認",
            "law_number_mismatch": "法令番号が違う(文書: {written} / 原文: {source})",
            "law_type_mismatch": "文書の「{written}」と照合した法令の種類({law_type})が合わない。法令の取り違えでないか確認",
            "unit_jp_in_cn": "中国法の款を「項」と書いている",
            "unit_cn_in_jp": "日本法の項・号を「款」「项」と書いている",
            "article_missing": "{label}は存在しない(最後の条文は{last})",
            "article_deleted": "{label}は削除されている",
            "range_reversed": "範囲の始めと終わりが逆",
            "paragraph_missing": "{label}に第{paragraph}{punit}はない(全{count}{punit})",
            "item_missing": "{label}に第{item}{iunit}はない(全{count}{iunit})",
            "suppl_not_checked": "附則の条文は照合していない(原文で確認)",
            "quote_exact": "引用文は原文と一致",
            "quote_variant": "引用文は字体(簡体字/日本の字体)の違いを除いて原文と一致",
            "quote_translation": "引用文は訳文とみられる(原文との照合はしていない)",
            "quote_other_paragraph": "引用文は条文にあるが、指定の項・号の中にはない",
            "quote_mismatch": "引用文が原文と一致しない(省略した箇所は「…」で示す)",
        },
    },
    "en": {
        "sep": ", ", "unknown": "unknown", "unknown_law": "(law not identified)",
        "loc": {"line": "line {n}", "para": "paragraph {n}", "footnote": "footnote {n}", "endnote": "endnote {n}",
                "slide": "slide {n}", "notes": "notes of slide {n}"},
        "status": {"in_force": "in force", "not_yet_in_force": "not yet in force", "amended": "superseded version",
                   "repealed": "repealed", "unknown": "unknown"},
        "side": {"JP": "Japanese law", "CN": "Chinese law", "?": "Country unknown"},
        "check_title": "Citation check",
        "check_doc": "Document: {path}",
        "check_summary": "OK {ok} / to review {warning} / wrong {error}",
        "laws_heading": "Laws and versions checked against",
        "laws_cols": ["Law", "Status", "Version in force from", "Retrieved", "Source"],
        "heading": {"error": "Wrong", "warning": "To review", "ok": "OK"},
        "result_cols": ["ID", "Where", "Citation", "Law", "Result"],
        "check_footer": "Checked mechanically against the versions above, fetched from the official databases. Whether a provision supports the argument was not judged.",
        "list_title": {"list": "Provisions cited", "table": "Provisions cited", "appendix": "Text of the provisions cited"},
        "table_cols": ["Law", "Provision", "Where"],
        "unknown_heading": "Citations without an identifiable law",
        "appendix_version": "(version in force from {date}, {status}; retrieved {retrieved} from {db}: {url})",
        "appendix_no_file": "(text not fetched)",
        "not_found": "(not found in this version)",
        "suppl_not_printed": "(supplementary provisions are not printed)",
        "deleted": "deleted",
        "msg": {
            "law_inferred_context": "law taken from the previous citation in the paragraph",
            "law_inferred_default": "law is the default law given",
            "law_inferred_same": "同法/同条 resolved from the previous citation",
            "law_unknown": "law not identified (no law name in the document)",
            "law_not_loaded": "law not fetched, so not checked",
            "law_not_current": "law is not current ({status}); check its successor or current version",
            "law_number_mismatch": "law number differs (document: {written} / source: {source})",
            "law_type_mismatch": "the document says \"{written}\" but the matched law is of type {law_type}; check that the right law was matched",
            "unit_jp_in_cn": "a Chinese 款 is written as 項",
            "unit_cn_in_jp": "a Japanese 項/号 is written as 款/项",
            "article_missing": "{label} does not exist (last article: {last})",
            "article_deleted": "{label} has been deleted",
            "range_reversed": "range runs backwards",
            "paragraph_missing": "{label} has no paragraph {paragraph} ({count} paragraphs)",
            "item_missing": "{label} has no item {item} ({count} items)",
            "suppl_not_checked": "supplementary provisions are not checked (check the source)",
            "quote_exact": "quotation matches the source",
            "quote_variant": "quotation matches apart from simplified/Japanese character forms",
            "quote_translation": "quotation looks like a translation (not checked against the source)",
            "quote_other_paragraph": "quotation is in the article but not in the paragraph/item cited",
            "quote_mismatch": "quotation does not match the source",
        },
    },
    "zh": {
        "sep": "、", "unknown": "不明", "unknown_law": "（无法确定法律名称）",
        "loc": {"line": "第{n}行", "para": "第{n}段", "footnote": "脚注{n}", "endnote": "尾注{n}",
                "slide": "第{n}张幻灯片", "notes": "第{n}张幻灯片的备注"},
        "status": {"in_force": "有效", "not_yet_in_force": "尚未生效", "amended": "已修改(旧版)", "repealed": "已废止",
                   "unknown": "不明"},
        "side": {"JP": "日本法", "CN": "中国法", "?": "国别不明"},
        "check_title": "法条引用核对结果",
        "check_doc": "文件: {path}",
        "check_summary": "无问题 {ok} 处 / 需确认 {warning} 处 / 错误 {error} 处",
        "laws_heading": "核对所依据的法律及版本",
        "laws_cols": ["法律", "时效性", "本版施行日期", "获取时间", "来源"],
        "heading": {"error": "错误", "warning": "需确认", "ok": "无问题"},
        "result_cols": ["ID", "位置", "引用", "法律", "结果"],
        "check_footer": "以上核对系依据从官方数据库获取的上述版本机械进行，未判断条文解释或引用是否支持论点。",
        "list_title": {"list": "引用法条一览", "table": "引用法条一览", "appendix": "参考条文"},
        "table_cols": ["法律", "条文", "出现位置"],
        "unknown_heading": "无法确定法律名称的引用",
        "appendix_version": "（本版施行日期 {date}，{status}。{retrieved} 获取自{db}。{url}）",
        "appendix_no_file": "（未获取条文）",
        "not_found": "（本版中不存在）",
        "suppl_not_printed": "（未收录附则条文）",
        "deleted": "删除",
        "msg": {
            "law_inferred_context": "法律名称根据同段前一处引用推定",
            "law_inferred_default": "法律名称为指定的默认法律",
            "law_inferred_same": "“同法”“同条”根据前一处引用确定",
            "law_unknown": "无法确定法律名称（文中未写明）",
            "law_not_loaded": "未获取该法律条文，无法核对",
            "law_not_current": "该法律并非现行有效（{status}），请确认后继法或现行版本",
            "law_number_mismatch": "法令编号不一致（文中: {written} / 原文: {source}）",
            "law_type_mismatch": "文中写作“{written}”，但对照的法令类型为{law_type}，请确认是否对错了法令",
            "unit_jp_in_cn": "中国法的“款”写成了“項”",
            "unit_cn_in_jp": "日本法的“項/号”写成了“款/项”",
            "article_missing": "不存在{label}（最后一条为{last}）",
            "article_deleted": "{label}已删除",
            "range_reversed": "范围起止颠倒",
            "paragraph_missing": "{label}没有第{paragraph}款（共{count}款）",
            "item_missing": "{label}没有第{item}项（共{count}项）",
            "suppl_not_checked": "未核对附则条文（请查阅原文）",
            "quote_exact": "引文与原文一致",
            "quote_variant": "除简体字/日本字形差异外，引文与原文一致",
            "quote_translation": "引文似为译文（未与原文核对）",
            "quote_other_paragraph": "引文见于该条，但不在所引的款、项中",
            "quote_mismatch": "引文与原文不一致",
        },
    },
}


# ============================================================ main

def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def dump(obj, path):
    text = json.dumps(obj, ensure_ascii=False, indent=2)
    if not path or path == "-":
        print(text)
    else:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(text + "\n", encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("extract", help="find the citations in a document")
    e.add_argument("doc")
    e.add_argument("--default-law", help="law for citations written without a law name (第5条)")
    e.add_argument("--alias", action="append", help="SHORT=FULL, e.g. 労基法=労働基準法 (repeatable)")
    e.add_argument("-o", "--out")
    c = sub.add_parser("check", help="check the citations against fetched laws")
    c.add_argument("cites")
    c.add_argument("laws", nargs="*")
    c.add_argument("--alias", action="append")
    c.add_argument("--lang", choices=sorted(LABELS), default="ja")
    c.add_argument("-o", "--out")
    c.add_argument("--md")
    li = sub.add_parser("list", help="format the cited provisions as a list")
    li.add_argument("cites")
    li.add_argument("laws", nargs="*")
    li.add_argument("--alias", action="append")
    li.add_argument("--style", choices=("list", "table", "appendix"), default="list")
    li.add_argument("--order", choices=("law", "appearance"), default="law")
    li.add_argument("--numerals", choices=("arabic", "kanji"), default="arabic")
    li.add_argument("--lang", choices=sorted(LABELS), default="ja")
    li.add_argument("--format", choices=("md", "text"), default="md")
    li.add_argument("-o", "--out")
    args = ap.parse_args(argv)
    {"extract": cmd_extract, "check": cmd_check, "list": cmd_list}[args.cmd](args)


if __name__ == "__main__":
    main()
