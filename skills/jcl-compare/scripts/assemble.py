#!/usr/bin/env python3
"""Merge comparison parts (work/parts/*.json) into one jcl-comparison JSON.

  assemble.py work/parts -o work/comparison.json

Each part is a JSON object holding a slice of the comparison. Parts are read in
file-name order (00_head.json, 10_P01-P03.json, ..., 90_tail.json). List fields
(pairs, absences, conclusions, ...) are concatenated; any other field may appear
in several parts only with the same value. Relative paths such as laws.*.file
are resolved against the output file, as for a hand-written comparison.json.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def assemble(parts):
    out, ids = {}, set()
    for name, part in parts:
        if not isinstance(part, dict):
            raise ValueError(f"{name}: part must be a JSON object")
        for k, v in part.items():
            if isinstance(v, list):
                out.setdefault(k, []).extend(v)
            elif k in out and out[k] != v:
                raise ValueError(f"{name}: '{k}' conflicts with an earlier part")
            else:
                out[k] = v
        for p in part.get("pairs") or []:
            if p.get("pair_id") in ids:
                raise ValueError(f"{name}: duplicate pair_id {p.get('pair_id')}")
            ids.add(p.get("pair_id"))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("parts_dir")
    ap.add_argument("-o", "--output", required=True)
    a = ap.parse_args()
    files = sorted(Path(a.parts_dir).glob("*.json"))
    if not files:
        sys.exit(f"no *.json in {a.parts_dir}")
    try:
        parts = [(f.name, json.loads(f.read_text(encoding="utf-8"))) for f in files]
        out = assemble(parts)
    except (ValueError, json.JSONDecodeError) as e:
        sys.exit(f"assemble: {e}")
    Path(a.output).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(files)} parts, {len(out.get('pairs') or [])} pairs -> {a.output}")


if __name__ == "__main__":
    main()
