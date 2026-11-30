<div align="center">

# jp-cn-comparative-law-skill

AI agent skills that fetch current Japanese and Chinese statutes from the official databases, compare them article by article, and check every quote against the source text.

**English** | [日本語](README.ja.md) | [简体中文](README.zh-CN.md)

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](#requirements)
[![Version](https://img.shields.io/badge/version-0.8.0-green.svg)](.claude-plugin/plugin.json)
[![Agent Skills](https://img.shields.io/badge/Agent-Skills-D97757)](#quick-start)

[Features](#features) · [Quick start](#quick-start) · [Sample output](#sample-output) · [Skills](#skills) · [Advanced usage](#advanced-usage) · [For developers](#for-developers) · [License](#license)

</div>

Works with Claude (web, desktop and Claude Code), Codex, Gemini CLI, Cursor, GitHub Copilot and other agents that support Agent Skills.

> [!WARNING]
> **Beta.** Commands, output formats and the `jcl-law` / `jcl-comparison` schemas may change without notice. Please report problems in [Issues](https://github.com/yamagiraffe/jp-cn-comparative-law-skill/issues).

<p align="center">
  <img src="assets/pipeline.en.svg" alt="Flow: fetch the current official text of Japanese and Chinese law, put both in the same format, match articles, note the differences, check them against the source (fixing and re-checking as needed), and write the report" width="100%">
</p>

> [!NOTE]
> Replies and reports are written in the language you ask in: ask in English and you get an English report (Japanese and Chinese work the same way; for other languages the agent translates the report's fixed headings). Statute text is always quoted in the original, and translations into the report language are labelled as unofficial reference translations.

## Features

- **No statutes or prompts to prepare**: Legal scholars using AI, are you tired of hunting down statutes, uploading them to a chat and spelling out exactly how to compare them? With this skill you just ask, for example, "Compare Japan's X Act with China's Y Law", and it fetches the statutes, instructs itself how to compare them, and even organizes the correspondences and writes the report, all in one go.
- **Official, current text**: A plain AI agent relies on memory or web search, so it answers without looking at the original text. At worst, it makes up articles that do not exist, or cites news stories or someone's blog post. This skill fetches the current text from the official legal databases: Japanese law from the [e-Gov Law API v2](https://laws.e-gov.go.jp/apitop/) and Chinese law from the [National Database of Laws and Regulations](https://flk.npc.gov.cn/).
- **Catches the usual AI mistakes**: When AI compares statutes, it tends to paraphrase quotes or declare that a provision is missing without checking properly. And when you ask "Did you really use the original text?", it confidently answers "Yes!", yet somehow you can't quite believe it, right? This skill makes the AI agent verify the articles it handles against the original text fetched from the official databases. Anything the agent is unsure about is marked 要確認 (needs review).
- **An approach that fits the question**: Choose from functional, textual, structural, regulatory intensity comparison and more. A functional comparison matches articles by what they do, so jurisdictions can be compared even when their laws are organized differently.
- **Same procedure in any field of law**: corresponding articles are found by semantic similarity (embeddings) or by a model reading the articles, not by field-specific dictionaries. Environmental law, labour law and any other field go through the same steps.
- **Handles differences in kanji forms**: The world is full of AIs that can't tell kanji forms apart, and it gets really frustrating. This skill handles differences in character forms (for now, between the kanji used in Japan and simplified Chinese characters). For example, 环境 and 環境 are matched as the same term. Translations of statute text are labelled as unofficial reference translations.
- **Nothing extra to install**: Python 3.10+ is all you need. Embedding-based search for corresponding articles is also included, but it is heavy, so it is optional.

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

```
/plugin marketplace add yamagiraffe/jp-cn-comparative-law-skill
/plugin install jcl@jcl
```

### Codex

```sh
codex plugin marketplace add yamagiraffe/jp-cn-comparative-law-skill
codex plugin add jcl@jcl
```

Codex's default sandbox blocks network access. To fetch statutes, set `network_access = true` under `[sandbox_workspace_write]` in `~/.codex/config.toml`.

### Gemini CLI

```sh
gemini extensions install https://github.com/yamagiraffe/jp-cn-comparative-law-skill
```

### Cursor, GitHub Copilot and other agents

Any agent that supports [Agent Skills](https://agentskills.io) (SKILL.md) can install the three skills with the [skills CLI](https://github.com/vercel-labs/skills):

```sh
npx skills add yamagiraffe/jp-cn-comparative-law-skill --skill '*' -g          # choose agents interactively
npx skills add yamagiraffe/jp-cn-comparative-law-skill --skill '*' -g -a cursor # or name them
```

Drop `-g` to install into the current project only. Cursor can also load the repository as a plugin (`plugin.json` at the root follows the Agent Plugins standard).

If your agent sandboxes commands, allow network access to the domains listed under [Requirements](#requirements).

### Things you can ask

- "Compare Japan's X Act with China's Y Law"
- "How do Japan and China differ in regulating Z?" (no law names needed; the agent finds the relevant laws)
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
| [`jcl-jp`](skills/jcl-jp/) | Search, fetch and extract Japanese statutes | [e-Gov Law API v2](https://laws.e-gov.go.jp/apitop/) |
| [`jcl-cn`](skills/jcl-cn/) | Search, fetch and extract Chinese statutes | [National Database of Laws and Regulations](https://flk.npc.gov.cn/) |
| [`jcl-compare`](skills/jcl-compare/) | Normalize, align, verify, report | Output of the two above |

`jcl-jp` is a fork of [HighBridgeDragon/jp-law-skill](https://github.com/HighBridgeDragon/jp-law-skill) (MIT License).

## Advanced usage

### Requirements

- Python 3.10+. Fetching, normalizing, alignment, verification and reporting use only the standard library.
- Network access to the e-Gov Law API (`laws.e-gov.go.jp`) and the National Database (`flk.npc.gov.cn`, `flkoss.obs-bj2.cucloud.cn`) when fetching.

<details>
<summary><b>How candidates are found: embeddings (optional, recommended) or a model reading the articles</b></summary>

<br>

`jcl-compare` can measure how close two articles are in meaning with multilingual sentence embeddings and use it to rank alignment candidates. On the gold sets, a correct article is in the top 10 for 0.86–0.91 of articles (environmental law) and 0.88 (labour law) ([`evaluation.md`](skills/jcl-compare/references/evaluation.md)). Everything else works without it.

At the start of a comparison, the agent runs `python3 scripts/embed.py --check` to see within seconds whether embeddings are usable right now (library and model already present). If not, it installs and downloads nothing and has a model read the articles to pick candidates instead: lightweight sub-agents such as Haiku where sub-agents are available (Claude Code), or the agent itself where they are not (claude.ai), one bundle of articles at a time after narrowing by chapter (`bundle.py`). Because this uses many tokens, it shows you the estimated token count first and asks before going ahead. No field-specific dictionaries are used, so it works the same way in any field of law. If you ask for embeddings, it explains what is needed and asks for your consent.

| Method | When | Top candidate correct (labour law) | Correct in top 3 (labour law) | Rough cost |
|---|---|---|---|---|
| 1. Embeddings | library and model already present | 0.44 | 0.56 | almost none (no model calls) |
| 2. Lightweight sub-agents | Claude Code etc. | 0.81 | 1.00 | about 55,000 tokens of fixed overhead per sub-agent, plus the articles |
| 3. The agent itself | claude.ai etc. | not measured (same bundles as 2) | not measured | the articles only (less than 2 for two small laws) |

Figures are from the provisional Labour Contract Act × Labour Contract Law gold set. Every method only produces candidates: the agent decides the correspondences after reading the articles, and the report's limitations say which method produced the candidates.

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

</details>

### Known limitations

- Not yet confirmed: whether `embed.py --check` correctly detects a cached model when fastembed is installed, and whether the progress updates during a comparison appear on claude.ai.
- The flk.npc.gov.cn API is undocumented and may change without notice. If fetching Chinese law fails, check the jcl-cn skill first.
- Installation has been checked on Claude Code, Codex and Gemini CLI (the plugin loads and all three skills are found). Cursor and GitHub Copilot have not been checked yet, and full comparisons have so far been run only with Claude.
- Tested mainly on environmental law (Basic Environment Act × Ecological Environment Code). For labour law (Labour Contract Act × Labour Contract Law) only candidate accuracy has been measured. All gold sets are provisional, written by an agent and not yet reviewed by a legal expert.
- Each country can contribute several laws (a law set, `jcl-comparison/0.2`). You choose the laws; the agent only checks for omissions (laws the set cites, law-list searches) and tells you, without adding laws on its own. The search behind a "no provision" claim covers every law of that country's set (not laws outside it). Subordinate regulations such as enforcement orders are not included in law sets for now.
- When a model reads the articles (methods 2 and 3), it almost never answers that there is no corresponding article. The agent checks "no counterpart" by reading the articles.

## For developers

### Layout

Both fetchers emit the shared `jcl-law/0.1` format (one law = one JSON file), which the comparer reads. Spec: [`jcl-law-0.1.md`](skills/jcl-compare/references/jcl-law-0.1.md)

```
skills/
  jcl-jp/          SKILL.md, scripts/, LICENSE (MIT notice of the upstream fork)
  jcl-cn/          SKILL.md, scripts/
  jcl-compare/     SKILL.md, scripts/, references/ (schemas, workflow, methodology, evaluation), examples/, tests/
tests/
  fixtures/env-law/{jp,cn}/   pre-fetched test data (environmental law)
  fixtures/labor/{jp,cn}/     pre-fetched test data (labour law)
plugin.json                     Agent Plugins manifest (Codex, Cursor)
gemini-extension.json           Gemini CLI extension manifest
.claude-plugin/                 plugin.json (Claude), marketplace.json (Claude Code, Codex)
```

### About the test data

The main test case is environmental law. In China, the Ecological Environment Code (《中华人民共和国生态环境法典》, in force 2026-08-15) repealed the Environmental Protection Law and others, so Japan's Basic Environment Act and related laws are aligned with articles of the Code. A labour-law pair (Labour Contract Act × Labour Contract Law) is included to check that the skills are not tuned to environmental law.

<details>
<summary><b>Rebuilding the plugin package</b></summary>

<br>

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

## License

Author: Kosei Yamada (山田浩成, [@yamagiraffe](https://github.com/yamagiraffe)). This repository is licensed under the [GNU General Public License v3.0](LICENSE).

`skills/jcl-jp/` is a fork of [HighBridgeDragon/jp-law-skill](https://github.com/HighBridgeDragon/jp-law-skill) (MIT License); the original copyright notice and MIT license text are kept in that directory's `LICENSE` (MIT code may be included in a GPLv3 project). See [`NOTICE.md`](NOTICE.md) for details.

> [!NOTE]
> The output of these tools is not legal advice. Translations of statute text are unofficial. Always confirm important conclusions against the original text and with a qualified professional.
