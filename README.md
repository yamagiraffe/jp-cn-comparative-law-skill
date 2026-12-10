<div align="center">

<img src="assets/hikaku.svg" width="96" height="96" alt="">

# Hikaku

<sub>jp-cn-comparative-law-skill · plugin name <code>jcl</code></sub>

AI agent skills that fetch current Japanese and Chinese statutes from the official databases, compare them article by article, and check every quote against the source text.

**English** | [日本語](README.ja.md) | [简体中文](README.zh-CN.md)

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](#requirements)
[![Version](https://img.shields.io/badge/version-0.10.0-green.svg)](.claude-plugin/plugin.json)
[![Agent Skills](https://img.shields.io/badge/Agent-Skills-D97757)](#quick-start)

[Features](#features) · [Quick start](#quick-start) · [Getting started from scratch](#getting-started-from-scratch) · [Sample output](#sample-output) · [Skills](#skills) · [Advanced usage](#advanced-usage) · [For developers](#for-developers) · [License](#license)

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

> [!TIP]
> New to coding agents? [Getting started from scratch](#getting-started-from-scratch) walks through installing Claude Code or a similar agent on your own computer and adding these skills. The web version works too, but on your own computer the embedding model used to find corresponding articles runs locally, which is faster and uses far fewer tokens.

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

## Getting started from scratch

This section is for readers who normally chat with Claude or ChatGPT in a web browser and have never used a terminal or a coding agent. It walks through everything needed to use these skills on your own computer.

### Why your own computer?

To find corresponding articles, the cheapest and fastest method is to run an **embedding model** (a pretrained AI model that measures how close two articles are in meaning) on your machine. The skills also work in claude.ai on the web ([Quick start](#claudeai-web--desktop)), but its code execution environment is set up afresh for each conversation, so the embedding model would have to be installed and downloaded every time. In practice the agent usually falls back to having a model read the articles (described below), which uses many more tokens.

We therefore recommend installing a **coding agent** (an AI such as Claude Code or Codex that works on your computer by running commands) and adding these skills and the embedding model to it. Once set up, you just ask in plain language, as in a chat.

Note that embeddings are cheap and fast, but their candidates are rougher than those from a model reading the articles (see the table in [Advanced usage](#advanced-usage)). Either way, the agent reads the articles before deciding on correspondences.

| | claude.ai on the web | Coding agent on your computer |
|---|---|---|
| Setup | Upload the plugin and change a few settings | The steps in this section (once) |
| How corresponding articles are found | Mostly by a model reading the articles (many tokens) | Embedding model (almost free) |
| Fetched laws and reports | Stay in the conversation | Saved in a folder on your computer |

The steps are:

1. Check what you need
2. Open a terminal
3. Install Python
4. Install a coding agent and sign in
5. Install the skills
6. Prepare the embedding model (optional, recommended)
7. Try it out

### 1. What you need

- **A computer**: macOS 13 or later, Windows 10 (1809 or later) or 11, or Linux (Ubuntu 20.04 or later, etc.), with at least 4 GB of RAM. Embeddings need disk space for the library and the model. Models range from about 0.2 to 2.2 GB, and the default model may change, so leaving about 3 GB free is a safe margin.
- **An internet connection**: laws are fetched from the e-Gov Law API (`laws.e-gov.go.jp`) and the National Database of Laws and Regulations (`flk.npc.gov.cn`, `flkoss.obs-bj2.cucloud.cn`). The embedding model is downloaded once from Hugging Face (`huggingface.co` and related hosts); this can be a download of up to about 2 GB. If your university or company network restricts these sites, ask your administrator.
- **A paid AI account** (one of):
  - Claude Code: a Claude Pro, Max, Team or Enterprise plan, or an Anthropic Console account. The free plan does not include Claude Code.
  - Codex: a ChatGPT Plus, Pro, Business, Edu or Enterprise plan.
- **Python 3.10 or later** (installed in step 3).

### 2. Open a terminal

A terminal is a window where you control the computer by typing commands. From here on, you copy a command from this README, paste it into the terminal and press Enter.

- **macOS**: in Finder, open Applications → Utilities → Terminal (or search for "Terminal" with Spotlight).
- **Windows**: search for "PowerShell" in the Start menu and open Windows PowerShell.

When a command finishes, the terminal is ready for the next one (the line starts with `%`, `$`, `>` or similar).

### 3. Install Python

The skills' scripts run on Python. First check whether it is installed:

```sh
python3 --version      # macOS, Linux
py --version           # Windows
```

If it prints `Python 3.10` or later (e.g. `Python 3.12.7`), go to the next step. If you see an error, or the version is 3.9 or lower, download and run an installer from [python.org](https://www.python.org/downloads/). We recommend 3.12 or 3.13 (the embedding library may not yet support a just-released version).

- **macOS**: if running `python3 --version` brings up a dialog offering to install developer tools, you can cancel it (the Python it installs is 3.9, which is too old). Follow the python.org installer, and **when it finishes, double-click "Install Certificates.command" in Applications → Python 3.x** (without this, fetching laws fails with a certificate error). Close and reopen the terminal and check `python3 --version` again.
- **Windows**: on the installer's first screen, **tick "Add python.exe to PATH"** before clicking "Install Now". Afterwards, reopen PowerShell and check `py --version`. On Windows, read `python3` in this README as `py`. If the agent stops because it cannot find `python3`, tell it "this is Windows, use py instead of python3".

### 4. Install a coding agent and sign in

Install either Claude Code or Codex. If unsure, pick the one that matches the AI service you already pay for (full comparisons have so far been run only with Claude).

#### Claude Code

1. Run this in the terminal:

   ```sh
   # macOS, Linux
   curl -fsSL https://claude.ai/install.sh | bash
   ```

   ```powershell
   # Windows (PowerShell)
   irm https://claude.ai/install.ps1 | iex
   ```

   On Windows, also install [Git for Windows](https://git-scm.com/downloads/win). The skills' steps include bash commands, which the agent cannot run as written without it.

2. Reopen the terminal and check that `claude --version` prints a version number.

3. Make a working folder, move into it and start Claude Code. Fetched laws and comparison reports are saved in this folder (`jcl-work` in your home folder).

   ```sh
   mkdir jcl-work
   cd jcl-work
   claude
   ```

   Next time you don't need `mkdir`: open the terminal, run `cd jcl-work`, then `claude`.

4. The first time, a browser opens; sign in with your Claude account. If asked whether to trust this folder, answer yes. The Claude Code prompt then appears in the terminal. Type `/exit` to quit.

If you prefer not to use a terminal, Claude Code is also available in the Claude desktop app; see the [official setup guide](https://code.claude.com/docs/en/setup). The steps in this README assume the terminal version.

#### Codex

1. Run this in the terminal:

   ```sh
   # macOS, Linux
   curl -fsSL https://chatgpt.com/codex/install.sh | sh
   ```

   ```powershell
   # Windows (PowerShell)
   powershell -ExecutionPolicy ByPass -c "irm https://chatgpt.com/codex/install.ps1 | iex"
   ```

2. Reopen the terminal, make a working folder, move into it and start `codex`. Fetched laws and comparison reports are saved in this folder (`jcl-work` in your home folder). Next time, run `cd jcl-work`, then `codex`.

   ```sh
   mkdir jcl-work
   cd jcl-work
   codex
   ```

3. Choose "Sign in with ChatGPT" and sign in to your ChatGPT account in the browser. Then quit Codex with `/quit`.

4. Codex blocks network access by default, so change its settings file `config.toml` to allow fetching laws. Open it with this command (it is created if missing):

   ```sh
   # macOS (opens in TextEdit)
   mkdir -p ~/.codex && touch ~/.codex/config.toml && open -e ~/.codex/config.toml
   ```

   ```powershell
   # Windows (opens in Notepad; answer Yes if asked to create the file)
   New-Item -ItemType Directory -Force "$env:USERPROFILE\.codex" | Out-Null; notepad "$env:USERPROFILE\.codex\config.toml"
   ```

   Add these two lines and save. If there is already a `[sandbox_workspace_write]` line, add only `network_access = true` below it. If TextEdit shows rich-text formatting controls, first choose Format → Make Plain Text.

   ```toml
   [sandbox_workspace_write]
   network_access = true
   ```

Installation methods may change. If something does not work, see the [official Codex repository](https://github.com/openai/codex).

### 5. Install the skills

- **Claude Code**: start `claude` and type these two lines one at a time. If asked where to install, choose the scope that covers all your projects (user). Then quit with `/exit` and start `claude` again.

  ```
  /plugin marketplace add yamagiraffe/jp-cn-comparative-law-skill
  /plugin install jcl@jcl
  ```

- **Codex**: run these in a terminal where Codex is not running, then start `codex`.

  ```sh
  codex plugin marketplace add yamagiraffe/jp-cn-comparative-law-skill
  codex plugin add jcl@jcl
  ```

For other agents, see [Quick start](#quick-start).

### 6. Prepare the embedding model (optional, recommended)

The skills work without this step, but with it, finding candidate articles becomes fast and almost free.

**The easiest way is to ask the agent.** Start it and ask:

> Set up jcl so it can use embeddings

The agent checks what is available, explains what is missing (installing a library, downloading the model) with the time and disk space it takes, and asks for your go-ahead. When it asks permission to run a command, read it and allow it (Codex asks for permission to run outside its sandbox, because the installation and download happen outside the working folder).

To do it yourself, run these in a terminal (outside the agent):

1. Install the embedding library (fastembed):

   ```sh
   python3 -m pip install fastembed     # Windows: py -m pip install fastembed
   ```

   If you get an `externally-managed-environment` error (for example when Homebrew's Python is used on macOS), paste the error to the agent and let it do the setup.

2. (Recommended) Choose where the model is kept. Unless told otherwise, fastembed saves the model in a temporary folder, where it may be deleted (e.g. on restart) and downloaded again.

   ```sh
   # macOS (zsh). Reopen the terminal afterwards
   echo 'export FASTEMBED_CACHE_PATH="$HOME/.cache/fastembed"' >> ~/.zshrc
   # On Linux (bash), use ~/.bashrc instead of ~/.zshrc
   ```

   ```powershell
   # Windows (PowerShell). Reopen PowerShell afterwards
   setx FASTEMBED_CACHE_PATH "$env:USERPROFILE\.cache\fastembed"
   ```

3. Download the model. Depending on the model it is about 0.2 to 2.2 GB, which can take tens of minutes on a slow connection, so do this when you have time and a fast connection:

   ```sh
   python3 -c "from fastembed import TextEmbedding; TextEmbedding('intfloat/multilingual-e5-large')"
   # On Windows, replace the leading python3 with py
   ```

   This is the default model at the time of writing, and the default may change. Ask the agent "check whether jcl can use embeddings" and see whether it reports `ready: true`. If it reports `ready: false`, download the model it names, following its explanation (or let the agent do it).

**If you skip this step, or embeddings cannot be used**, comparisons still work. The agent has a model read the articles and pick candidates: a lightweight sub-agent where sub-agents are available (as in Claude Code), otherwise the agent itself. This can give more accurate candidates but uses many tokens (your AI service's usage), so the agent shows an estimated token count and asks before starting (where sub-agents are available, it shows estimates both for a sub-agent and for reading the articles itself, and lets you choose). See "How candidates are found" (collapsed) under [Advanced usage](#advanced-usage) for details.

### 7. Try it out

Start the agent and begin with a light question:

> Is China's Environmental Protection Law still in force?

If it fetches the law's status from the National Database of Laws and Regulations and answers, for example, that it was repealed when the Ecological Environment Code took effect, fetching Chinese law works. Then ask for a comparison:

> Compare the general provisions of Japan's Basic Environment Act and China's Ecological Environment Code

The agent fetches the laws, chooses a comparison approach, finds corresponding articles, checks quotes against the source text and writes a report. It asks for permission to run commands several times along the way; read each request and allow it. Depending on the size of the laws, this takes from a few minutes to tens of minutes. The report (a Markdown file) is saved in your working folder. Replies and reports follow the language you ask in, so asking in Japanese or Chinese gives a report in that language.

### Troubleshooting

- **`python3` (`py`) not found**: make sure you reopened the terminal after installing Python. On Windows, check that you ticked "Add python.exe to PATH"; if not, reinstall.
- **`claude` or `codex` not found**: reopen the terminal. For Claude Code, `claude doctor` diagnoses the installation.
- **Fetching a law fails with `CERTIFICATE_VERIFY_FAILED` (macOS)**: "Install Certificates.command" has not been run after installing the python.org Python. See step 3.
- **Fetching a law fails**: the network may be restricted. Check that the domains in step 1 are reachable. When an official database cannot be reached, the skills stop rather than look for substitutes with web search.
- **Not sure what to do next**: just ask the agent (e.g. "I installed jcl. What should I do next?"). Pasting an error message and asking about it also helps.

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

These are two separate flows. With embeddings (flow A), every Japanese article is compared with every Chinese article, since that costs no tokens; nothing is narrowed by a map of laws and chapters, so no right answer is cut off by one. When a model reads the articles (flow B), the agent first narrows the Chinese side with such a map to save tokens. Because the map is written from chapter names, `bundle.py make` warns about the Chinese parts and chapters it leaves out, and `bundle.py rescue` re-checks the articles whose best candidate is weak against the openings of the articles outside the map. The cost of that step is shown up front with the rest.

| Method | When | Top candidate correct (labour law) | Correct in top 3 (labour law) | Rough cost |
|---|---|---|---|---|
| A. Embeddings (every article) | library and model already present | 0.44 | 0.56 | almost none (no model calls) |
| B. Lightweight sub-agents (map-narrowed) | Claude Code etc. | 0.81 | 1.00 | about 55,000 tokens of fixed overhead per sub-agent, plus the articles |
| B. The agent itself (map-narrowed) | claude.ai etc. | not measured (same bundles as the sub-agents) | not measured | the articles only (less than sub-agents for two small laws) |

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

- Not yet confirmed: whether the progress updates during a comparison appear on claude.ai. That `embed.py --check` detects a model cached by fastembed has been confirmed on Linux (fastembed 0.9.1), but not yet on macOS or Windows.
- The flk.npc.gov.cn API is undocumented and may change without notice. If fetching Chinese law fails, check the jcl-cn skill first.
- Installation has been checked on Claude Code, Codex and Gemini CLI (the plugin loads and all three skills are found). Cursor and GitHub Copilot have not been checked yet, and full comparisons have so far been run only with Claude.
- Tested mainly on environmental law (Basic Environment Act × Ecological Environment Code). For labour law (Labour Contract Act × Labour Contract Law) only candidate accuracy has been measured. All gold sets are provisional, written by an agent and not yet reviewed by a legal expert.
- Each country can contribute several laws (a law set, `jcl-comparison/0.2`). You choose the laws; the agent only checks for omissions (laws the set cites, law-list searches) and tells you, without adding laws on its own. The search behind a "no provision" claim covers every law of that country's set; statutes outside the set are checked with the official databases' full-text search, and if the term turns up there the report says the claim covers the set only (the Chinese full-text search also matches parts of a term, so its hits are leads to check). Subordinate regulations such as enforcement orders are not included in law sets for now.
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
tools/build_trial_zip.py        builds the trial zip for people who do not use GitHub
trial/                          agent install guide in the trial zip (INSTALL.md), one-page handouts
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
<summary><b>Building the trial zip (for people who do not use GitHub)</b></summary>

<br>

```sh
python3 tools/build_trial_zip.py      # -> out/jcl-trial-<version>.zip
```

The zip holds one folder, `jcl-plugin/`, with installation instructions for the agent (`INSTALL.md`, from [`trial/INSTALL.md`](trial/INSTALL.md)) and a local marketplace that points at the folder itself. The recipient asks Claude Code (or another agent) to "install this zip"; the agent unpacks it to `~/jcl-plugin`, registers it as a plugin and asks whether to set up the embedding model. The one-page handouts (A4; Japanese, English, Chinese) are `trial/handout.*.html`; open one in a browser and print it to PDF. Installation was checked with Claude Code, not yet with Codex.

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
