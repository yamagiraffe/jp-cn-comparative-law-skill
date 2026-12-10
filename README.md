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

**If you skip this step, or embeddings cannot be used**, comparisons still work. The agent has a model read the articles and pick candidates: a lightweight sub-agent where sub-agents are available (as in Claude Code), otherwise the agent itself. This can give more accurate candidates but uses many tokens (your AI service's usage), so the agent shows an estimated token count and asks before starting (where sub-agents are available, it shows estimates both for a sub-agent and for reading the articles itself, and lets you choose). See [How candidates are found](#how-candidates-are-found).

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

- Python 3.10+ (standard library only).
- Network access to `laws.e-gov.go.jp`, `flk.npc.gov.cn` and `flkoss.obs-bj2.cucloud.cn` when fetching.

### How candidates are found

Candidate articles are found in one of two ways. Either way, the agent reads the articles before deciding on correspondences.

| Method | When | Top candidate correct (labour law) | Cost |
|---|---|---|---|
| Embeddings | the library and model are already on your computer | 0.44 | almost none |
| A model reads the articles | otherwise | 0.81 (sub-agents) | many tokens; the agent shows an estimate and asks first |

Figures are from a provisional gold set. Details: [`evaluation.md`](skills/jcl-compare/references/evaluation.md).

### Known limitations

- Full comparisons have been run only with Claude, mainly on environmental law. The gold sets are provisional and not yet reviewed by a legal expert.
- Installation has not yet been checked on Cursor or GitHub Copilot.
- The flk.npc.gov.cn API is undocumented and may change without notice.
- You can compare several laws per country. The agent tells you about laws you may have missed but never adds them itself. Subordinate regulations (enforcement orders etc.) are not included yet.

## For developers

Layout, tests and package builds: [CONTRIBUTING.md](CONTRIBUTING.md).

## License

Author: Kosei Yamada (山田浩成, [@yamagiraffe](https://github.com/yamagiraffe)). This repository is licensed under the [GNU General Public License v3.0](LICENSE).

`skills/jcl-jp/` is a fork of [HighBridgeDragon/jp-law-skill](https://github.com/HighBridgeDragon/jp-law-skill) (MIT License); the original copyright notice and MIT license text are kept in that directory's `LICENSE` (MIT code may be included in a GPLv3 project). See [`NOTICE.md`](NOTICE.md) for details.

> [!NOTE]
> The output of these tools is not legal advice. Translations of statute text are unofficial. Always confirm important conclusions against the original text and with a qualified professional.
