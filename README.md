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

[What it does](#what-it-does) · [Quick start](#quick-start) · [Getting started from scratch](#getting-started-from-scratch) · [Sample output](#sample-output) · [Skills](#skills) · [Advanced usage](#advanced-usage) · [For developers](#for-developers) · [License](#license)

</div>

Works with Claude (web, desktop and Claude Code), Codex, Gemini CLI, Cursor, GitHub Copilot and other agents that support Agent Skills.

> [!WARNING]
> **Beta.** Commands, output formats and the `jcl-law` / `jcl-comparison` schemas may change without notice. Please report problems in [Issues](https://github.com/yamagiraffe/jp-cn-comparative-law-skill/issues).

```mermaid
%%{init: {"theme": "base", "themeVariables": {"lineColor": "#397A67", "primaryTextColor": "#203A32", "edgeLabelBackground": "#F5F1E7"}}}%%
flowchart LR
    A["<b>① Fetch</b><br>official texts<br>in one format"]:::fetch --> B["<b>② Compare</b><br>find articles,<br>note differences"]:::match --> C["<b>③ Verify</b><br>check quotes<br>against source"]:::check --> R["<b>Report</b>"]:::report
    C -. fix .-> B
    classDef fetch fill:#F5F1E7,stroke:#397A67,color:#203A32
    classDef match fill:#DDE7DC,stroke:#397A67,color:#203A32
    classDef check fill:#FBF0D6,stroke:#C9874F,color:#203A32
    classDef report fill:#397A67,stroke:#397A67,color:#F8F5EC
```

## What it does

- **A comparison from one prompt**: say "Compare Japan's X Act with China's Y Law" and the agent fetches the statutes, matches the articles and writes the comparison report. No more collecting and uploading statutes by hand or giving detailed instructions.
- **Current Japanese and Chinese statutes, fetched automatically**: statutes come from the [e-Gov Law API v2](https://laws.e-gov.go.jp/apitop/) and the [National Database of Laws and Regulations](https://flk.npc.gov.cn/). This prevents hallucinations that come from relying on the model's memory or web search.
- **Choose an approach**: functional, textual, structural, regulatory intensity and more. For example, functional comparison works even when the two laws are organized differently.
- **Works in fields without a bilingual dictionary**: corresponding articles are found by combining kanji overlap, closeness in meaning and the agent's own reading, so fields with no Japanese–Chinese legal dictionary are covered too.
- **Quoted articles checked against the source**: after the report is written, its quotes are checked against the fetched statutes. Anything the agent is unsure of is marked 要確認 (needs review).

## Quick start

### claude.ai (web / desktop)

> [!TIP]
> New to coding agents? [Getting started from scratch](#getting-started-from-scratch) walks through installing Claude Code or a similar agent on your own computer and adding these skills. The web version works too, but on your own computer the embedding model used to find corresponding articles runs locally, which is faster and uses far fewer tokens.

> [!NOTE]
> **On the web version, the embedding model may not be available for finding corresponding articles.** The agent then reads all the candidate articles itself without narrowing them down first, so **token usage may be large**. When embeddings are unavailable, the agent shows an estimate before it starts, so you can decide whether that is acceptable. For regular use, we recommend installing Claude Code or a similar agent that can run the embedding model locally.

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

> [!NOTE]
> Replies and reports are written in the language you ask in: ask in English and you get an English report, and Japanese or Chinese work the same way (for other languages, the agent translates the report's fixed headings). Statute text is always quoted in the original, and translations into the report language are labelled as unofficial reference translations.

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
- Access to the statute databases (`laws.e-gov.go.jp`, `flk.npc.gov.cn`, `flkoss.obs-bj2.cucloud.cn`) when fetching.

### How matching articles are found

First, candidate articles are narrowed down on both sides; the agent then reads those candidates and compares their content. Candidates are listed in one of two ways, chosen automatically.

| Method | Used when | How good the candidates are (labour law) | Cost |
|---|---|---|---|
| Embeddings (computes how close articles are in meaning) | an embedding model is installed on your computer | top candidate correct: 44%; correct one in top 10: 94% | almost none |
| A model reads the articles and picks | embeddings are unavailable (e.g. claude.ai) | top candidate correct: 81%; correct one in top 3: 100% | many tokens |

Embeddings rarely put the right article first, but they do narrow the field to a few top candidates, so they are used as a filter that keeps the agent's token usage down. These figures are from a provisional gold set. Details: [`evaluation.md`](skills/jcl-compare/references/evaluation.md).

### Known limitations and issues

#### Methodological limitations

- **Matching on shared kanji**: character forms (simplified Chinese and Japanese kanji) are unified before matching. This assumes that the same kanji carries the same meaning in Japanese and Chinese, but in practice there are different-form synonyms and same-form false friends. Embeddings are now used alongside kanji overlap to address this, and we are looking into adding a Japanese–Chinese legal terminology dictionary.
- **How the comparison method is given**: the agent is only given the ideas behind the main approaches of comparative law as part of its prompt. There is no detailed comparison procedure, and no particular tool is enforced. Reference: 五十嵐清『比較法ハンドブック』(勁草書房, 2015).
- **General-purpose embedding model**: there is no existing model specialized in Japanese and Chinese law, so a general multilingual model is used for now. How this affects the results has not been tested, but legal language uses many terms and expressions that differ greatly from everyday language, so we are looking into a more suitable embedding model.

#### Verification scope

- Test conditions: the model was Claude (Opus 5.5), and the laws were mainly Japanese and Chinese environmental law (for labour law, only candidate accuracy was measured).
- The gold sets (three environmental, one labour) were written by an agent and are provisional; they have not been reviewed yet. We are looking for people who can help evaluate the skills, for example by building gold data.
- Installation on Cursor and GitHub Copilot is unverified.

#### What can be fetched

| | Can be fetched | Cannot be fetched |
|---|---|---|
| Japan (in [e-Gov](https://laws.e-gov.go.jp/)) | Constitution, Acts, Cabinet Orders, Imperial Ordinances, Ministerial Ordinances, Rules | notices (告示), circulars (通達), guidelines, local ordinances, treaties |
| China (in the [国家法律法规数据库](https://flk.npc.gov.cn/)) | 宪法, 法律, 行政法规, 监察法规, 地方性法规 (including 自治条例, 单行条例, 经济特区法规), 司法解释 | 部门规章, 地方政府规章, 规范性文件, standards (标准), treaties |

Also note:

- Documents without a 第X条 structure (such as Chinese 法律解释) fail to fetch.
- Chinese laws are read from the official DOCX, so tables, figures and annexes (附件) are not captured.
- The API of China's National Database of Laws and Regulations (flk.npc.gov.cn) is undocumented and may change without notice. It may be blocked from outside China.

#### Comparison scope

- You can compare several laws per country. The agent flags laws you may have missed but does not add them.
- Subordinate regulations (cabinet orders, ministerial ordinances, 行政法规 etc.) can be fetched but not yet compared. Case law and practice are out of scope.

#### Embedding model download and processing time

- The first run downloads the embedding model (about 2.2 GB).
- How long the similarity scoring takes depends on your computer and on the number of laws and articles involved.
- Example: a large law such as the 生态环境法典 (1,242 articles) takes around 10 minutes (4-core CPU; later runs use a cache).

## For developers

Layout, tests and package builds: [CONTRIBUTING.md](.github/CONTRIBUTING.md).

## License

Author: [@yamagiraffe](https://github.com/yamagiraffe). This repository is licensed under the [GNU General Public License v3.0](LICENSE).

`skills/jcl-jp/` is a fork of [HighBridgeDragon/jp-law-skill](https://github.com/HighBridgeDragon/jp-law-skill) (MIT License); the original copyright notice and MIT license text are kept in that directory's `LICENSE` (MIT code may be included in a GPLv3 project). See [`NOTICE.md`](NOTICE.md) for details.

> [!NOTE]
> The output of these tools is not legal advice. Translations of statute text are unofficial. Always confirm important conclusions against the original text and with a qualified professional.
