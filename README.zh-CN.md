<div align="center">

<img src="assets/hikaku.svg" width="96" height="96" alt="">

# Hikaku

<sub>jp-cn-comparative-law-skill · 插件名 <code>jcl</code></sub>

从官方数据库获取最新版日本与中国法律法规,逐条比较并对照原文核验的 AI 智能体技能集

[English](README.md) | [日本語](README.ja.md) | **简体中文**

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](#环境要求)
[![Version](https://img.shields.io/badge/version-0.10.0-green.svg)](.claude-plugin/plugin.json)
[![Agent Skills](https://img.shields.io/badge/Agent-Skills-D97757)](#快速开始)

[特点](#特点) · [快速开始](#快速开始) · [新手入门](#新手入门) · [输出示例](#输出示例) · [技能一览](#技能一览) · [进阶用法](#进阶用法) · [开发者指南](#开发者指南) · [许可证](#许可证)

</div>

可在 Claude(网页版、桌面版、Claude Code)、Codex、Gemini CLI、Cursor、GitHub Copilot 等支持 Agent Skills 的智能体中使用。

> [!WARNING]
> **测试版(Beta)。** 命令、输出格式以及 `jcl-law` / `jcl-comparison` 规范可能随时变更,恕不另行通知。如遇问题,请在 [Issues](https://github.com/yamagiraffe/jp-cn-comparative-law-skill/issues) 中反馈。

```mermaid
%%{init: {"theme": "base", "themeVariables": {"lineColor": "#397A67", "primaryTextColor": "#203A32", "edgeLabelBackground": "#F5F1E7"}}}%%
flowchart LR
    A["<b>① 获取</b><br>从官方数据库<br>获取最新文本"]:::fetch --> B["<b>② 对应与比较</b><br>查找对应条文<br>整理差异"]:::match --> C["<b>③ 对照原文</b><br>核对引文<br>与依据"]:::check --> R["<b>比较报告</b>"]:::report
    C -. 修正 .-> B
    classDef fetch fill:#F5F1E7,stroke:#397A67,color:#203A32
    classDef match fill:#DDE7DC,stroke:#397A67,color:#203A32
    classDef check fill:#FBF0D6,stroke:#C9874F,color:#203A32
    classDef report fill:#397A67,stroke:#397A67,color:#F8F5EC
```

> [!NOTE]
> 回答和报告使用您提问时所用的语言:用中文提问即得到中文报告(日语、英语同理;其他语言由 AI 翻译报告中的固定标题)。法律条文始终按原文引用,译成报告语言的译文标注为非官方参考译文。

## 特点

- **只需提出请求**:说一句"比较日本的○○法和中国的△△法",从获取法律、对应条文到撰写报告全部完成。无需上传法律,也无需写提示词。
- **使用官方最新版**:法律取自 [e-Gov 法令 API v2](https://laws.e-gov.go.jp/apitop/) 和[国家法律法规数据库](https://flk.npc.gov.cn/),不依赖 AI 的记忆或网络搜索。
- **引文全部与原文核对**:引文和"没有规定"的判断都与获取的原文核对验证。没有把握的地方标为"要確認"(需确认)。
- **可选比较方法**:功能比较、文本对照、结构比较、规制强度比较等。功能比较即使两部法律结构不同也能比较。
- **任何法律领域同一流程**:不使用按领域编写的词典。环境法、劳动法等都按同样的步骤运行。
- **兼容字形差异**:"环境"与"環境"按同一词比对。
- **只需 Python**:有 Python 3.10 以上即可运行。embedding 为可选功能。

## 快速开始

### claude.ai(网页版 / 桌面版)

> [!TIP]
> 没用过编程智能体?[新手入门](#新手入门)一步步说明如何在自己的电脑上安装 Claude Code 等智能体并装上这些技能。网页版也能用,但在本机可以运行用于查找对应条文的 embedding 模型,速度更快,token 消耗也少得多。

1. 从 [Releases](https://github.com/yamagiraffe/jp-cn-comparative-law-skill/releases) 下载 `jp-cn-comparative-law.plugin`。
2. 在 claude.ai 左侧栏打开"插件(Plugins)",点击右上角"添加(Add)"→"上传插件(Upload plugin)",选择该文件并上传。
3. 在"设置 → 功能(Capabilities)"中启用代码执行,并在网络白名单(额外允许的域名)中加入:
   - `laws.e-gov.go.jp`(日本法)
   - `flk.npc.gov.cn`、`flkoss.obs-bj2.cucloud.cn`(中国法)
   - 仅在使用 embedding 时:`huggingface.co`、`us.aws.cdn.hf.co`、`pypi.org`、`files.pythonhosted.org`
4. 提问:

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

Codex 的默认沙箱会阻止外部网络访问。如需获取法律条文,请在 `~/.codex/config.toml` 的 `[sandbox_workspace_write]` 中写入 `network_access = true`。

### Gemini CLI

```sh
gemini extensions install https://github.com/yamagiraffe/jp-cn-comparative-law-skill
```

### Cursor、GitHub Copilot 及其他智能体

支持 [Agent Skills](https://agentskills.io)(SKILL.md)的智能体,都可以用 [skills CLI](https://github.com/vercel-labs/skills) 安装这三个技能:

```sh
npx skills add yamagiraffe/jp-cn-comparative-law-skill --skill '*' -g          # 交互式选择要安装到的智能体
npx skills add yamagiraffe/jp-cn-comparative-law-skill --skill '*' -g -a cursor # 或直接指定
```

去掉 `-g` 则只安装到当前项目。Cursor 也可以把本仓库作为插件加载(根目录的 `plugin.json` 符合 Agent Plugins 标准)。

如果你的智能体在沙箱中执行命令,请允许访问[环境要求](#环境要求)中列出的域名。

### 可以这样提问

- "比较日本的○○法和中国的△△法"
- "中日在□□方面的规制有何不同?"(无需给出法律名称,智能体会自行查找对应法律)
- "与《环境基本法》第10条相当的中国条文是哪一条?"
- "中国的《环境保护法》还有效吗?"

## 新手入门

即使从未用过终端,也只需四步。在自己的电脑上可以用本地 embedding 模型查找对应条文的候选,比网页版更快,消耗的 token 也少得多。

1. **安装 Python 3.10 以上。** 从 [python.org](https://www.python.org/downloads/) 下载安装程序并运行。Windows 请在安装程序第一屏勾选"Add python.exe to PATH";macOS 安装完成后,在"应用程序"→"Python 3.x"中双击"Install Certificates.command"。
2. **安装 Claude Code**(需要 Claude 付费套餐)。打开终端(macOS)或 PowerShell(Windows),粘贴以下命令并按回车:

   ```sh
   # macOS, Linux
   curl -fsSL https://claude.ai/install.sh | bash
   ```

   ```powershell
   # Windows (PowerShell)
   irm https://claude.ai/install.ps1 | iex
   ```

3. **创建工作文件夹并启动 Claude Code。** 报告会保存在这个文件夹里。首次启动时在浏览器中登录 Claude 账号。

   ```sh
   mkdir jcl-work
   cd jcl-work
   claude
   ```

4. **添加技能。** 在 Claude Code 中输入以下两行,然后用 `/exit` 退出并重新启动 `claude`:

   ```
   /plugin marketplace add yamagiraffe/jp-cn-comparative-law-skill
   /plugin install jcl@jcl
   ```

之后只需提出请求,例如"让 jcl 可以使用 embedding""比较日本《环境基本法》和中国《生态环境法典》的总则"。遇到问题时,把错误信息直接粘贴给智能体询问即可。

各操作系统的注意事项、使用 Codex 的方法和常见问题见 [docs/getting-started.zh-CN.md](docs/getting-started.zh-CN.md)。

## 输出示例

摘自 [`skills/jcl-compare/examples/kihon_x_code/report.md`](skills/jcl-compare/examples/kihon_x_code/report.md)(《环境基本法》×《生态环境法典》总则;此处由日语报告翻译):

| # | 观点 | 日本 | 中国 | 关系 | 主要差异 | 核验 |
|---|---|---|---|---|---|---|
| P03 | 地域适用范围(域外适用) | — | 第三条 | 仅中国 | 只有中国有域外适用的明文规定。 | ✓ |
| P05 | 国际合作 | 第五条 | 第十四条 | 基本相当 | 中国明确规定履行条约义务,并积极参与国际规则的研究与制定。 | ✓ |
| P07 | 地方政府的职责 | 第七条 | 第八条 | 部分对应 | 中国要求地方政府对本行政区域的环境质量负责;日本仅规定制定和实施措施的职责。 | 需确认 |
| P10 | 环境日 / 全国生态日 | 第十条 | 第十五条 | 基本相当 | 两国都以法律设立环境纪念日并开展宣传活动(日期不同)。 | ✓ |

报告中还会写明各法律的版本、施行日期、获取时间和出处 URL,所选比较方法及其局限,以及每项对应的原文引用和置信度。

## 技能一览

| 技能 | 作用 | 数据来源 |
|---|---|---|
| [`jcl-jp`](skills/jcl-jp/) | 检索、获取、提取日本法律条文 | [e-Gov 法令 API v2](https://laws.e-gov.go.jp/apitop/) |
| [`jcl-cn`](skills/jcl-cn/) | 检索、获取、提取中国法律条文 | [国家法律法规数据库](https://flk.npc.gov.cn/) |
| [`jcl-compare`](skills/jcl-compare/) | 规范化、条文对应、差异核验、报告 | 上述两者的输出 |

`jcl-jp` 是 [HighBridgeDragon/jp-law-skill](https://github.com/HighBridgeDragon/jp-law-skill)(MIT License)的分支(fork)。

## 进阶用法

### 环境要求

- Python 3.10 以上(仅使用标准库)。
- 获取时需要能访问 `laws.e-gov.go.jp`、`flk.npc.gov.cn` 和 `flkoss.obs-bj2.cucloud.cn`。

### 如何查找对应条文的候选

比较时,先为日本的每一条列出中国方面可能与之对应的条文作为候选,再由智能体实际阅读这些候选并确定对应关系。候选的列出方式有两种,根据环境自动选择。

| 方式 | 何时使用 | 候选质量(劳动法评测) | 费用 |
|---|---|---|---|
| embedding(计算条文语义的接近程度) | 本地电脑已安装 embedding 模型 | 首位正确:44%;前10位含正确:94% | 几乎为零 |
| 由模型阅读条文并挑选 | 无法使用 embedding 时(如网页版) | 首位正确:81%;前3位含正确:100% | 消耗较多 token,开始前会给出预计并征求同意 |

embedding 的首位正确率不高,但正确条文几乎总在前几位候选中,智能体从中挑选即可。数值来自暂定标准答案集。详见 [`evaluation.md`](skills/jcl-compare/references/evaluation.md)。

### 已知限制与问题

#### 验证范围

- 完整比较只在 Claude 上跑通过,主要是环境法(劳动法只测了对应候选的准确度)。
- 标准答案集(环境法3套、劳动法1套)由智能体编写,为暂定版本,尚未经法律专家审阅。模型阅读条文方式的 0.81 可能偏高,因为章节对应和标准答案集出自同一个智能体。
- 尚未确认 Cursor、GitHub Copilot 上的安装。

#### 可获取的法规

| | 可以获取 | 不能获取 |
|---|---|---|
| 日本([e-Gov](https://laws.e-gov.go.jp/) 收录) | 宪法、法律、政令、敕令、府省令、规则 | 告示、通知(通達)、指南、地方条例、条约 |
| 中国([国家法律法规数据库](https://flk.npc.gov.cn/) 收录) | 宪法、法律、行政法规、监察法规、地方性法规(含自治条例、单行条例、经济特区法规)、司法解释 | 部门规章、地方政府规章、规范性文件、标准、条约 |

另请注意:

- 没有“第X条”结构的文件(如中国的法律解释)会获取失败。
- 中国法规从官方 DOCX 读取,不包含表格、图和附件。
- flk.npc.gov.cn 的 API 没有公开文档,可能随时变更。在中国境外可能无法访问。

#### 比较范围

- 每个国家可同时比较多部法律。会提示可能遗漏的法律,但不会自动加入。
- 下位法规(施行令、省令、行政法规等)可以获取,但暂不能纳入比较。判例和实务不在范围内。

#### Embedding

- 首次需下载模型(约 2.2GB)。生态环境法典(1,242条)这样的大型法规约需10分钟(4核 CPU 的估计,之后使用缓存)。

## 开发者指南

目录结构、测试和打包方法见 [CONTRIBUTING.md](.github/CONTRIBUTING.md)(英文)。

## 许可证

作者:[@yamagiraffe](https://github.com/yamagiraffe)。本仓库整体采用 [GNU General Public License v3.0](LICENSE)。

`skills/jcl-jp/` fork 自 [HighBridgeDragon/jp-law-skill](https://github.com/HighBridgeDragon/jp-law-skill)(MIT License),原版权声明和 MIT 许可证文本保留在该目录的 `LICENSE` 中(MIT 代码可以包含在 GPLv3 项目中)。详见 [`NOTICE.md`](NOTICE.md)。

> [!NOTE]
> 本工具的输出不构成法律建议。条文译文为非官方参考译文。重要判断请务必核对原文并咨询专业人士。
