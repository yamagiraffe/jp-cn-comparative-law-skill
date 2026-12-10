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

Never used a terminal? Four steps get you there. On your own computer, corresponding articles are found with a local embedding model, which is faster and uses far fewer tokens than the web version.

1. **Install Python 3.10 or later** from [python.org](https://www.python.org/downloads/). Windows: tick "Add python.exe to PATH" in the installer. macOS: when it finishes, double-click "Install Certificates.command" in Applications → Python 3.x.
2. **Install Claude Code** (needs a paid Claude plan). Open Terminal (macOS) or PowerShell (Windows), paste this and press Enter:

   ```sh
   # macOS, Linux
   curl -fsSL https://claude.ai/install.sh | bash
   ```

   ```powershell
   # Windows (PowerShell)
   irm https://claude.ai/install.ps1 | iex
   ```

3. **Make a working folder and start Claude Code.** Reports are saved in this folder. The first time, sign in with your Claude account in the browser.

   ```sh
   mkdir jcl-work
   cd jcl-work
   claude
   ```

4. **Add the skills.** Type these in Claude Code, then quit with `/exit` and start `claude` again:

   ```
   /plugin marketplace add yamagiraffe/jp-cn-comparative-law-skill
   /plugin install jcl@jcl
   ```

Now just ask, for example "Set up jcl so it can use embeddings", then "Compare the general provisions of Japan's Basic Environment Act and China's Ecological Environment Code". If something goes wrong, paste the error message to the agent.

Detailed steps for each OS, Codex and troubleshooting: [docs/getting-started.md](docs/getting-started.md).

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
