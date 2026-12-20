#!/usr/bin/env python3
"""利用者向け手順書の導入コマンドが正本(install-commands.json)・公式の出典とずれていないかを確かめる。

    python3 docs/check_install.py --offline     # 手順書と正本の一致だけ(ネットワーク不要。テストから呼ぶ)
    python3 docs/check_install.py               # 上に加えて公式の出典とリンク切れも確かめる
    python3 docs/check_install.py --out r.md    # 結果を Markdown で書き出す(Issue の本文に使う)

終了コード: 0 = ずれなし、1 = ずれあり、2 = 取得できない出典・リンクがあっただけ(ずれは未確認)、
3 = このスクリプト自体のエラー。
標準ライブラリだけで動く。
"""
from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SPEC = REPO / "docs" / "install-commands.json"
UA = "jcl-install-watch (+https://github.com/yamagiraffe/jp-cn-comparative-law-skill)"
URL_RE = re.compile(r"https?://[^\s<>()\"'`\]|]+")


def load_spec(path: Path = SPEC) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def read_doc(rel: str) -> str:
    text = (REPO / rel).read_text(encoding="utf-8")
    if rel.endswith(".html"):
        text = html.unescape(re.sub(r"<[^>]+>", "", text))
    return text


def _as_list(v) -> list[str]:
    return v if isinstance(v, list) else [v]


# 登録したコマンドのすぐ後にこれ以外が続くなら、別のコマンド(オプションの追加など)とみなす
_CONT = re.compile(r"\s*[A-Za-z0-9|&;>$'\"-]")


def _occurrences(line: str, text: str) -> list[tuple[int, int]]:
    """line の中で text がコマンドとして完結している位置。"""
    spans = []
    for m in re.finditer(re.escape(text), line):
        if not _CONT.match(line, m.end()):
            spans.append((m.start(), m.end()))
    return spans


def check_docs(spec: dict) -> list[str]:
    """手順書と正本の一致。返り値は問題の一覧(空ならずれなし)。"""
    problems: list[str] = []
    texts = {rel: read_doc(rel) for rel in spec["docs"]}
    cmds = spec["commands"]
    for c in cmds:
        for rel in c["docs"]:
            if rel not in texts:
                problems.append(f"`{c['id']}` の docs にある `{rel}` が install-commands.json の docs 一覧にない")
            elif c["text"] not in texts[rel]:
                problems.append(f"`{rel}` に `{c['text']}` がない(正本 `{c['id']}`)")
    patterns = [re.compile(p) for p in spec["watch_patterns"]]
    for rel, text in texts.items():
        for lineno, line in enumerate(text.splitlines(), 1):
            covered = []
            for c in cmds:
                spans = _occurrences(line, c["text"])
                if spans and rel not in c["docs"]:
                    problems.append(f"`{rel}:{lineno}` に `{c['text']}` があるが、正本 `{c['id']}` の docs に `{rel}` がない")
                covered += spans
            for p in patterns:
                for m in p.finditer(line):
                    if not any(s <= m.start() < e for s, e in covered):
                        problems.append(f"`{rel}:{lineno}` の導入コマンドが正本にない: `{line.strip()[:160]}`")
    return problems


def _fetch_once(url: str, timeout: int) -> tuple[int, str]:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception as e:  # DNS、タイムアウトなど
        return 0, str(e)


def fetch(url: str, timeout: int = 30, tries: int = 3) -> tuple[int, str]:
    """接続不可と 5xx は間をおいて取り直す(一時的な不調で Issue を立てないため)。"""
    for i in range(tries):
        status, body = _fetch_once(url, timeout)
        if status and status < 500:
            break
        if i + 1 < tries:
            time.sleep(5 * (i + 1))
    return status, body


def _transient(status: int) -> bool:
    return status == 0 or status >= 500


