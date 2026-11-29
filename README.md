<div align="center">

# jp-cn-comparative-law-skill

AI agent skills that fetch current Japanese and Chinese statutes from the official databases, compare them article by article, and check every quote against the source text.

**English** | [日本語](README.ja.md) | [简体中文](README.zh-CN.md)

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](#requirements)
[![Version](https://img.shields.io/badge/version-0.4.1-green.svg)](.claude-plugin/plugin.json)
[![Claude Skills](https://img.shields.io/badge/Claude-Skills-D97757?logo=anthropic&logoColor=white)](#quick-start)

[Quick start](#quick-start) · [Features](#features) · [Sample output](#sample-output) · [Skills](#skills) · [Advanced usage](#advanced-usage) · [License](#license)

</div>

Compares Japanese and Chinese statutes article by article and reports the differences with verbatim quotes. Name the laws you want to compare, and Claude handles everything from fetching the text to writing the report.

> [!WARNING]
> **Beta.** Commands, output formats and the `jcl-law` / `jcl-comparison` schemas may change without notice. Please report problems in [Issues](https://github.com/yamagiraffe/jp-cn-comparative-law-skill/issues).

<p align="center">
  <img src="assets/pipeline.en.svg" alt="Flow: fetch the current official text of Japanese and Chinese law, put both in the same format, match articles, note the differences, check them against the source (fixing and re-checking as needed), and write the report" width="100%">
</p>

> [!NOTE]
> Reports are written in Japanese. Chinese text is quoted in the original, and Chinese→Japanese translations are labelled as unofficial reference translations (参考訳(非公式)).

## Features

- **Official, current text**: Japanese law comes from the e-Gov Law API v2 and Chinese law from the National Database of Laws and Regulations (flk.npc.gov.cn). You can also request the version in force on a given date, or check whether a law has been repealed.
- **Every quote checked against the source**: a "no corresponding provision" claim needs supporting search terms, and a "stricter" or "looser" claim needs a stated basis. Low-confidence matches are marked for review (要確認).
- **An approach that fits the question**: functional, textual, structural, regulatory intensity, historical or contextual. A functional comparison matches articles by what they do rather than by number, so a standalone act can be compared with a code that is organized differently.
- **Simplified and Japanese kanji unified**: character forms are normalized before matching, so 环境 and 環境 count as the same term. Translations of Chinese text are labelled 参考訳(非公式) (unofficial).
- **Nothing extra to install**: the scripts need only Python 3.10+ and its standard library. Optional multilingual sentence embeddings make the alignment candidates more accurate.

## Quick start

### claude.ai (web / desktop)

1. Download `jp-cn-comparative-law.plugin` from [Releases](https://github.com/yamagiraffe/jp-cn-comparative-law-skill/releases).
2. In claude.ai, open **Plugins** in the sidebar → **Add** (top right) → **Upload plugin**, choose the file and upload.
3. In **Settings → Capabilities**, enable code execution and add these to the network allowlist (additional allowed domains):
   - `laws.e-gov.go.jp` (Japanese law)
   - `flk.npc.gov.cn`, `flkoss.obs-bj2.cucloud.cn` (Chinese law)
   - Only for embeddings: `huggingface.co`, `us.aws.cdn.hf.co`, `pypi.org`, `files.pythonhosted.org`
4. Ask:

   > 日本の環境基本法と中国の生态环境法典の総則を比べて

### Claude Code

```sh
git clone https://github.com/yamagiraffe/jp-cn-comparative-law-skill.git
cd jp-cn-comparative-law-skill
ln -s "$PWD/skills/jp-egov-law" ~/.claude/skills/jp-egov-law
ln -s "$PWD/skills/cn-flk-law"  ~/.claude/skills/cn-flk-law
ln -s "$PWD/skills/jcl-compare" ~/.claude/skills/jcl-compare
```

To use the skills in a single project, link them into that project's `.claude/skills/` instead.

### Things you can ask

- "Compare Japan's X Act with China's Y Law"
- "How do Japan and China differ in regulating Z?" (no law names needed; Claude finds the relevant laws)
- "Which Chinese article corresponds to Article 10 of the Basic Environment Act?"
- "Is China's Environmental Protection Law still in force?"

## Sample output

From [`skills/jcl-compare/examples/kihon_x_code/report.md`](skills/jcl-compare/examples/kihon_x_code/report.md) (Basic Environment Act × Ecological Environment Code, general provisions; translated here from the Japanese report):

| # | Topic | Japan | China | Relation | Key difference | Check |
|---|---|---|---|---|---|---|
| P03 | Territorial scope (extraterritoriality) | — | 第三条 | China only | Only China has an express extraterritorial provision. | ✓ |
| P05 | International cooperation | 第五条 | 第十四条 | Nearly equivalent | China expressly requires fulfilling treaty obligations and active participation in shaping international rules. | ✓ |
| P07 | Duties of local government | 第七条 | 第八条 | Partial | China makes local governments responsible for the environmental quality of their area; Japan only requires them to formulate and implement measures. | Review |
| P10 | Environment Day / National Ecology Day | 第十条 | 第十五条 | Nearly equivalent | Both designate a commemorative day by statute and run awareness activities (dates differ). | ✓ |

Each report states the version, effective date, retrieval time and source URL of each law, the chosen approach and its limits, and the verbatim quotes and confidence for each match.

## Skills

| Skill | Role | Source |
|---|---|---|
| [`jp-egov-law`](skills/jp-egov-law/) | Search, fetch and extract Japanese statutes | e-Gov Law API v2 |
| [`cn-flk-law`](skills/cn-flk-law/) | Search, fetch and extract Chinese statutes | National Database of Laws and Regulations |
| [`jcl-compare`](skills/jcl-compare/) | Normalize, align, verify, report | Output of the two above |

Both fetchers emit the shared `jcl-law/0.1` format (one law = one JSON file), which the comparer reads. Spec: [`jcl-law-0.1.md`](skills/jcl-compare/references/jcl-law-0.1.md)

```
skills/
  jp-egov-law/     SKILL.md, scripts/, LICENSE (MIT notice of the upstream fork)
  cn-flk-law/      SKILL.md, scripts/
  jcl-compare/     SKILL.md, scripts/, references/ (schemas, workflow, methodology, evaluation), examples/, tests/
tests/
  fixtures/env-law/{jp,cn}/   pre-fetched test data (environmental law)
```

## Advanced usage

### Requirements

- Python 3.10+. Fetching, normalizing, alignment, verification and reporting use only the standard library.
- Network access to the e-Gov Law API (`laws.e-gov.go.jp`) and the National Database (`flk.npc.gov.cn`, `flkoss.obs-bj2.cucloud.cn`) when fetching.

<details>
<summary><b>Semantic similarity with embeddings (optional, recommended)</b></summary>

<br>

`jcl-compare` can measure how close two articles are in meaning with multilingual sentence embeddings and use it to rank alignment candidates. On the gold sets, top-1 accuracy rose from 0.24–0.37 to 0.55–0.69 ([`evaluation.md`](skills/jcl-compare/references/evaluation.md)). Everything else works without it.

At the start of a comparison, Claude runs `python3 scripts/embed.py --check` to see within seconds whether embeddings are usable right now (library and model already present). If not, it installs and downloads nothing, proceeds cosine-only, and tells you. If you ask for embeddings, it explains what is needed and asks for your consent.

1. Install one library (fastembed is lighter and does not need PyTorch):

   ```sh
   pip install fastembed
   # or: pip install sentence-transformers
   ```

2. The first run downloads the model from Hugging Face (default `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, ~0.22 GB, Apache-2.0); later runs use the local cache (e.g. `~/.cache/huggingface`).
   On restricted networks, allow `huggingface.co` and `us.aws.cdn.hf.co` (depending on the CDN, also `cdn-lfs.hf.co` and `cas-bridge.xethub.hf.co`).

3. Embed both laws and pass them to `align.py`:

   ```sh
   cd skills/jcl-compare
   python3 scripts/embed.py work/jp.json work/cn.json --out-dir work/emb
   python3 scripts/align.py work/jp.json work/cn.json --chapter-cn 总则 \
       --embeddings work/emb/jp.*.emb.json work/emb/cn.*.emb.json -o work/cand.json --md work/cand.md
   ```

   Embeddings are cached per law in `*.emb.json` (not tracked by git); after an amendment only changed articles are re-embedded. For higher accuracy use `--model intfloat/multilingual-e5-large` (~2.2 GB), with the same model on both sides.

</details>

<details>
<summary><b>Rebuilding the plugin package</b></summary>

<br>

Run from the repository root:

```sh
python3 - <<'EOF'
# macOS zip does not set the UTF-8 filename flag, and claude.ai rejects uploads with Japanese/Chinese filenames.
# Python's zipfile sets the flag for non-ASCII names, so build the package with it.
# Each skill is self-contained. Test data (tests/) and prompt tests (evals/) are excluded.
import fnmatch, os, zipfile
src = ['.claude-plugin', 'skills', 'assets', 'README.md', 'README.ja.md', 'README.zh-CN.md', 'LICENSE', 'NOTICE.md']
exclude = ['*/tests/*', '*/evals/*', '*__pycache__*', '*.DS_Store', '*.emb.json']
with zipfile.ZipFile('jp-cn-comparative-law.plugin', 'w', zipfile.ZIP_DEFLATED) as z:
    for s in src:
        paths = [s] if os.path.isfile(s) else [os.path.join(d, f) for d, _, fs in os.walk(s) for f in fs]
        for p in sorted(paths):
            if not any(fnmatch.fnmatch(p, e) for e in exclude):
                z.write(p)
EOF
```

</details>

<details>
<summary><b>Tests</b></summary>

<br>

```sh
python3 -m unittest skills/jcl-compare/tests/test_jcl_compare.py
```

All tests run offline. Embedding tests use synthetic vectors, so no model download or fastembed is needed.

Prompt tests (`evals/`) run the skills end to end with Claude Code. They call the model, so they cost money and take about 15 minutes; the embedding cases assume fastembed and sentence-transformers are not installed.

```sh
claude plugin eval . --runs 1 --scaffold --allow-tools Bash Write Edit
```

</details>

### Known limitations

- Not yet confirmed: whether `embed.py --check` correctly detects a cached model when fastembed is installed, and whether the progress updates during a comparison appear on claude.ai.
- The flk.npc.gov.cn API is undocumented and may change without notice. If fetching Chinese law fails, check the cn-flk-law skill first.
- Tested mainly on environmental law (Basic Environment Act × Ecological Environment Code). Other fields have had little testing.

### About the test case

The test case is environmental law. In China, the Ecological Environment Code (《中华人民共和国生态环境法典》, in force 2026-08-15) repealed the Environmental Protection Law and others, so Japan's Basic Environment Act and related laws are aligned with articles of the Code.

## License

Copyright (C) 2026 Kosei Yamada ([@yamagiraffe](https://github.com/yamagiraffe)). This repository is licensed under the [GNU General Public License v3.0](LICENSE).

`skills/jp-egov-law/` is a fork of [HighBridgeDragon/jp-law-skill](https://github.com/HighBridgeDragon/jp-law-skill) (MIT License); the original copyright notice and MIT license text are kept in that directory's `LICENSE` (MIT code may be included in a GPLv3 project). See [`NOTICE.md`](NOTICE.md) for details.

> [!IMPORTANT]
> The output of these tools is not legal advice. Translations of Chinese text are unofficial. Always confirm important conclusions against the original text and with a qualified professional.
