<div align="center">

<img src="assets/hikaku.svg" width="96" height="96" alt="">

# Hikaku

<sub>jp-cn-comparative-law-skill · plugin name <code>jcl</code></sub>

AI agent skills for retrieving current Japanese and Chinese statutes from official databases, comparing them article by article, and verifying every quotation against the source text.

**English** | [日本語](README.ja.md) | [简体中文](README.zh-CN.md)

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](#requirements)
[![Version](https://img.shields.io/badge/version-0.11.0-green.svg)](.claude-plugin/plugin.json)
[![Agent Skills](https://img.shields.io/badge/Agent-Skills-D97757)](#quick-start)

[What it does](#what-it-does) · [Quick start](#quick-start) · [Getting started from scratch](#getting-started-from-scratch) · [Sample output](#sample-output) · [Skills](#skills) · [Advanced usage](#advanced-usage) · [For developers](#for-developers) · [License](#license)

</div>

Works with Claude (web, desktop, and Claude Code), Codex, Gemini CLI, Cursor, GitHub Copilot, and other agents that support Agent Skills.

> [!WARNING]
> **Beta.** Commands, output formats, and the `jcl-law` / `jcl-comparison` schemas may change without notice. Please report problems in [Issues](https://github.com/yamagiraffe/jp-cn-comparative-law-skill/issues).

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

- **One-prompt comparisons**: Ask, "Compare Japan's X Act with China's Y Law." The agent retrieves both statutes, matches their articles, and writes a comparison report, without requiring you to collect and upload the texts or provide detailed instructions.
- **Current official texts**: Statutes are retrieved from Japan's [e-Gov Law API v2](https://laws.e-gov.go.jp/apitop/) and China's [National Database of Laws and Regulations](https://flk.npc.gov.cn/). This reduces reliance on the model's memory or general web searches, which may produce outdated or inaccurate text.
- **Multiple comparison approaches**: Choose functional, textual, structural, regulatory-intensity, or other approaches. Functional comparison, for example, can work even when the two laws are organized differently.
- **Support for fields without a bilingual dictionary**: The agent identifies corresponding articles using kanji overlap, semantic similarity, and its own analysis. This makes comparisons possible even in fields without a Japanese–Chinese legal dictionary.
- **Source-checked quotations**: After drafting the report, the agent checks quotations against the retrieved statutes. It marks anything it cannot verify confidently as 要確認 (needs review).

## Quick start

### claude.ai (web / desktop)

> [!TIP]
> New to coding agents? [Getting started from scratch](#getting-started-from-scratch) explains how to install Claude Code or a similar agent on your computer and add these skills. The web version works too, but running the embedding model locally to find corresponding articles is faster and uses far fewer tokens.

> [!NOTE]
> **The embedding model may not be available in the web version.** In that case, the agent reads all candidate articles without first narrowing the list, so **token usage can be high**. The agent shows an estimate before starting when embeddings are unavailable, so you can decide whether to proceed. For regular use, we recommend Claude Code or another agent that can run the embedding model locally.

1. Download `jp-cn-comparative-law.plugin` from [Releases](https://github.com/yamagiraffe/jp-cn-comparative-law-skill/releases).
2. In claude.ai, open **Plugins** in the sidebar → **Add** (top right) → **Upload plugin**, choose the file and upload.
3. In **Settings → Capabilities**, enable code execution and add these to the network allowlist (additional allowed domains):
   - `laws.e-gov.go.jp` (Japanese law)
   - `flk.npc.gov.cn`, `flkoss.obs-bj2.cucloud.cn` (Chinese law)
   - Only for embeddings: `huggingface.co`, `us.aws.cdn.hf.co`, `pypi.org`, `files.pythonhosted.org`
4. Ask the agent to compare laws, for example:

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

Codex's default sandbox blocks network access. To allow statute retrieval, set `network_access = true` under `[sandbox_workspace_write]` in `~/.codex/config.toml`.

### Gemini CLI

```sh
gemini extensions install https://github.com/yamagiraffe/jp-cn-comparative-law-skill
```

### Cursor, GitHub Copilot and other agents

Any agent that supports [Agent Skills](https://agentskills.io) (`SKILL.md`) can install the five skills with the [skills CLI](https://github.com/vercel-labs/skills):

```sh
npx skills add yamagiraffe/jp-cn-comparative-law-skill --skill '*' -g          # choose agents interactively
npx skills add yamagiraffe/jp-cn-comparative-law-skill --skill '*' -g -a cursor # or name them
```

Omit `-g` to install the skills in the current project only. Cursor can also load the repository as a plugin; the root-level `plugin.json` follows the Agent Plugins standard.

If your agent sandboxes commands, allow network access to the domains listed under [Requirements](#requirements).

### Things you can ask

- "Compare Japan's X Act with China's Y Law"
- "How do Japan and China differ in regulating Z?" (no law names needed; the agent finds the relevant laws)
- "Which Chinese article corresponds to Article 10 of the Basic Environment Act?"
- "Is China's Environmental Protection Law still in force?"

> [!NOTE]
> Replies and reports use the language of your prompt (English, Japanese, or Chinese). For other languages, the agent translates the report's standard headings. Statute text is always quoted in the original language; any translation into the report language is labelled as an unofficial reference translation.

## Getting started from scratch

New to the terminal? Follow these four steps to get started. On your computer, a local embedding model finds corresponding articles faster and with far fewer tokens than the web version.

1. **Install Python 3.10 or later** from [python.org](https://www.python.org/downloads/). Windows: tick "Add python.exe to PATH" in the installer. macOS: when it finishes, double-click "Install Certificates.command" in Applications → Python 3.x.
2. **Install Claude Code** (requires a paid Claude plan). Open Terminal (macOS or Linux) or PowerShell (Windows), paste the appropriate command, and press Enter:

   ```sh
   # macOS, Linux
   curl -fsSL https://claude.ai/install.sh | bash
   ```

   ```powershell
   # Windows (PowerShell)
   irm https://claude.ai/install.ps1 | iex
   ```

3. **Create a working folder and start Claude Code.** Reports are saved in this folder. The first time you run it, sign in to your Claude account in the browser.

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

Now ask, for example, "Set up jcl to use embeddings," followed by "Compare the general provisions of Japan's Basic Environment Act and China's Ecological Environment Code." If something goes wrong, paste the error message into the agent.

Detailed steps for each OS, Codex, and troubleshooting: [docs/getting-started.md](docs/getting-started.md).

## Sample output

From [`skills/jcl-compare/examples/kihon_x_code/report.md`](skills/jcl-compare/examples/kihon_x_code/report.md) (Basic Environment Act × Ecological Environment Code, general provisions; translated here from the Japanese report):

| # | Topic | Japan | China | Relation | Key difference | Check |
|---|---|---|---|---|---|---|
| P03 | Territorial scope (extraterritoriality) | — | 第三条 | China only | Only China has an express extraterritorial provision. | ✓ |
| P05 | International cooperation | 第五条 | 第十四条 | Nearly equivalent | China expressly requires fulfilling treaty obligations and active participation in shaping international rules. | ✓ |
| P07 | Duties of local government | 第七条 | 第八条 | Partial | China makes local governments responsible for the environmental quality of their area; Japan only requires them to formulate and implement measures. | Review |
| P10 | Environment Day / National Ecology Day | 第十条 | 第十五条 | Nearly equivalent | Both designate a commemorative day by statute and run awareness activities (dates differ). | ✓ |

Each report lists each law's version, effective date, retrieval time, and source URL; describes the chosen approach and its limitations; and provides verbatim quotations and a confidence level for each match.

## Skills

| Skill | Role | Source |
|---|---|---|
| [`jcl-fetch-jp`](skills/jcl-fetch-jp/) | Search, fetch and extract Japanese statutes | [e-Gov Law API v2](https://laws.e-gov.go.jp/apitop/) |
| [`jcl-fetch-cn`](skills/jcl-fetch-cn/) | Search, fetch and extract Chinese statutes | [National Database of Laws and Regulations](https://flk.npc.gov.cn/) |
| [`jcl-compare`](skills/jcl-compare/) | Normalize, align, verify, report | Output of the two above |
| [`jcl-cite-check`](skills/jcl-cite-check/) | Check the statute citations in a document (report, handout, paper, slides) against the official text | The document + text fetched with `jcl-fetch-jp` / `jcl-fetch-cn` |
| [`jcl-cite-list`](skills/jcl-cite-list/) | Make a formatted list, table or appendix (with the text) of the provisions a document cites | Same |

`jcl-cite-check` and `jcl-cite-list` can also be run as slash commands (Claude Code: `/jcl:jcl-cite-check draft.docx`, `/jcl:jcl-cite-list handout.docx appendix`; Codex: `$jcl-cite-check`). They read `.md`, `.txt`, `.docx` and `.pptx`; convert PDFs to text first.

Up to v0.10.0, `jcl-fetch-jp` and `jcl-fetch-cn` were named `jcl-jp` and `jcl-cn`.Updating the plugin replaces them; if you installed with `npx skills add`, remove the old ones.

`jcl-fetch-jp` is a fork of [HighBridgeDragon/jp-law-skill](https://github.com/HighBridgeDragon/jp-law-skill) (MIT License).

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

- **Matching by shared kanji**: Japanese kanji and simplified Chinese characters are normalized before matching. This assumes that shared characters have the same meaning in both languages, but synonyms may use different characters and identical forms may have different meanings. Embeddings are used alongside kanji overlap to address this; we are also exploring a Japanese–Chinese legal terminology dictionary.
- **Comparison methodology**: The prompt gives the agent the core ideas behind major comparative-law approaches, but does not prescribe a detailed procedure or require a particular tool. References: 五十嵐清『比較法ハンドブック』(勁草書房, 2015); 滝沢正『比較法』(三省堂, 2009). The skill contains no text from these books, only the rules derived from them with page references ([`methodology.md`](skills/jcl-compare/references/methodology.md)).
- **General-purpose embedding model**: No embedding model specialized in Japanese and Chinese law exists yet, so the skills use a general multilingual model. Its effect on results has not been tested. Because legal language contains many terms and expressions that differ from everyday usage, we are exploring more suitable models.

#### Verification scope

- **Test conditions**: Tests used Claude (Opus 5.5) and focused mainly on Japanese and Chinese environmental law. For labour law, only candidate accuracy was measured.
- **Provisional evaluation sets**: An agent created three environmental-law sets and one labour-law set. They have not yet been reviewed. Contributions to evaluation, including building gold-standard data, are welcome.
- **Unverified installations**: Installation in Cursor and GitHub Copilot has not been verified.

#### What can be fetched

| | Can be fetched | Cannot be fetched |
|---|---|---|
| Japan (in [e-Gov](https://laws.e-gov.go.jp/)) | Constitution, Acts, Cabinet Orders, Imperial Ordinances, Ministerial Ordinances, Rules | notices (告示), circulars (通達), guidelines, local ordinances, treaties |
| China (in the [国家法律法规数据库](https://flk.npc.gov.cn/)) | 宪法, 法律, 行政法规, 监察法规, 地方性法规 (including 自治条例, 单行条例, 经济特区法规), 司法解释 | 部门规章, 地方政府规章, 规范性文件, standards (标准), treaties |

Notes:

- Documents without a 第X条 structure (such as Chinese 法律解释) fail to fetch.
- Chinese laws are read from the official DOCX files, so tables, figures, and annexes (附件) are not captured.
- The API used by China's National Database of Laws and Regulations (flk.npc.gov.cn) is undocumented and may change without notice. Access may be blocked from outside China.

#### Comparison scope

- You can compare multiple laws for each country. The agent flags laws you may have missed but does not add them to the comparison.
- Subordinate regulations (such as cabinet orders, ministerial ordinances, and 行政法规) can be retrieved but are not yet compared. Case law and legal practice are out of scope.

#### Embedding model download and processing time

- The first run downloads the embedding model (about 2.2 GB).
- Similarity-scoring time depends on your computer and on the number of laws and articles involved.
- Example: a large law such as the 生态环境法典 (1,242 articles) takes around 10 minutes (4-core CPU; later runs use a cache).

## For developers

See [CONTRIBUTING.md](.github/CONTRIBUTING.md) for the repository layout, tests, and package builds.

## License

Created by [@yamagiraffe](https://github.com/yamagiraffe). This repository is licensed under the [GNU General Public License v3.0](LICENSE).

`skills/jcl-fetch-jp/` is a fork of [HighBridgeDragon/jp-law-skill](https://github.com/HighBridgeDragon/jp-law-skill) (MIT License); the original copyright notice and MIT license text are kept in that directory's `LICENSE` (MIT code may be included in a GPLv3 project). See [`NOTICE.md`](NOTICE.md) for details.

> [!NOTE]
> This tool does not provide legal advice. Translations of statutes are unofficial. Confirm important conclusions against the original text and consult a qualified professional.
