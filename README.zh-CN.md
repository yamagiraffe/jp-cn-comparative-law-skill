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

本节面向平时在浏览器里使用 Claude 或 ChatGPT 聊天、从未用过终端和编程智能体的读者,一步步说明如何在自己的电脑上用上这套技能。

### 为什么要在自己的电脑上使用

查找相互对应的条文时,最便宜、最快的方法是在本机运行 **embedding 模型**(一种测量两条条文语义相近程度的预训练 AI 模型)。网页版 claude.ai 也能使用这些技能([快速开始](#claudeai网页版--桌面版)),但它的代码执行环境每次对话都会重新准备,每次都要重新安装和下载 embedding 模型,实际上大多会改用下文所述"由模型阅读条文"的方式,消耗的 token 更多。

因此,我们建议在自己的电脑上安装**编程智能体**(Claude Code、Codex 等通过执行命令在电脑上完成工作的 AI),再装上这套技能和 embedding 模型。准备好之后,像聊天一样用自然语言提问即可。

需要说明的是,embedding 便宜又快,但给出的候补比由模型阅读条文的方式粗略(见[进阶用法](#进阶用法)中的表格)。无论哪种方式,对应关系都由智能体阅读条文后决定。

| | 网页版 claude.ai | 本机编程智能体 |
|---|---|---|
| 准备工作 | 上传插件并修改几项设置 | 本节的步骤(仅首次) |
| 对应条文的查找方式 | 主要由模型阅读条文(token 消耗多) | embedding 模型(几乎没有费用) |
| 获取的法律和报告 | 留在对话中 | 保存在电脑的文件夹里 |

整体步骤如下:

1. 确认所需条件
2. 打开终端
3. 安装 Python
4. 安装编程智能体并登录
5. 安装技能
6. 准备 embedding 模型(可选,推荐)
7. 试运行

### 1. 所需条件

- **电脑**:macOS 13 及以上,Windows 10(1809 及以上)或 11,Linux(Ubuntu 20.04 及以上等)。内存 4GB 以上。使用 embedding 时需要为库和模型留出磁盘空间。模型大小视所选模型约为 0.2~2.2GB,默认模型今后可能更换,建议预留约 3GB。
- **网络连接**:法律从 e-Gov 法令 API(`laws.e-gov.go.jp`)和国家法律法规数据库(`flk.npc.gov.cn`、`flkoss.obs-bj2.cucloud.cn`)获取。embedding 模型仅首次从 Hugging Face(`huggingface.co` 等)下载(最多约 2GB)。如果所在大学或单位的网络限制访问这些网站,请咨询管理员。
- **付费 AI 服务账号**(任选其一):
  - Claude Code:Claude 的 Pro、Max、Team、Enterprise 套餐,或 Anthropic Console 账号。免费套餐不能使用 Claude Code。
  - Codex:ChatGPT 的 Plus、Pro、Business、Edu、Enterprise 套餐。
- **Python 3.10 及以上**(在第 3 步安装)。

### 2. 打开终端

终端是通过输入命令来操作电脑的窗口。接下来的操作都是:从本 README 复制命令,粘贴到终端,按回车键。

- **macOS**:在访达中打开"应用程序"→"实用工具"→"终端"(也可以用聚焦搜索"终端")。
- **Windows**:在开始菜单中搜索"PowerShell",打开 Windows PowerShell。

命令执行完后,终端会回到可以输入下一条命令的状态(行首出现 `%`、`$`、`>` 等)。

### 3. 安装 Python

这些技能的脚本用 Python 运行。先确认是否已经安装:

```sh
python3 --version      # macOS、Linux
py --version           # Windows
```

如果显示 `Python 3.10` 或更高版本(例如 `Python 3.12.7`),请直接进入下一步。如果出现错误,或版本为 3.9 及以下,请从 [python.org](https://www.python.org/downloads/) 下载并运行安装程序。推荐 3.12 或 3.13(刚发布的最新版,embedding 用的库可能还不支持)。

- **macOS**:如果执行 `python3 --version` 时弹出"是否安装开发者工具"的窗口,可以取消(它安装的 Python 是 3.9,版本不够)。按 python.org 安装程序的提示操作,**完成后在"应用程序"→"Python 3.x"文件夹中双击"Install Certificates.command"**(不这样做,获取法律时会因证书错误而失败)。关闭并重新打开终端,再用 `python3 --version` 确认。
- **Windows**:在安装程序的第一个界面**先勾选"Add python.exe to PATH"**,再点击"Install Now"。安装后重新打开 PowerShell,用 `py --version` 确认。在 Windows 上,请把本 README 中的 `python3` 换成 `py`。如果智能体因找不到 `python3` 而停下,请告诉它"这是 Windows,请用 py 代替 python3"。

### 4. 安装编程智能体并登录

Claude Code 和 Codex 任选其一。拿不准时,选与你已付费的 AI 服务对应的那个(目前完整的比较流程只在 Claude 上跑通过)。

#### Claude Code

1. 在终端中执行:

   ```sh
   # macOS、Linux
   curl -fsSL https://claude.ai/install.sh | bash
   ```

   ```powershell
   # Windows(PowerShell)
   irm https://claude.ai/install.ps1 | iex
   ```

   在 Windows 上,请同时安装 [Git for Windows](https://git-scm.com/downloads/win)。这些技能的步骤包含 bash 命令,没有它智能体无法直接执行。

2. 重新打开终端,确认 `claude --version` 能显示版本号。

3. 新建一个工作文件夹,进入后启动 Claude Code。获取的法律和比较报告会保存在这个文件夹(主文件夹下的 `jcl-work`)里。

   ```sh
   mkdir jcl-work
   cd jcl-work
   claude
   ```

   以后不需要 `mkdir`:打开终端,执行 `cd jcl-work`,再执行 `claude`。

4. 首次启动时会打开浏览器,用 Claude 账号登录。如果询问是否信任此文件夹,请选择信任。完成后终端中会出现 Claude Code 的输入框。输入 `/exit` 退出。

如果不想使用终端,也可以在 Claude 桌面应用中使用 Claude Code,详见[官方安装指南](https://code.claude.com/docs/zh-CN/setup)(本 README 的步骤以终端版为前提)。

#### Codex

1. 在终端中执行:

   ```sh
   # macOS、Linux
   curl -fsSL https://chatgpt.com/codex/install.sh | sh
   ```

   ```powershell
   # Windows(PowerShell)
   powershell -ExecutionPolicy ByPass -c "irm https://chatgpt.com/codex/install.ps1 | iex"
   ```

2. 重新打开终端,新建工作文件夹并进入,然后启动 `codex`。获取的法律和比较报告会保存在这个文件夹(主文件夹下的 `jcl-work`)里。以后执行 `cd jcl-work`,再执行 `codex` 即可。

   ```sh
   mkdir jcl-work
   cd jcl-work
   codex
   ```

3. 选择"Sign in with ChatGPT",在浏览器中登录 ChatGPT 账号。完成后输入 `/quit` 先退出 Codex。

4. Codex 默认禁止联网,需要修改设置文件 `config.toml` 才能获取法律。用以下命令打开(没有就新建):

   ```sh
   # macOS(用文本编辑打开)
   mkdir -p ~/.codex && touch ~/.codex/config.toml && open -e ~/.codex/config.toml
   ```

   ```powershell
   # Windows(用记事本打开;询问是否新建文件时选"是")
   New-Item -ItemType Directory -Force "$env:USERPROFILE\.codex" | Out-Null; notepad "$env:USERPROFILE\.codex\config.toml"
   ```

   加入以下两行并保存。如果已经有 `[sandbox_workspace_write]` 这一行,只需在它下面加入 `network_access = true`。如果文本编辑显示的是可设置格式的富文本,请先选择"格式"→"制作纯文本"。

   ```toml
   [sandbox_workspace_write]
   network_access = true
   ```

安装方法可能会变。如果遇到问题,请查看 [Codex 官方仓库](https://github.com/openai/codex)。

### 5. 安装技能

- **Claude Code**:启动 `claude`,在输入框中逐行输入以下两行。如果询问安装范围,请选择适用于你所有项目的范围(user)。完成后输入 `/exit` 退出,再用 `claude` 重新启动。

  ```
  /plugin marketplace add yamagiraffe/jp-cn-comparative-law-skill
  /plugin install jcl@jcl
  ```

- **Codex**:在未运行 Codex 的终端中执行以下命令,然后启动 `codex`。

  ```sh
  codex plugin marketplace add yamagiraffe/jp-cn-comparative-law-skill
  codex plugin add jcl@jcl
  ```

其他智能体请参见[快速开始](#快速开始)。

### 6. 准备 embedding 模型(可选,推荐)

跳过这一步技能也能运行,但准备好之后,查找对应条文候补会又快又几乎免费。

**最简单的方法是交给智能体。** 启动后这样提问:

> 帮我把 jcl 的 embedding 准备好

智能体会检查当前能否使用,说明缺少什么(安装库、下载模型)以及所需时间和空间,并征求你的同意。它请求执行命令的许可时,请确认内容后允许(在 Codex 中,安装和下载发生在工作文件夹之外,所以会请求在沙箱外执行的许可)。

如果想自己准备,请在终端(智能体之外)执行:

1. 安装 embedding 库(fastembed):

   ```sh
   python3 -m pip install fastembed     # Windows:py -m pip install fastembed
   ```

   如果出现 `externally-managed-environment` 错误(例如 macOS 上使用的是 Homebrew 的 Python),请把错误信息贴给智能体,让它来准备。

2. (推荐)指定模型的保存位置。fastembed 默认把模型存放在临时文件夹,重启电脑等情况下可能被删除,需要重新下载。

   ```sh
   # macOS(zsh)。设置后重新打开终端
   echo 'export FASTEMBED_CACHE_PATH="$HOME/.cache/fastembed"' >> ~/.zshrc
   # Linux(bash)请把 ~/.zshrc 换成 ~/.bashrc
   ```

   ```powershell
   # Windows(PowerShell)。设置后重新打开 PowerShell
   setx FASTEMBED_CACHE_PATH "$env:USERPROFILE\.cache\fastembed"
   ```

3. 下载模型。大小视模型约为 0.2~2.2GB,网速慢时可能需要几十分钟,请在时间充裕、网速较快时进行:

   ```sh
   python3 -c "from fastembed import TextEmbedding; TextEmbedding('intfloat/multilingual-e5-large')"
   # Windows 请把开头的 python3 换成 py
   ```

   这是撰写时的默认模型,默认模型以后可能更换。请让智能体"检查 jcl 能否使用 embedding",看结果是否为 `ready: true`。如果是 `ready: false`,按显示的模型名和说明重新下载(也可以交给智能体)。

**没有准备或无法使用 embedding 时**,照样可以比较。智能体会让模型阅读条文来挑选对应候补:在能使用子智能体的环境(如 Claude Code)中由轻量模型的子智能体判断,否则由智能体自己判断。这种方式的候补精度可能更高,但会消耗大量 token(AI 服务的用量),因此开始前会出示预估 token 数并征求同意(能使用子智能体时,会同时出示交给子智能体和由智能体自己阅读两种情况的预估,由你选择)。详见[对应候选的查找方式](#对应候选的查找方式)。

### 7. 试运行

启动智能体,先问一个简单的问题:

> 中国的《环境保护法》还有效吗?

如果它从国家法律法规数据库获取了法律的状态,并回答"已因生态环境法典施行而废止"之类的内容,说明中国法的获取正常。接着请求比较:

> 比较日本《环境基本法》和中国《生态环境法典》的总则

智能体会获取法律、选择比较方法、查找对应条文、与原文核对,然后写成报告。途中会多次请求执行命令的许可,请确认内容后允许。视法律的篇幅,需要几分钟到几十分钟。报告(Markdown 文件)保存在工作文件夹中。回复和报告使用提问的语言,用日语或英语提问就会得到相应语言的报告。

### 遇到问题时

- **找不到 `python3`(`py`)**:确认安装 Python 后是否重新打开了终端。在 Windows 上,确认安装时是否勾选了"Add python.exe to PATH",没有的话请重新安装。
- **找不到 `claude` 或 `codex`**:重新打开终端。Claude Code 可以用 `claude doctor` 诊断安装情况。
- **出现 `CERTIFICATE_VERIFY_FAILED`,获取法律失败(macOS)**:安装 python.org 的 Python 后没有运行"Install Certificates.command"。请参见第 3 步。
- **获取法律失败**:可能是网络受限。请确认能否访问第 1 步中的域名。官方数据库无法访问时,技能会停止,而不会用网络搜索找替代信息。
- **不知道下一步该做什么**:直接问智能体(例如"我装好了 jcl,接下来该做什么?")。把错误信息贴上去提问也很有效。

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
