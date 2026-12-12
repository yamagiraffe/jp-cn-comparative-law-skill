#!/usr/bin/env python3
"""Compute multilingual sentence embeddings for the articles of jcl-law files.

align.py and evaluate.py use these vectors as a "semantic" feature: the cosine
between a JP article and a CN article in a shared multilingual vector space.
Unlike the kanji / dictionary features, it does not depend on shared characters
or on a hand-made term list, so it carries over to new fields of law.

The vectors are cached per law in a JSON file (schema jcl-embeddings/0.1),
keyed by article id and the SHA-256 of the text that was embedded. Re-running
after a law is amended only embeds the articles whose text changed.

Optional: --descriptions FILE adds vectors for neutral functional descriptions
written per article ({"<article id>": "どの問題に、誰に、何を求めるか…"}).
align.py averages them with the text similarity when both sides have one.
This is experimental: template-generated descriptions lowered accuracy in our
evaluation (references/evaluation.md); hand- or agent-written ones are untested.

Backends (the first one installed is used):
  sentence-transformers  (pip install sentence-transformers)
  fastembed              (pip install fastembed; ONNX, no PyTorch)
The model is downloaded from Hugging Face on first use (network access needed).

Usage:
  embed.py --check [--model NAME]   # usable right now? JSON; exit 0 = ready, 1 = find candidates with bundle.py
  embed.py LAW.json [LAW2.json ...] [--model NAME] [--out-dir DIR] [--max-chars 400]
           [--descriptions desc.json]
Each article is embedded as "part／chapter／section caption body" (the path carries the structure:
CN code articles have no caption). An article longer than --max-chars is split at paragraph
boundaries into chunks ("v" = first chunk, "vs" = the rest); align.py uses the best chunk pair.
Output: DIR/<law file stem>.<model slug>.emb.json (default DIR: next to each law)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from jcl_common import iter_articles, load_law  # noqa: E402

SCHEMA = "jcl-embeddings/0.1"
# General-purpose multilingual models (no law-specific JP-ZH model is published). Default chosen with
# evaluate.py on references/gold/ (references/evaluation.md): multilingual-e5-large finds the right
# counterpart within the top 10 more often (0.85-0.97 vs 0.76-0.91 for MiniLM). MiniLM is the light option.
DEFAULT_MODEL = "intfloat/multilingual-e5-large"
LIGHT_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
MODEL_INFO = {  # download size (GB), license
    "intfloat/multilingual-e5-large": (2.24, "MIT"),
    "sentence-transformers/paraphrase-multilingual-mpnet-base-v2": (1.0, "Apache-2.0"),
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2": (0.22, "Apache-2.0"),
}


def model_size(model: str) -> str:
    gb = (MODEL_INFO.get(model) or (None,))[0]
    return f"{gb}GB" if gb else "サイズ不明"


def slug(model: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", model.split("/")[-1]).strip("-").lower()


def prefix_for(model: str) -> str:
    return "query: " if "e5" in model.lower() else ""  # E5 models expect a role prefix


def _ws(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def article_inputs(a: dict, max_chars: int) -> list[str]:
    """Texts to embed for one article: "part／chapter／section caption body".

    The path titles carry the structure (CN code articles have no caption, and a JP 罰則 article says
    nothing about penalties in its body). An article longer than max_chars is split at paragraph
    (項/款) boundaries into several chunks, each with the same head; align.py takes the best chunk pair."""
    head = _ws("／".join(p.get("title_plain") or p.get("title") or "" for p in a.get("path") or [])
               + " " + (a.get("caption") or ""))
    body = _ws(a.get("text") or "")
    room = max(max_chars - len(head) - 1, max_chars // 2)
    if len(body) <= room:
        return [_ws(head + " " + body)]
    paras = [_ws(p.get("text") or "") for p in a.get("paragraphs") or []] or [body]
    chunks, cur = [], ""
    for p in paras:
        for piece in (p[i:i + room] for i in range(0, len(p), room)) if p else ():
            if cur and len(cur) + 1 + len(piece) > room:
                chunks.append(cur)
                cur = ""
            cur = _ws(cur + " " + piece)
    if cur:
        chunks.append(cur)
    return [_ws(head + " " + c) for c in chunks]


def sha(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


class Encoder:
    def __init__(self, model: str):
        self.model, self.backend = model, None
        try:
            from sentence_transformers import SentenceTransformer  # type: ignore
            self._m = SentenceTransformer(model)
            self.backend = "sentence-transformers"
        except ImportError:
            try:
                from fastembed import TextEmbedding  # type: ignore
                self._m = TextEmbedding(model)
                self.backend = "fastembed"
            except ImportError:
                sys.exit("埋め込みには sentence-transformers か fastembed が必要です: pip install fastembed")

    def encode(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if self.backend == "sentence-transformers":
            vs = [list(map(float, v)) for v in self._m.encode(texts, batch_size=32, show_progress_bar=False)]
        else:
            vs = [list(map(float, v)) for v in self._m.embed(texts)]
        out = []
        for v in vs:
            n = math.sqrt(sum(x * x for x in v)) or 1.0
            out.append([round(x / n, 5) for x in v])
        return out


def cache_roots() -> list[Path]:
    import os
    import tempfile
    e = os.environ.get
    hub = e("HF_HUB_CACHE") or os.path.join(e("HF_HOME") or os.path.expanduser("~/.cache/huggingface"), "hub")
    return [Path(x) for x in (hub, e("SENTENCE_TRANSFORMERS_HOME"),
                              e("FASTEMBED_CACHE_PATH") or os.path.join(tempfile.gettempdir(), "fastembed_cache")) if x]


def model_cached(model: str, roots: list[Path]) -> bool:
    """Weights for the model are on disk. Looks at files only: never imports a backend or touches the network.
    ponytail: matches cache folder names by the model's last path segment (fastembed renames repos, e.g.
    qdrant/...-onnx-Q); a false positive surfaces later as a loud embed.py error, not a silent download."""
    name = model.split("/")[-1].lower()
    for root in roots:
        if not root.is_dir():
            continue
        for d in root.iterdir():
            if d.is_dir() and name in d.name.lower() and any(
                    f.suffix in (".onnx", ".safetensors", ".bin") for f in d.rglob("*")):
                return True
    return False


def reachable(url: str, seconds: float = 3.0) -> bool:
    """One HEAD-ish request with a hard total deadline (urlopen's timeout does not cover DNS)."""
    import threading
    import urllib.request
    ok = []

    def go():
        try:
            urllib.request.urlopen(url, timeout=seconds)
            ok.append(True)
        except Exception:
            pass
    t = threading.Thread(target=go, daemon=True)
    t.start()
    t.join(seconds)
    return bool(ok)


def check(model: str) -> dict:
    """Can embeddings be used right now? Never installs, downloads or loads a model; at most one 3 s probe."""
    import importlib.util
    import os
    backend = next((b for m, b in (("sentence_transformers", "sentence-transformers"), ("fastembed", "fastembed"))
                    if importlib.util.find_spec(m)), None)
    endpoint = os.environ.get("HF_ENDPOINT") or "https://huggingface.co"
    cached = hub = None
    if backend:
        cached = model_cached(model, cache_roots())
        if not cached:
            hub = reachable(endpoint)
    ready = bool(cached)
    if ready:
        note = "埋め込みをすぐ使えます。"
    elif not backend:
        note = ("埋め込み用のパッケージがありません。対応候補はモデルの判定(bundle.py)で探します。使うには pip install fastembed "
                f"(PyPI への通信許可が必要)のあと、初回にモデル({model_size(model)})を Hugging Face から取得します(数分。"
                f"軽い代わりは --model {LIGHT_MODEL}、0.22GB)。")
    elif hub:
        note = (f"モデルが手元にありません。初回取得({model_size(model)}、数分)をすれば使えます。それまでは対応候補をモデルの判定"
                f"(bundle.py)で探します。軽い代わりは --model {LIGHT_MODEL}(0.22GB、上位10件の正解率はやや低い)。")
    else:
        note = (f"モデルが手元になく、{endpoint} に接続できません。対応候補はモデルの判定(bundle.py)で探します。"
                f"使うには {endpoint} への通信を許可してからモデルを取得します。")
    return {"ready": ready, "recommend": "embedding" if ready else "bundle", "backend": backend, "model": model,
            "model_cached": cached, "hub_reachable": hub, "hub_endpoint": endpoint, "note": note}


def embed_law(law_path: Path, enc: Encoder, out_path: Path, max_chars: int, descriptions: dict) -> dict:
    law = load_law(law_path)
    old = {}
    if out_path.exists():
        prev = json.loads(out_path.read_text(encoding="utf-8"))
        if prev.get("model") == enc.model and prev.get("max_chars") == max_chars:
            old = prev
    pre = prefix_for(enc.model)
    result = {"schema": SCHEMA, "model": enc.model, "backend": enc.backend, "prefix": pre, "max_chars": max_chars,
              "law": {"file": law_path.name, "title": (law.get("law") or {}).get("title"),
                      "jurisdiction": law.get("jurisdiction"), "content_sha256": law.get("content_sha256")},
              "vectors": {}, "desc_vectors": {}}
    reused = 0
    for kind, items in (("vectors", [(a["id"], article_inputs(a, max_chars))
                                     for a in iter_articles(law, include_suppl=True)
                                     if a.get("id") and not a.get("deleted") and (a.get("text") or "").strip()]),
                        ("desc_vectors", [(i, [d]) for i, d in descriptions.items()
                                          if i.split(":", 1)[0] == law.get("jurisdiction") and d.strip()])):
        todo = []
        for aid, texts in items:
            texts = [pre + t for t in texts]
            h = sha("\n".join(texts))
            hit = (old.get(kind) or {}).get(aid)
            if hit and hit.get("sha") == h:
                result[kind][aid] = hit
                reused += 1
            else:
                todo.append((aid, h, texts))
        flat = enc.encode([t for _, _, ts in todo for t in ts])
        for aid, h, ts in todo:
            vs, flat = flat[:len(ts)], flat[len(ts):]
            result[kind][aid] = {"sha": h, "v": vs[0], **({"vs": vs[1:]} if len(vs) > 1 else {})}
    out_path.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"[info] {law_path.name}: {len(result['vectors'])} 条 (+記述 {len(result['desc_vectors'])}), "
          f"再利用 {reused} -> {out_path}", file=sys.stderr)
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("laws", nargs="*")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--out-dir")
    ap.add_argument("--max-chars", type=int, default=400)
    ap.add_argument("--descriptions", help='JSON {"<article id>": "neutral functional description"}')
    ap.add_argument("--check", action="store_true",
                    help="埋め込みをすぐ使えるかだけを確かめる(インストールもダウンロードもしない)")
    args = ap.parse_args()
    if args.check:
        if args.laws:
            ap.error("--check は法令ファイルと一緒に指定できません(確認だけを行い、埋め込みは作りません)")
        out = check(args.model)
        print(json.dumps(out, ensure_ascii=False, indent=2))
        sys.exit(0 if out["ready"] else 1)
    if not args.laws:
        ap.error("法令ファイルを指定してください(または --check)")
    desc = json.loads(Path(args.descriptions).read_text(encoding="utf-8")) if args.descriptions else {}
    enc = Encoder(args.model)
    for lp in map(Path, args.laws):
        d = Path(args.out_dir) if args.out_dir else lp.parent
        d.mkdir(parents=True, exist_ok=True)
        embed_law(lp, enc, d / f"{lp.stem}.{slug(args.model)}.emb.json", args.max_chars, desc)


if __name__ == "__main__":
    main()
