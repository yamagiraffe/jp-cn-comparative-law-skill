<div align="center">

<img src="assets/hikaku.svg" width="96" height="96" alt="">

# Hikaku

<sub>jp-cn-comparative-law-skill · 插件名 <code>jcl</code></sub>

从官方数据库获取日本与中国最新法律、法规,逐条比较并对照原文核验的 AI 智能体技能集

[English](README.md) | [日本語](README.ja.md) | **简体中文**

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](#环境要求)
[![Version](https://img.shields.io/badge/version-0.11.0-green.svg)](.claude-plugin/plugin.json)
[![Agent Skills](https://img.shields.io/badge/Agent-Skills-D97757)](#快速开始)

[功能](#功能) · [快速开始](#快速开始) · [新手入门](#新手入门) · [输出示例](#输出示例) · [技能一览](#技能一览) · [进阶用法](#进阶用法) · [开发者指南](#开发者指南) · [开源协议](#开源协议)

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

## 功能

- **一句提示即可完成比较**:说一句"比较日本的○○法和中国的△△法",智能体就会完成从获取法律、对应条文到撰写比较报告的全部工作。无需手动收集、上传法律,也无需下达细致的指示。
- **自动获取两国最新法律**:条文数据来自 [e-Gov 法令 API v2](https://laws.e-gov.go.jp/apitop/) 和[国家法律法规数据库](https://flk.npc.gov.cn/),不依赖 AI 的记忆或网络搜索,避免幻觉。
- **比较方法可选**:功能比较、文本对照、结构比较、规制强度比较等,可按需选择。比如两部法律结构不同,用功能比较也能比。
- **不依赖对译词典**:条文对应关系靠汉字重合度、语义接近程度和智能体的阅读判断来查找,没有中日对译词典的领域同样适用。
- **引文与原文逐条核对**:报告生成后,所有引文都会与获取的法律原文逐一核对。AI 没有把握的地方标为"需确认"。

## 快速开始

### claude.ai(网页版 / 桌面版)

> [!TIP]
> 没用过编程智能体?[新手入门](#新手入门)一步步说明如何在自己的电脑上安装 Claude Code 等智能体并装上这些技能。网页版也能用,但在本机可以运行用于查找对应条文的嵌入模型(embedding),速度更快,token(词元)消耗也少得多。

> [!NOTE]
> **网页版有时无法使用嵌入模型查找对应条文。** 此时 AI 会在不预先筛选的情况下阅读全部候选条文,**token 消耗可能很大**。无法使用嵌入模型时,开始前会给出预计消耗并征求确认,请据此判断是否可以接受。如需长期使用,建议安装可在本机运行嵌入模型的 Claude Code 等智能体。

1. 从 [Releases](https://github.com/yamagiraffe/jp-cn-comparative-law-skill/releases) 下载 `jp-cn-comparative-law.plugin`。
2. 在 claude.ai 左侧栏打开 Plugins(插件),点右上角 Add(添加)→ Upload plugin(上传插件),选择刚下载的文件并上传。
3. 在 Settings → Capabilities(设置 → 功能)中启用代码执行,并在"额外允许的域名"中加入以下条目:
   - `laws.e-gov.go.jp`(日本法)
   - `flk.npc.gov.cn`、`flkoss.obs-bj2.cucloud.cn`(中国法)
   - 仅在使用嵌入模型时:`huggingface.co`、`us.aws.cdn.hf.co`、`pypi.org`、`files.pythonhosted.org`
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

支持 [Agent Skills](https://agentskills.io)(SKILL.md)的智能体,都可以用 [skills CLI](https://github.com/vercel-labs/skills) 安装这五个技能:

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

> [!NOTE]
> 回答和报告使用您提问的语言:用中文提问,就得到中文报告(日语、英语同理;其他语言下,报告中的固定标题由 AI 翻译)。法律条文始终按原文引用,译成报告语言的译文会标注为非官方参考译文。

## 新手入门

即使从未用过终端,也只需四步。在自己的电脑上可以用本地嵌入模型查找对应条文的候选,比网页版更快,消耗的 token 也少得多。

1. **安装 Python 3.10 以上。** 从 [python.org](https://www.python.org/downloads/) 下载安装程序并运行。Windows 请在安装程序第一屏勾选"Add python.exe to PATH";macOS 在"应用程序"文件夹中找到"Python 3.x",双击里面的"Install Certificates.command"完成证书安装。
2. **安装 Claude Code**(需要 Claude 付费套餐)。打开终端(macOS、Linux)或 PowerShell(Windows),粘贴以下命令并按回车:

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

之后只需提出请求,例如"让 jcl 可以使用嵌入模型""比较日本《环境基本法》和中国《生态环境法典》的总则"。遇到困难时,直接把错误信息粘贴给智能体,请它帮忙排查。

各操作系统的注意事项、使用 Codex 的方法和常见问题见 [docs/getting-started.zh-CN.md](docs/getting-started.zh-CN.md)。

## 输出示例

摘自 [`skills/jcl-compare/examples/kihon_x_code/report.md`](skills/jcl-compare/examples/kihon_x_code/report.md)(《环境基本法》×《生态环境法典》总则;此处由日语报告翻译):

| # | 比较视角 | 日本 | 中国 | 关系 | 主要差异 | 核验 |
|---|---|---|---|---|---|---|
| P03 | 地域适用范围(域外适用) | — | 第三条 | 仅中国 | 只有中国有域外适用的明文规定。 | ✓ |
| P05 | 国际合作 | 第五条 | 第十四条 | 基本相当 | 中国明确规定履行条约义务,并积极参与国际规则的研究与制定。 | ✓ |
| P07 | 地方政府的职责 | 第七条 | 第八条 | 部分对应 | 中国要求地方政府对本行政区域的环境质量负责;日本仅规定制定和实施措施的职责。 | 需确认 |
| P10 | 环境日 / 全国生态日 | 第十条 | 第十五条 | 基本相当 | 两国都以法律设立环境纪念日并开展宣传活动(日期不同)。 | ✓ |

报告中还会写明各法律的版本、施行日期、获取时间和出处 URL,所选比较方法及其局限,以及每项对应的原文引用和置信度。

## 技能一览

| 技能 | 作用 | 数据来源 |
|---|---|---|
| [`jcl-fetch-jp`](skills/jcl-fetch-jp/) | 检索、获取、提取日本法律条文 | [e-Gov 法令 API v2](https://laws.e-gov.go.jp/apitop/) |
| [`jcl-fetch-cn`](skills/jcl-fetch-cn/) | 检索、获取、提取中国法律条文 | [国家法律法规数据库](https://flk.npc.gov.cn/) |
| [`jcl-compare`](skills/jcl-compare/) | 规范化、条文对应、差异核验、报告 | 以上两个技能的输出 |
| [`jcl-cite-check`](skills/jcl-cite-check/) | 将文档(报告、提纲、论文、幻灯片)中引用的法条与原文核对 | 文档 + 用 `jcl-fetch-jp` / `jcl-fetch-cn` 获取的原文 |
| [`jcl-cite-list`](skills/jcl-cite-list/) | 生成文档所引法条的一览、表格或附条文全文的参考条文 | 同上 |

`jcl-cite-check` 和 `jcl-cite-list` 也可以用斜杠命令调用(Claude Code: `/jcl:jcl-cite-check 稿件.docx`、`/jcl:jcl-cite-list 提纲.docx 参考条文`;Codex: `$jcl-cite-check`)。可读取 `.md`、`.txt`、`.docx`、`.pptx`,PDF 需先转换为文本。

v0.10.0 及以前,`jcl-fetch-jp`、`jcl-fetch-cn` 分别名为 `jcl-jp`、`jcl-cn`。以插件安装的,更新后会替换为新名称;用 `npx skills add` 安装的,旧名称的技能会保留,请手动删除。

`jcl-fetch-jp` 是 [HighBridgeDragon/jp-law-skill](https://github.com/HighBridgeDragon/jp-law-skill)(MIT 协议)的派生项目(fork)。

## 进阶用法

### 环境要求

- Python 3.10 以上(仅使用标准库)。
- 获取时需要能访问法律数据库(`laws.e-gov.go.jp`、`flk.npc.gov.cn`、`flkoss.obs-bj2.cucloud.cn`)。

### 候选条文如何查找

先从双方参与比较的法律中筛选出候选条文,再由智能体阅读候选、比较内容。候选的生成方式有两种,根据环境自动选择。

| 方式 | 何时使用 | 候选质量(劳动法评测) | 费用 |
|---|---|---|---|
| 嵌入模型(计算条文语义的接近程度) | 本地已安装嵌入模型 | 首位正确:44%;前 10 位包含正确答案:94% | 几乎为零 |
| 由模型阅读条文并挑选 | 无法使用嵌入模型时(如网页版) | 首位正确:81%;前 3 位包含正确答案:100% | 消耗较多 token |

嵌入模型的首位正确率不高,但它能把范围缩小到前几位候选,用作筛选器可以减少智能体的 token 消耗。另外,这些数值来自暂定标准答案集。详见 [`evaluation.md`](skills/jcl-compare/references/evaluation.md)。

### 已知限制与问题

#### 方法论上的限制与问题

- **汉字比对法**:先统一汉字字形(简体字与日本汉字)再比对。这一方法默认中日"相同汉字含义相同",但实际上存在异形同义词和同形异义词。目前在汉字比对之外结合嵌入模型弥补,并在研究能否引入中日法律术语对译词典。
- **比较方法如何应用**:只是把比较法学主要方法的思路作为提示词的一部分提供给智能体,没有设计详细的比较步骤,也没有强制使用特定工具。参考文献:五十岚清《比较法手册》(『比較法ハンドブック』,勁草書房,2015);泷泽正《比较法》(『比較法』,三省堂,2009)。技能中不包含这些书的原文,只写了据此确定的规则及对应页码([`methodology.md`](skills/jcl-compare/references/methodology.md))。
- **使用通用嵌入模型**:目前还没有针对中日法律领域的现成模型,暂时使用多语言通用模型。通用模型对结果的影响尚未验证,但法律语言中有许多与日常语言差异很大的术语和表达,我们正在研究选用更合适的嵌入模型。

#### 验证范围

- 测试条件:模型为 Claude(Opus 5.5),对象主要是中日环境法(劳动法只测了对应候选的准确度)。
- 标准答案集(环境法 3 套、劳动法 1 套)由智能体编写,为暂定版本,尚未经过审阅。我们正在招募志愿者协助评估本技能(如编写标准答案数据)。
- Cursor、GitHub Copilot 上的安装尚未验证。

#### 可获取的法规

| | 可以获取 | 不能获取 |
|---|---|---|
| 日本([e-Gov](https://laws.e-gov.go.jp/) 收录) | 宪法、法律、政令、敕令、府省令、规则 | 告示、通知(通達)、指南、地方条例、条约 |
| 中国([国家法律法规数据库](https://flk.npc.gov.cn/) 收录) | 宪法、法律、行政法规、监察法规、地方性法规(含自治条例、单行条例、经济特区法规)、司法解释 | 部门规章、地方政府规章、规范性文件、标准、条约 |

另请注意:

- 没有"第X条"结构的文件(如中国的法律解释)会获取失败。
- 中国法规从官方 DOCX 文件读取,不包含表格、图片和附件。
- 国家法律法规数据库(flk.npc.gov.cn)的 API 没有公开文档,可能随时变更。在中国境外可能无法访问。

#### 比较范围

- 每个国家可同时比较多部法律。可能遗漏的法律智能体会提示,但不会自动加入。
- 下位法规(施行令、省令、行政法规等)可以获取,但暂不能纳入比较。判例和实务同样不在范围内。

#### 嵌入模型:下载与耗时

- 首次使用需下载模型(约 2.2GB)。
- 计算相似度的耗时取决于电脑性能,以及涉及的法律和条文数量。
- 例:生态环境法典(1,242 条)这样的大型法规约需 10 分钟(4 核 CPU 的估计,之后使用缓存)。

## 开发者指南

目录结构、测试与打包方法见 [CONTRIBUTING.md](.github/CONTRIBUTING.md)(英文版)。

## 开源协议

作者:[@yamagiraffe](https://github.com/yamagiraffe)。本仓库整体采用 [GNU General Public License v3.0](LICENSE)(GPLv3)。

`skills/jcl-fetch-jp/` 派生自 [HighBridgeDragon/jp-law-skill](https://github.com/HighBridgeDragon/jp-law-skill)(MIT 协议),原版权声明和 MIT 协议文本保留在该目录的 `LICENSE` 中(MIT 代码可以包含在 GPLv3 项目中)。详见 [`NOTICE.md`](NOTICE.md)。

> [!NOTE]
> 本工具的输出不构成法律建议。条文译文为非官方参考译文。重要判断请务必核对原文并咨询专业人士。
