#!/usr/bin/env python3
"""Build the trial zip handed to researchers who do not use GitHub.

The zip holds one folder, jcl-plugin/, that an agent can register as a local plugin
marketplace ("install this zip" -> the agent follows jcl-plugin/INSTALL.md):

  jcl-plugin/
    INSTALL.md                      instructions for the agent (from trial/INSTALL.md)
    .claude-plugin/plugin.json      as in the repo
    .claude-plugin/marketplace.json the repo's entry, with source "./" instead of the GitHub url
    plugin.json, gemini-extension.json, skills/, assets/, README*.md, LICENSE, NOTICE.md

Only files tracked by git are packed (when run in a checkout). Tests, evals and caches are
left out, as in the .plugin package. Python's zipfile is used
(not the macOS zip command) so non-ASCII file names get the UTF-8 flag.

Usage (from the repo root):
  python3 tools/build_trial_zip.py                 # -> out/jcl-trial-<version>.zip
  python3 tools/build_trial_zip.py -o DIR
"""
import argparse
import fnmatch
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TOP = "jcl-plugin"
SOURCES = [".claude-plugin", "skills", "assets", "plugin.json", "gemini-extension.json",
           "README.md", "README.ja.md", "README.zh-CN.md", "LICENSE", "NOTICE.md"]
EXCLUDE = ["*/marketplace.json", "*/tests/*", "*/evals/*", "*__pycache__*", "*.pyc",
           "*.DS_Store", "*.emb.json", "*/work/*", "*/out/*", "*/cache/*"]


def _tracked(repo: Path):
    """Files tracked by git (so untracked scratch files are never shipped), or None outside a checkout."""
    try:
        out = subprocess.run(["git", "-C", str(repo), "ls-files", "-z"], capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    return {p for p in out.decode("utf-8").split("\0") if p}


def files_to_pack(repo: Path = REPO):
    """Repo-relative POSIX paths copied as they are."""
    tracked = _tracked(repo)
    out = []
    for s in SOURCES:
        p = repo / s
        if p.is_file():
            out.append(s)
            continue
        for d, _, fs in os.walk(p):
            for f in fs:
                out.append((Path(d) / f).relative_to(repo).as_posix())
    return sorted(x for x in out
                  if (tracked is None or x in tracked) and not any(fnmatch.fnmatchcase(x, e) for e in EXCLUDE))


def local_marketplace(repo: Path = REPO) -> dict:
    market = json.loads((repo / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    for entry in market["plugins"]:
        entry["source"] = "./"
    return market


def build(out_dir: Path, repo: Path = REPO) -> Path:
    version = json.loads((repo / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
    out_dir.mkdir(parents=True, exist_ok=True)
    dest = out_dir / f"jcl-trial-{version}.zip"
    install = (repo / "trial" / "INSTALL.md").read_text(encoding="utf-8").replace("{version}", version)
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(f"{TOP}/INSTALL.md", install)
        z.writestr(f"{TOP}/.claude-plugin/marketplace.json",
                   json.dumps(local_marketplace(repo), ensure_ascii=False, indent=2) + "\n")
        for rel in files_to_pack(repo):
            z.write(repo / rel, f"{TOP}/{rel}")
    return dest


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-o", "--out-dir", default=str(REPO / "out"))
    a = ap.parse_args(argv)
    dest = build(Path(a.out_dir))
    with zipfile.ZipFile(dest) as z:
        n = len(z.namelist())
    print(f"{dest} ({n} files, {dest.stat().st_size / 1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
