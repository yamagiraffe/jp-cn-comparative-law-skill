#!/usr/bin/env python3
"""Fetch Chinese laws from the official 国家法律法规数据库 (https://flk.npc.gov.cn).

Standard library only (Python 3.9+). Outputs the project's shared
``jcl-law/0.1`` JSON format so Chinese and Japanese statutes can be compared.

Subcommands
  search QUERY            list matching laws/versions (metadata only)
  get LAW                 fetch the official DOCX of one version and parse articles
  successor LAW           for a repealed law, find the in-force law that repealed it

Run ``flk.py <subcommand> -h`` for options. Exit codes: 0 ok, 2 needs a choice
(candidates printed), 3 not found, 4 article not found, 1 error.

Endpoint facts below were verified against the live site on 2026-11-28; see
SKILL.md "Verified API facts" for which points are verified vs. inferred.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from io import BytesIO
from xml.etree import ElementTree as ET

BASE = "https://flk.npc.gov.cn"
ALLOWED_FILE_HOSTS = {"flk.npc.gov.cn", "flkoss.obs-bj2.cucloud.cn"}
UA = "Mozilla/5.0 (compatible; jcl-cn-skill/0.1)"
SCHEMA = "jcl-law/0.1"

# 时效性 codes, verified from the site's own front-end bundle (2026-11-28):
#   {label:"尚未生效",key:4},{label:"有效",key:3},{label:"已修改",key:2},{label:"已废止",key:1}
SXX = {
    4: ("尚未生效", "not_yet_in_force"),
    3: ("有效", "in_force"),
    2: ("已修改", "amended"),
    1: ("已废止", "repealed"),
}
STATUS_TO_SXX = {v[1]: k for k, v in SXX.items()}
# 法律 category code list from /law-search/search/enumData (flfgfl → 法律).
LAW_CODES = [101, 102, 110, 120, 130, 140, 150, 155, 160, 170, 180, 190, 195, 200]

NUM = "[〇零一二三四五六七八九十百千万两0-9０-９]+"
SP = "[\\s　]"
ARTICLE_RE = re.compile(rf"^{SP}*第({NUM})条(?:之({NUM}))?(?:{SP}+|$)")
HEADING_RE = re.compile(rf"^{SP}*(第({NUM})(分编|编|章|节))(?:{SP}+(.*))?$")
ITEM_RE = re.compile(rf"^{SP}*[（(]({NUM})[）)]{SP}*")
LEVELS = {"编": "part", "分编": "subpart", "章": "chapter", "节": "section"}
LEVEL_ORDER = ["编", "分编", "章", "节"]
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


# ----------------------------------------------------------------- helpers

def now_iso() -> str:
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()


def cn_int(s: str) -> int:
    s = s.translate(str.maketrans("０１２３４５６７８９", "0123456789"))
    if s.isdigit():
        return int(s)
    digits = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
              "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
    units = {"十": 10, "百": 100, "千": 1000}
    total = section = digit = 0
    for ch in s:
        if ch in digits:
            digit = digits[ch]
        elif ch == "万":
            total += (section + digit) * 10000
            section = digit = 0
        elif ch in units:
            section += (digit or 1) * units[ch]
            digit = 0
        else:
            raise ValueError(f"not a numeral: {s}")
    return total + section + digit


def article_key(spec: str) -> str:
    """'第十条之一' / '10-1' / '10之1' / '10' → '10-1' / '10'."""
    t = re.sub(r"\s", "", str(spec))
    m = re.fullmatch(rf"第?({NUM})条?(?:(?:之|-|の)({NUM}))?", t)
    if not m:
        raise ValueError(f"bad article spec: {spec!r} (use 50, 第五十条, 10-1, 第十条之一)")
    return f"{cn_int(m.group(1))}" + (f"-{cn_int(m.group(2))}" if m.group(2) else "")


def parse_article_selection(spec: str):
    """'1,5,10..12,20-1' → (set of keys, list of (lo, hi) int ranges)."""
    keys, ranges = set(), []
    for part in re.split(r"[,，、]", spec):
        part = part.strip()
        if not part:
            continue
        m = re.fullmatch(r"(.+?)(?:\.\.|~|～|至)(.+)", part)
        if m:
            lo, hi = article_key(m.group(1)), article_key(m.group(2))
            ranges.append((int(lo.split("-")[0]), int(hi.split("-")[0])))
        else:
            keys.add(article_key(part))
    return keys, ranges


def norm_title(t: str | None) -> str:
    return re.sub(r"[《》\s　]", "", re.sub(r"<[^>]*>", "", t or ""))


STOP_MSG = ("STOP: 公式の取得元 flk.npc.gov.cn から取得できなかった。Web検索や他サイト・記憶で代替せず、"
            "作業を止めてユーザーに警告すること(ネットワーク許可に flk.npc.gov.cn と "
            "flkoss.obs-bj2.cucloud.cn が必要な可能性)。")

def http(url: str, data: bytes | None = None, headers: dict | None = None,
         timeout: int = 40, retries: int = 3) -> bytes:
    h = {"User-Agent": UA, "Accept": "application/json, */*"}
    h.update(headers or {})
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(url, data=data, headers=h,
                                         method="POST" if data is not None else "GET")
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except (urllib.error.URLError, ConnectionError, TimeoutError) as e:
            last = e
            if isinstance(e, urllib.error.HTTPError) and e.code not in (429, 500, 502, 503, 504):
                break
            time.sleep(1.5 * (i + 1))
    raise RuntimeError(f"request failed: {url.split('?')[0]}: {last}")


def api(path: str, body: dict | None = None) -> dict:
    data = json.dumps(body, ensure_ascii=False).encode() if body is not None else None
    hdr = {"Content-Type": "application/json;charset=utf-8"} if body is not None else {}
    raw = http(BASE + path, data, hdr)
    try:
        d = json.loads(raw)
    except ValueError:
        raise RuntimeError(f"non-JSON response from {path}")
    if d.get("code") != 200:
        raise RuntimeError(f"API {path} returned code={d.get('code')} msg={d.get('msg')}")
    return d


def cache_dir() -> str:
    d = os.environ.get("FLK_CACHE_DIR") or os.path.join(
        os.path.expanduser("~"), ".cache", "jcl-cn")
    os.makedirs(d, exist_ok=True)
    return d


# ----------------------------------------------------------------- API calls

def search(query: str, scope: str = "title", exact: bool = True,
           statuses: list[str] | None = None, laws_only: bool = False,
           page: int = 1, page_size: int = 20) -> dict:
    body = {
        "searchRange": 1 if scope == "title" else 2,   # 1=标题 2=正文 (front-end enum)
        "searchType": 1 if exact else 2,               # 1=精确 2=模糊 (observed behaviour)
        "searchContent": query,
        "sxrq": [], "gbrq": [], "gbrqYear": [], "zdjgCodeId": [],
        "sxx": [STATUS_TO_SXX[s] for s in (statuses or [])],
        "flfgCodeId": LAW_CODES if laws_only else [],
        "orderByParam": {"order": "-1", "sort": ""},
        "pageNum": page, "pageSize": page_size,
    }
    d = api("/law-search/search/list", body)
    return {"total": d.get("total", 0), "rows": [meta(r) for r in d.get("rows") or []]}


def meta(r: dict) -> dict:
    sxx = r.get("sxx")
    label, status = SXX.get(sxx, (None, "unknown"))
    return {
        "law_id": r.get("bbbs"),
        "title": re.sub(r"<[^>]*>", "", r.get("title") or "").strip(),
        "law_type": r.get("flxz"),
        "issuing_body": r.get("zdjgName"),
        "promulgation_date": r.get("gbrq"),
        "version_effective_date": r.get("sxrq"),
        "status": status,
        "status_label_zh": label,
        "sxx": sxx,
        "detail_url": f"{BASE}/detail?id={r.get('bbbs')}",
    }


def details(bbbs: str) -> dict:
    return api(f"/law-search/search/flfgDetails?bbbs={urllib.parse.quote(bbbs)}")["data"]


def download_docx(bbbs: str, use_cache: bool = True) -> tuple[bytes, str | None]:
    if not isinstance(bbbs, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", bbbs):
        raise ValueError(f"invalid FLK version id: {bbbs!r}")
    path = os.path.join(cache_dir(), f"{bbbs}.docx")
    side = path[:-5] + ".url"
    if use_cache and os.path.exists(path):
        with open(path, "rb") as f:
            blob = f.read()
        url = open(side, encoding="utf-8").read().strip() if os.path.exists(side) else None
        return blob, url
    d = api(f"/law-search/download/pc?format=docx&bbbs={urllib.parse.quote(bbbs)}")["data"]
    url = (d or {}).get("url") or ""
    host = urllib.parse.urlparse(url).hostname
    if not url.startswith("https://") or host not in ALLOWED_FILE_HOSTS:
        raise RuntimeError(f"unexpected download host: {host}")
    blob = http(url, timeout=120)
    if blob[:2] != b"PK":
        raise RuntimeError("downloaded file is not a DOCX")
    with open(path, "wb") as f:
        f.write(blob)
    with open(side, "w", encoding="utf-8") as f:
        f.write(url.split("?")[0])
    return blob, url.split("?")[0]


# ----------------------------------------------------------------- parsing

def docx_paragraphs(blob: bytes) -> list[str]:
    root = ET.fromstring(zipfile.ZipFile(BytesIO(blob)).read("word/document.xml"))
    out = []
    for p in root.iter(W + "p"):
        parts = []
        for n in p.iter():
            if n.tag == W + "t":
                parts.append(n.text or "")
            elif n.tag == W + "tab":
                parts.append("\t")
            elif n.tag in (W + "br", W + "cr"):
                parts.append("\n")
        t = "".join(parts)
        if t.strip():
            out.append(t)
    return out


def parse_law_text(paras: list[str]) -> dict:
    """Split DOCX paragraphs into title note, headings and articles.

    The DOCX starts with title, 题注 (adoption/amendment note) and a 目录 that
    repeats the headings. Headings are tracked as a stack; setting a level
    clears deeper ones, so stale TOC state is overwritten when the body starts.
    """
    stack: dict[str, dict] = {}
    articles: list[dict] = []
    notes: list[str] = []
    cur = None
    seen_article = False
    for raw in paras:
        line = raw.strip().strip("　")
        if not line:
            continue
        h = HEADING_RE.match(line)
        if h and not ARTICLE_RE.match(line):
            lvl = h.group(3)
            title = re.sub(r"[\s　]+", "", h.group(4) or "")
            for deeper in LEVEL_ORDER[LEVEL_ORDER.index(lvl):]:
                stack.pop(deeper, None)
            stack[lvl] = {"level": LEVELS[lvl], "num": str(cn_int(h.group(2))),
                          "label": h.group(1), "title": title}
            cur = None
            continue
        a = ARTICLE_RE.match(line)
        if a:
            seen_article = True
            label = f"第{a.group(1)}条" + (f"之{a.group(2)}" if a.group(2) else "")
            body = line[a.end():].strip()
            cur = {
                "num": article_key(label), "label": label, "caption": None,
                "path": [dict(stack[k]) for k in LEVEL_ORDER if k in stack],
                "paragraphs": [], "deleted": bool(re.fullmatch(r"[（(]?删除[）)]?", body)),
            }
            if body:
                cur["paragraphs"].append({"num": "1", "text": body, "items": []})
            articles.append(cur)
            continue
        if cur is None:
            if not seen_article and re.match(r"^[（(].*[）)]$", line, re.S):
                notes.append(line)
            continue
        it = ITEM_RE.match(line)
        if it and cur["paragraphs"]:
            par = cur["paragraphs"][-1]
            par["items"].append({"num": str(cn_int(it.group(1))),
                                 "label": line[:it.end()].strip(), "text": line[it.end():].strip()})
        else:
            cur["paragraphs"].append({"num": str(len(cur["paragraphs"]) + 1),
                                      "text": line, "items": []})
    return {"notes": notes, "articles": articles}


def select_articles(articles, spec=None, keyword=None, chapter=None):
    keys, ranges = parse_article_selection(spec) if spec else (set(), [])
    out = []
    for a in articles:
        if spec:
            base = int(a["num"].split("-")[0])
            if a["num"] not in keys and not any(lo <= base <= hi for lo, hi in ranges):
                continue
        if keyword and keyword not in article_text(a):
            continue
        if chapter and not any(chapter in (p["label"] + p["title"]) for p in a["path"]):
            continue
        out.append(a)
    return out


def article_text(a: dict) -> str:
    lines = []
    for p in a["paragraphs"]:
        lines.append(p["text"])
        lines.extend(f"{i['label']}{i['text']}" for i in p["items"])
    return "\n".join(lines)


# ----------------------------------------------------------------- selection

def choose_version(query: str, version_date: str | None, bbbs: str | None):
    """Return (selected meta, all exact-title versions) or raise Choice/NotFound."""
    if bbbs:
        d = details(bbbs)
        return meta(d), []
    res = search(query, page_size=100)
    exact = [r for r in res["rows"] if norm_title(r["title"]) == norm_title(query)]
    if not exact and not norm_title(query).startswith("中华人民共和国"):
        # 法律 are usually titled 中华人民共和国XX法; accept the short form.
        res2 = search("中华人民共和国" + norm_title(query), page_size=100)
        exact = [r for r in res2["rows"] if norm_title(r["title"]) == "中华人民共和国" + norm_title(query)]
    if not exact:
        res["rows"] = res["rows"][:15]
        raise NeedChoice("no exact title match; pick a full title or --bbbs", res)
    if version_date:
        hits = [r for r in exact if r["promulgation_date"] == version_date]
        if not hits:
            raise NeedChoice(f"no version promulgated on {version_date}", {"total": len(exact), "rows": exact})
        return hits[0], exact
    rank = {"in_force": 0, "not_yet_in_force": 1, "amended": 2, "repealed": 3, "unknown": 4}
    # in_force first; within the same status prefer the latest promulgation
    best_rank = min(rank[r["status"]] for r in exact)
    same = [r for r in exact if rank[r["status"]] == best_rank]
    same.sort(key=lambda r: r["promulgation_date"] or "", reverse=True)
    return same[0], exact


class NeedChoice(Exception):
    def __init__(self, msg, res):
        super().__init__(msg)
        self.res = res


def find_successors(title: str, since: str | None, verify: int = 5) -> list[dict]:
    """Heuristic: in-force laws whose text quotes 《title》; verified when the
    quoting article also says 废止 (repealed)."""
    res = search(f"《{norm_title(title)}》", scope="text", exact=True,
                 statuses=["in_force", "not_yet_in_force"], page_size=50)
    cands = [r for r in res["rows"] if norm_title(r["title"]) != norm_title(title)
             and (not since or (r["promulgation_date"] or "") >= since)]
    cands.sort(key=lambda r: (r["law_type"] != "法律", -(int((r["promulgation_date"] or "0").replace("-", "") or 0))))
    out = []
    for r in cands[:verify]:
        ev = None
        try:
            blob, _ = download_docx(r["law_id"])
            parsed = parse_law_text(docx_paragraphs(blob))
            for a in parsed["articles"]:
                t = article_text(a)
                if f"《{norm_title(title)}》" in t and "废止" in t:
                    ev = {"article": a["label"], "text": t}
                    break
        except Exception as e:  # keep going; report as unverified
            ev = {"error": str(e)}
        out.append({**r, "verified": bool(ev and "article" in ev), "evidence": ev})
    return out


# ----------------------------------------------------------------- output

def build_record(sel: dict, det: dict, parsed: dict, articles: list[dict],
                 file_url: str | None, others: list[dict], all_count: int) -> dict:
    m = meta(det) if det else sel
    return {
        "schema": SCHEMA,
        "jurisdiction": "CN",
        "language": "zh-Hans",
        "source": {
            "database": "国家法律法规数据库",
            "endpoint": f"{BASE}/law-search/search/flfgDetails?bbbs={m['law_id']}",
            "detail_url": m["detail_url"],
            "file_url": file_url,
            "retrieved_at": now_iso(),
            "law_id": m["law_id"],
            "revision_id": m["law_id"],
            "format": "docx",
            "sxx": m["sxx"],
        },
        "law": {
            "title": m["title"],
            "law_number": None,
            "law_type": m["law_type"],
            "issuing_body": m["issuing_body"],
            "promulgation_date": m["promulgation_date"],
            "version_effective_date": m["version_effective_date"],
            "last_amended_by": "\n".join(parsed["notes"]) or None,
            "status": m["status"],
            "status_label_zh": m["status_label_zh"],
            "related_documents": list({x.get("title"): {"title": x.get("title"), "type": x.get("busiType")}
                                       for x in (det or {}).get("xgzl") or []}.values()),
            "other_versions": [{k: o[k] for k in ("law_id", "promulgation_date", "version_effective_date", "status")}
                               for o in others if o["law_id"] != m["law_id"]],
        },
        "article_count_total": all_count,
        "articles": articles,
        "supplementary": [],
        "warnings": [],
    }


def render_text(rec: dict) -> str:
    L = rec["law"]
    head = (f"《{L['title']}》 {L['status_label_zh'] or L['status']}｜{L['law_type']}｜{L['issuing_body']}\n"
            f"公布 {L['promulgation_date']}  施行 {L['version_effective_date']}\n"
            f"出典 {rec['source']['detail_url']}  取得 {rec['source']['retrieved_at']}")
    if L["last_amended_by"]:
        head += f"\n题注 {L['last_amended_by']}"
    for w in rec["warnings"]:
        head += f"\n⚠ {w}"
    body = []
    for a in rec["articles"]:
        path = " ".join(f"{p['label']} {p['title']}" for p in a["path"])
        body.append(f"[{path}]\n{a['label']}　{article_text(a)}")
    return head + "\n\n" + "\n\n".join(body)


def emit(obj, fmt: str, out: str | None):
    s = render_text(obj) if fmt == "text" else json.dumps(obj, ensure_ascii=False, indent=2)
    if out:
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        with open(out, "w", encoding="utf-8") as f:
            f.write(s + "\n")
        print(json.dumps({"written": out, "articles": len(obj.get("articles", []))
                          if isinstance(obj, dict) else None}, ensure_ascii=False))
    else:
        print(s)


# ----------------------------------------------------------------- CLI

CHECK_BBBS = "96630961659b4d87a65b7b1c595097fa"  # any version id works; only 2 bytes of its DOCX are read


def _probe(url: str, n: int = 2, extra: dict | None = None) -> bytes:
    """One quick request so a blocked network fails fast. Only a connection reset is
    retried once: proxied sandboxes (e.g. claude.ai) drop the first connection at times."""
    req = urllib.request.Request(url, headers={"User-Agent": UA, **(extra or {})})
    for attempt in (1, 2):
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                return r.read(n) if n else r.read()
        except (urllib.error.URLError, ConnectionResetError) as e:
            reset = isinstance(e, ConnectionResetError) or isinstance(getattr(e, "reason", None), ConnectionResetError)
            if not reset or attempt == 2:
                raise
            time.sleep(2)


def cmd_check(a):
    hosts = {h: "untested" for h in sorted(ALLOWED_FILE_HOSTS)}
    try:
        d = json.loads(_probe(f"{BASE}/law-search/download/pc?format=docx&bbbs={CHECK_BBBS}", 0))
        url = ((d.get("data") or {}).get("url")) or ""
        if d.get("code") != 200 or urllib.parse.urlparse(url).hostname not in ALLOWED_FILE_HOSTS:
            raise RuntimeError(f"unexpected API response: code={d.get('code')}")
        hosts["flk.npc.gov.cn"] = "ok"
        if _probe(url, 2, {"Range": "bytes=0-1"}) != b"PK":
            raise RuntimeError("file host did not return a DOCX")
        hosts["flkoss.obs-bj2.cucloud.cn"] = "ok"
    except (RuntimeError, ValueError, urllib.error.URLError, ConnectionError, TimeoutError) as e:
        bad = next(h for h, v in hosts.items() if v != "ok")
        hosts[bad] = f"error: {e}"
    ok = all(v == "ok" for v in hosts.values())
    out = {"ok": ok, "source": "国家法律法规数据库 (flk.npc.gov.cn)", "hosts": hosts, "checked_at": now_iso()}
    if not ok:
        out["action"] = STOP_MSG
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if ok else 1


def cmd_search(a):
    res = search(a.query, scope=a.scope, exact=not a.fuzzy,
                 statuses=a.status.split(",") if a.status else None,
                 laws_only=a.laws_only, page=a.page, page_size=a.limit)
    if a.type:
        res["rows"] = [r for r in res["rows"] if r["law_type"] == a.type]
    res["retrieved_at"] = now_iso()
    emit(res, "json", None)
    return 0 if res["rows"] else 3


def cmd_get(a):
    try:
        sel, exact = choose_version(a.law, a.version_date, a.bbbs)
    except NeedChoice as e:
        emit({"status": "needs_choice", "reason": str(e), **e.res}, "json", None)
        return 2 if e.res.get("rows") else 3
    det = details(sel["law_id"])
    if norm_title(det.get("title")) != norm_title(sel["title"]) and not a.bbbs:
        raise RuntimeError("detail title does not match search result; aborting")
    blob, file_url = download_docx(sel["law_id"], use_cache=not a.no_cache)
    parsed = parse_law_text(docx_paragraphs(blob))
    if not parsed["articles"]:
        raise RuntimeError("DOCX downloaded but no 第X条 structure recognised")
    arts = select_articles(parsed["articles"], a.articles, a.keyword, a.chapter)
    rec = build_record(sel, det, parsed, arts, file_url, exact, len(parsed["articles"]))
    st = rec["law"]["status"]
    if st == "repealed":
        rec["warnings"].append("この版は已废止(廃止)。現行法は `successor` サブコマンドで確認すること。")
    elif st == "amended":
        rec["warnings"].append("この版は已修改(後の改正で置き換え済み)。現行版ではない。")
    elif st == "not_yet_in_force":
        rec["warnings"].append(f"尚未生效: {rec['law']['version_effective_date']} から施行。")
    if a.version_date is None and not a.bbbs and st != "in_force":
        newer = [o for o in exact if o["status"] == "in_force"]
        if newer:
            rec["warnings"].append("有効な版が別にある: " + newer[0]["law_id"])
    emit(rec, a.format, a.out)
    if (a.articles or a.keyword or a.chapter) and not arts:
        return 4
    return 0


def cmd_successor(a):
    try:
        sel, _ = choose_version(a.law, None, a.bbbs)
    except NeedChoice as e:
        emit({"status": "needs_choice", "reason": str(e), **e.res}, "json", None)
        return 2
    res = {"law": sel, "retrieved_at": now_iso(),
           "method": "全文検索で《法令名》を引用する有効な法令を探し、引用条文に「废止」があれば verified=true",
           "candidates": find_successors(sel["title"], sel["promulgation_date"], a.verify)}
    emit(res, "json", None)
    return 0 if any(c["verified"] for c in res["candidates"]) else 3


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("check", help="check that the official source is reachable (run first)")
    c.set_defaults(fn=cmd_check)

    s = sub.add_parser("search", help="search titles or full text")
    s.add_argument("query")
    s.add_argument("--scope", choices=["title", "text"], default="title")
    s.add_argument("--fuzzy", action="store_true", help="fuzzy instead of exact-phrase match")
    s.add_argument("--status", help="comma list: in_force,not_yet_in_force,amended,repealed")
    s.add_argument("--laws-only", action="store_true", help="only NPC/NPCSC 法律")
    s.add_argument("--type", help="filter by 宪法/法律/行政法规/监察法规/地方法规/司法解释 … after fetching")
    s.add_argument("--page", type=int, default=1)
    s.add_argument("--limit", type=int, default=20)
    s.set_defaults(fn=cmd_search)

    g = sub.add_parser("get", help="fetch and parse one law version")
    g.add_argument("law", nargs="?", default="", help="full title, e.g. 中华人民共和国生态环境法典")
    g.add_argument("--bbbs", help="exact version id (law_id) instead of title lookup")
    g.add_argument("--version-date", help="pick the version promulgated on YYYY-MM-DD")
    g.add_argument("--articles", help="e.g. 1,5,10..12,第十条之一")
    g.add_argument("--keyword", help="only articles containing this text")
    g.add_argument("--chapter", help="only articles under a heading containing this text")
    g.add_argument("--format", choices=["json", "text"], default="json")
    g.add_argument("--out", help="write to file instead of stdout")
    g.add_argument("--no-cache", action="store_true")
    g.set_defaults(fn=cmd_get)

    r = sub.add_parser("successor", help="find the law that repealed/replaced a law")
    r.add_argument("law", nargs="?", default="")
    r.add_argument("--bbbs")
    r.add_argument("--verify", type=int, default=5, help="max candidates to download and check")
    r.set_defaults(fn=cmd_successor)

    a = p.parse_args(argv)
    if a.cmd in ("get", "successor") and not (a.law or a.bbbs):
        p.error("give a law title or --bbbs")
    try:
        return a.fn(a)
    except RuntimeError as e:
        print(json.dumps({"status": "error", "error": str(e), "action": STOP_MSG}, ensure_ascii=False), file=sys.stderr)
        return 1
    except ValueError as e:
        print(json.dumps({"status": "error", "error": str(e)}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