def check_official(spec: dict, fetcher=fetch) -> tuple[list[str], list[str]]:
    """公式の出典に、コマンドと前提の記述が残っているか。(ずれ, 取得失敗) を返す。"""
    drift: list[str] = []
    unreachable: list[str] = []
    pages: dict[str, str | None] = {}
    for key, url in spec["sources"].items():
        status, body = fetcher(url)
        if status == 200 and body:
            pages[key] = body
            continue
        pages[key] = None
        if _transient(status) or status in (401, 403, 429):
            unreachable.append(f"{url} を取得できない(HTTP {status or body[:80]})")
        else:  # 404 など。出典が移ったら直すまで照合できないので、ずれとして知らせる
            drift.append(f"出典 `{key}` {url} が HTTP {status}。移転先を探して install-commands.json の sources を直す")
    for c in spec["commands"]:
        src = c["official"]["source"]
        body = pages[src]
        if body is None:
            continue
        for s in _as_list(c["official"].get("expect", c["text"])):
            if s not in body:
                drift.append(f"コマンド `{c['id']}`(`{c['text']}`): 公式 {spec['sources'][src]} に `{s}` が見当たらない")
    for f in spec["facts"]:
        body = pages[f["source"]]
        if body is None:
            continue
        for s in _as_list(f["expect"]):
            if s not in body:
                drift.append(f"前提 `{f['id']}`: 公式 {spec['sources'][f['source']]} に `{s}` が見当たらない。確かめる箇所: {f['used_in']}")
    return drift, unreachable


def _skipped(url: str, skip: list[str]) -> bool:
    """link_skip は「ホスト」か「ホスト/パスの先頭」。ホストはサブドメインも含む。"""
    rest = re.sub(r"^https?://", "", url)
    host = rest.split("/")[0]
    for s in skip:
        if "/" in s:
            if rest == s or rest.startswith(s + "/") or rest.startswith(s + "#"):
                return True
        elif host == s or host.endswith("." + s):
            return True
    return False


def doc_links(spec: dict) -> dict[str, list[str]]:
    links: dict[str, list[str]] = {}
    for rel in spec["docs"]:
        for u in URL_RE.findall(html.unescape((REPO / rel).read_text(encoding="utf-8"))):
            u = u.rstrip(".,;:、。)*_")
            if _skipped(u, spec["link_skip"]) or "{" in u:
                continue
            links.setdefault(u, []).append(rel)
    return links


def check_links(spec: dict, fetcher=fetch) -> tuple[list[str], list[str], list[str]]:
    """(リンク切れ = 404・410, 自動では判断できない = 401・403・429, 取得できない = 接続不可・5xx)。"""
    broken: list[str] = []
    manual: list[str] = []
    unreachable: list[str] = []
    for u, rels in sorted(doc_links(spec).items()):
        status, _ = fetcher(u)
        where = "、".join(sorted(set(rels)))
        if status in (404, 410):
            broken.append(f"{u}(HTTP {status}、{where})")
        elif status in (401, 403, 429):
            manual.append(f"{u}(HTTP {status}、{where})")
        elif _transient(status):
            unreachable.append(f"{u}(HTTP {status or '接続不可'}、{where})")
    return broken, manual, unreachable


def report(doc_problems, drift, unreachable, broken, manual) -> str:
    out = ["# 導入手順の点検結果", ""]
    sections = [
        ("手順書と正本(docs/install-commands.json)の不一致", doc_problems),
        ("公式の出典とのずれ", drift),
        ("リンク切れ", broken),
        ("取得できなかった出典・リンク(何度か取り直した。ずれは未確認)", unreachable),
        ("自動では判断できないリンク(手で開いて確かめる)", manual),
    ]
    for title, items in sections:
        if items:
            out += [f"## {title}", ""] + [f"- {i}" for i in items] + [""]
    if not (doc_problems or drift or broken or unreachable):
        out += ["ずれは見つからなかった。", ""]
    out += [
        "直し方: 公式の手順を確かめ、`docs/install-commands.json` と、そこに挙がっている手順書"
        "(README 3言語の「はじめての方へ」、`docs/getting-started.*`、`trial/handout.*`、`trial/INSTALL.md`)を合わせて直す。"
        "`trial/handout.*` を直したら PDF も作り直す。",
    ]
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--offline", action="store_true", help="手順書と正本の一致だけ確かめる")
    ap.add_argument("--out", type=Path, help="結果の Markdown を書き出す")
    a = ap.parse_args(argv)
    spec = load_spec()
    doc_problems = check_docs(spec)
    drift, unreachable, broken, manual = [], [], [], []
    if not a.offline:
        drift, unreachable = check_official(spec)
        broken, manual, link_unreachable = check_links(spec)
        unreachable += link_unreachable
    text = report(doc_problems, drift, unreachable, broken, manual)
    if a.out:
        a.out.write_text(text, encoding="utf-8")
    print(text, end="")
    if doc_problems or drift or broken:
        return 1
    return 2 if unreachable else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        import traceback

        traceback.print_exc()
        sys.exit(3)
