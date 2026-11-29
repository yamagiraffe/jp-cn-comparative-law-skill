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
  embed.py LAW.json [LAW2.json ...] [--model NAME] [--out-dir DIR] [--max-chars 400]
           [--descriptions desc.json]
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
DEFAULT_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


def slug(model: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", model.split("/")[-1]).strip("-").lower()


def prefix_for(model: str) -> str:
    return "query: " if "e5" in model.lower() else ""  # E5 models expect a role prefix


def article_input(a: dict, max_chars: int) -> str:
    return re.sub(r"\s+", " ", ((a.get("caption") or "") + " " + (a.get("text") or "")).strip())[:max_chars]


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
    for kind, items in (("vectors", [(a["id"], article_input(a, max_chars))
                                     for a in iter_articles(law, include_suppl=True)
                                     if a.get("id") and not a.get("deleted") and (a.get("text") or "").strip()]),
                        ("desc_vectors", [(i, d) for i, d in descriptions.items()
                                          if i.split(":", 1)[0] == law.get("jurisdiction") and d.strip()])):
        todo = []
        for aid, text in items:
            h = sha(pre + text)
            hit = (old.get(kind) or {}).get(aid)
            if hit and hit.get("sha") == h:
                result[kind][aid] = hit
                reused += 1
            else:
                todo.append((aid, h, pre + text))
        for (aid, h, _), v in zip(todo, enc.encode([t for _, _, t in todo])):
            result[kind][aid] = {"sha": h, "v": v}
    out_path.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"[info] {law_path.name}: {len(result['vectors'])} 条 (+記述 {len(result['desc_vectors'])}), "
          f"再利用 {reused} -> {out_path}", file=sys.stderr)
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("laws", nargs="+")
    ap.add_argument("--model", default=DEFAULT_MODEL)
    ap.add_argument("--out-dir")
    ap.add_argument("--max-chars", type=int, default=400)
    ap.add_argument("--descriptions", help='JSON {"<article id>": "neutral functional description"}')
    args = ap.parse_args()
    desc = json.loads(Path(args.descriptions).read_text(encoding="utf-8")) if args.descriptions else {}
    enc = Encoder(args.model)
    for lp in map(Path, args.laws):
        d = Path(args.out_dir) if args.out_dir else lp.parent
        d.mkdir(parents=True, exist_ok=True)
        embed_law(lp, enc, d / f"{lp.stem}.{slug(args.model)}.emb.json", args.max_chars, desc)


if __name__ == "__main__":
    main()
