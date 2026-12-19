# Contributing

Notes for developers. Agent-facing guidance (pipeline, architecture, conventions) is in [CLAUDE.md](../CLAUDE.md).

## Layout

Both fetchers emit the shared `jcl-law/0.1` format (one law = one JSON file), which the comparer reads. Spec: [`jcl-law-0.1.md`](../skills/jcl-compare/references/jcl-law-0.1.md)

```
skills/
  jcl-fetch-jp/          SKILL.md, scripts/, LICENSE (MIT notice of the upstream fork)
  jcl-fetch-cn/          SKILL.md, scripts/
  jcl-compare/     SKILL.md, scripts/, references/ (schemas, workflow, methodology, evaluation), examples/, tests/
tests/
  fixtures/env-law/{jp,cn}/   pre-fetched test data (environmental law)
  fixtures/labor/{jp,cn}/     pre-fetched test data (labour law)
plugin.json                     Agent Plugins manifest (Codex, Cursor)
gemini-extension.json           Gemini CLI extension manifest
.claude-plugin/                 plugin.json (Claude), marketplace.json (Claude Code, Codex)
trial/                          trial zip builder (build_zip.py), agent install guide in the trial zip (INSTALL.md), one-page handouts
```

## About the test data

The main test case is environmental law. In China, the Ecological Environment Code (《中华人民共和国生态环境法典》, in force 2026-08-15) repealed the Environmental Protection Law and others, so Japan's Basic Environment Act and related laws are aligned with articles of the Code. A labour-law pair (Labour Contract Act × Labour Contract Law) is included to check that the skills are not tuned to environmental law.

## Releases

Bump the version in `.claude-plugin/plugin.json` (and the other manifests, README badges and `trial/handout.*.html`; the tests check they match) and merge to `main`. [`.github/workflows/release.yml`](workflows/release.yml) then runs the tests, builds both packages below and creates the pre-release `v<version>` with generated notes; edit the notes afterwards. Nothing happens if that release already exists.

## Rebuilding the plugin package

Run from the repository root:

```sh
python3 - <<'EOF'
# macOS zip does not set the UTF-8 filename flag, and claude.ai rejects uploads with Japanese/Chinese filenames.
# Python's zipfile sets the flag for non-ASCII names, so build the package with it.
# Each skill is self-contained. Test data (tests/), prompt tests (evals/) and the marketplace manifest are excluded.
import fnmatch, os, zipfile
src = ['.claude-plugin', 'skills', 'assets', 'README.md', 'README.ja.md', 'README.zh-CN.md', 'LICENSE', 'NOTICE.md']
exclude = ['*/marketplace.json', '*/tests/*', '*/evals/*', '*__pycache__*', '*.DS_Store', '*.emb.json']
with zipfile.ZipFile('jp-cn-comparative-law.plugin', 'w', zipfile.ZIP_DEFLATED) as z:
    for s in src:
        paths = [s] if os.path.isfile(s) else [os.path.join(d, f) for d, _, fs in os.walk(s) for f in fs]
        for p in sorted(paths):
            if not any(fnmatch.fnmatch(p, e) for e in exclude):
                z.write(p)
EOF
```

## Building the trial zip (for people who do not use GitHub)

```sh
python3 trial/build_zip.py           # -> out/jcl-trial-<version>.zip
```

The zip holds one folder, `jcl-plugin/`, with installation instructions for the agent (`INSTALL.md`, from [`trial/INSTALL.md`](../trial/INSTALL.md)) and a local marketplace that points at the folder itself. The recipient asks Claude Code (or another agent) to "install this zip"; the agent unpacks it to `~/jcl-plugin`, registers it as a plugin and asks whether to set up the embedding model. The one-page handouts (A4; Japanese, English, Chinese) are `trial/handout.*.html`; open one in a browser and print it to PDF. Installation was checked with Claude Code, not yet with Codex.

## Tests

```sh
python3 -m unittest skills/jcl-compare/tests/test_jcl_compare.py
(cd skills/jcl-fetch-cn && python3 tests/test_parse.py)
(cd skills/jcl-fetch-jp && python3 -m unittest discover -s tests -p 'test_*.py')
(cd skills/jcl-fetch-jp && bash tests/test-law-text.sh && bash tests/test-source-url.sh)
```

All tests run offline. Embedding tests use synthetic vectors, so no model download or fastembed is needed.

Prompt tests (`evals/`) run the skills end to end with Claude Code. They call the model, so they cost money and take about 15 minutes; the embedding cases assume fastembed and sentence-transformers are not installed.

```sh
claude plugin eval . --runs 1 --scaffold --allow-tools Bash Write Edit
```

## Using embeddings by hand

The agent normally sets this up itself. To run it manually:

1. Install one library (fastembed is lighter and does not need PyTorch):

   ```sh
   pip install fastembed
   # or: pip install sentence-transformers
   ```

2. The first run downloads the model from Hugging Face (default: the general-purpose multilingual `intfloat/multilingual-e5-large`, ~2.2 GB, MIT); later runs use the local cache (e.g. `~/.cache/huggingface`).
   On restricted networks, allow `huggingface.co` and `us.aws.cdn.hf.co` (depending on the CDN, also `cdn-lfs.hf.co` and `cas-bridge.xethub.hf.co`).

3. Embed both laws and pass them to `align.py`:

   ```sh
   cd skills/jcl-compare
   python3 scripts/embed.py work/jp.json work/cn.json --out-dir work/emb
   python3 scripts/align.py work/jp.json work/cn.json --chapter-cn 总则 \
       --embeddings work/emb/jp.*.emb.json work/emb/cn.*.emb.json -o work/cand.json --md work/cand.md
   ```

   Embeddings are cached per law in `*.emb.json` (not tracked by git); after an amendment only changed articles are re-embedded. For a lighter model use `--model sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (~0.22 GB, slightly lower top-10 recall), with the same model on both sides.
