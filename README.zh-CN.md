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

<p align="center">
  <img src="assets/pipeline.zh-CN.svg" alt="流程:从官方数据库获取中日法律,统一格式,查找对应条文,整理差异,对照原文核验(如有错误或不足则修正后再核验),生成比较报告" width="100%">
</p>

> [!NOTE]
> 回答和报告使用您提问时所用的语言:用中文提问即得到中文报告(日语、英语同理;其他语言由 AI 翻译报告中的固定标题)。法律条文始终按原文引用,译成报告语言的译文标注为非官方参考译文。

## 特点

- **法律文本和提示词都不用准备**:正在使用 AI 的法学研究者们,费力找来法律条文、上传到对话中,再详细交代比较方法,是不是已经受够了?用这套技能,只需说"比较日本的○○法和中国的△△法",从获取法律、下达比较指令,到整理对应关系、撰写报告,一步到位。
- **从官方数据库获取最新版**:普通的 AI 智能体依赖记忆或网络搜索,不参照原文就作答。严重时甚至会凭空编造不存在的条文,或者引用新闻、某人的博客文章。本技能从官方法律数据库获取最新的法律:日本法取自 [e-Gov 法令 API v2](https://laws.e-gov.go.jp/apitop/),中国法取自[国家法律法规数据库](https://flk.npc.gov.cn/)。
- **防止 AI 常犯的错误**:让 AI 比较法律时,它常会改动条文措辞后引用,或没查全就断言"没有规定"。问它"真的用了原文吗?",它信心满满地回答"是的!",可总让人觉得信不过,对吧?本技能让 AI 智能体在处理条文时,与从官方数据库获取的原文核对验证。AI 智能体没有把握的地方会标为"要確認"(需确认)。
- **按问题选择比较方法**:可在功能比较、文本对照、结构比较、规制强度比较等方法中选择。功能比较按条文的作用来对应,即使所比较的法域之间法律结构不同也能比较。
- **任何法律领域都用同一流程**:对应条文不靠按领域编写的词典,而是通过语义相似度(embedding)或让模型阅读条文来判断。环境法、劳动法以及其他领域都按同样的步骤运行。
- **兼容简体字与日本汉字的字形差异**:世上分不清汉字字形差异的 AI 比比皆是,实在让人头疼。本技能能够处理汉字字形的差异(目前支持日本使用的汉字与简体字)。例如"环境"与"環境"按同一词比对。条文译文均标注为非官方参考译文。
- **无需额外安装**:有 Python 3.10 以上即可运行。另外也内置了基于句向量(embedding)的对应关系检索,但比较耗费资源,因此为可选功能。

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

### 对应候选的查找方式

对应候选通过以下两种方式之一查找。无论哪种方式,对应关系都由智能体阅读条文后确定。

| 方式 | 适用场景 | 首位候选正确(劳动法) | 费用 |
|---|---|---|---|
| embedding | 库和模型已在本地 | 0.44 | 几乎为零 |
| 由模型阅读条文 | 其他情况 | 0.81(子智能体) | 消耗较多 token,开始前会给出预计并征求同意 |

数值来自暂定标准答案集。详见 [`evaluation.md`](skills/jcl-compare/references/evaluation.md)。

### 已知限制

- 完整的比较流程目前只在 Claude 上跑通过,主要以环境法测试。标准答案集为暂定版本,尚未经过法律专家审阅。
- 尚未在 Cursor 和 GitHub Copilot 上确认安装。
- 国家法律法规数据库(flk.npc.gov.cn)的 API 没有公开文档,可能随时变更。
- 每个国家可以同时比较多部法律。智能体会提示可能遗漏的法律,但不会自行加入。施行令等下位法规暂不纳入。

## 开发者指南

目录结构、测试和打包方法见 [CONTRIBUTING.md](CONTRIBUTING.md)(英文)。

## 许可证

作者:山田浩成(Kosei Yamada,[@yamagiraffe](https://github.com/yamagiraffe))。本仓库整体采用 [GNU General Public License v3.0](LICENSE)。

`skills/jcl-jp/` fork 自 [HighBridgeDragon/jp-law-skill](https://github.com/HighBridgeDragon/jp-law-skill)(MIT License),原版权声明和 MIT 许可证文本保留在该目录的 `LICENSE` 中(MIT 代码可以包含在 GPLv3 项目中)。详见 [`NOTICE.md`](NOTICE.md)。

> [!NOTE]
> 本工具的输出不构成法律建议。条文译文为非官方参考译文。重要判断请务必核对原文并咨询专业人士。
