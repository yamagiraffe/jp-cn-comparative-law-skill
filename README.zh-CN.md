<div align="center">

# jp-cn-comparative-law-skill

从官方数据库获取最新版日本与中国法律法规,逐条比较并对照原文核验的 AI 智能体技能集

[English](README.md) | [日本語](README.ja.md) | **简体中文**

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](#环境要求)
[![Version](https://img.shields.io/badge/version-0.8.0-green.svg)](.claude-plugin/plugin.json)
[![Agent Skills](https://img.shields.io/badge/Agent-Skills-D97757)](#快速开始)

[特点](#特点) · [快速开始](#快速开始) · [输出示例](#输出示例) · [技能一览](#技能一览) · [进阶用法](#进阶用法) · [开发者指南](#开发者指南) · [许可证](#许可证)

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

- Python 3.10 以上。获取、规范化、对应候选、核验、报告脚本仅使用标准库。
- 获取时需要能访问 e-Gov 法令 API(`laws.e-gov.go.jp`)和国家法律法规数据库(`flk.npc.gov.cn`、`flkoss.obs-bj2.cucloud.cn`)。

<details>
<summary><b>对应候选的查找方式:embedding(可选,推荐)与模型判断</b></summary>

<br>

`jcl-compare` 可以用多语言句向量衡量条文之间的语义接近程度,用于对应候选的排序。在标准答案集上的评估中,前10位候选中包含正确条文的比例为 0.86–0.91(环境法)、0.88(劳动法)([`evaluation.md`](skills/jcl-compare/references/evaluation.md))。不使用也不影响其他功能。

开始比较时,智能体会运行 `python3 scripts/embed.py --check`,在几秒内确认 embedding 是否立即可用(库和模型是否已在本地)。如不可用,不会安装或下载任何东西,而是让模型阅读条文来挑选对应候选:能使用子智能体的环境(Claude Code 等)交给 Haiku 等轻量模型的子智能体,不能使用的环境(claude.ai 等)由智能体自己,按章缩小范围后逐个条文组判断(`bundle.py`)。由于会消耗较多 token,开始前会先给出预计 token 数并征求同意。不使用按领域编写的词典,因此任何法律领域都按同样的流程运行。如果你要求使用 embedding,智能体会说明所需准备并征求同意。

| 方式 | 适用场景 | 首位候选正确(劳动法) | 前3位含正确条文(劳动法) | 费用估计 |
|---|---|---|---|---|
| 1. embedding | 库和模型已在本地 | 0.44 | 0.56 | 几乎为零(不调用模型) |
| 2. 轻量子智能体 | Claude Code 等 | 0.81 | 1.00 | 每个子智能体约 5.5 万 token 的固定开销 + 条文量 |
| 3. 智能体自己 | claude.ai 等 | 未测量(判断与 2 相同的条文组) | 未测量 | 仅条文量(两部小法律之间比 2 更少) |

数值来自劳动契约法 × 劳动合同法的暂定标准答案集。无论哪种方式,得出的都只是候选:对应关系由智能体阅读条文后确定,报告的「局限」中会写明候选由哪种方式得出。

1. 安装其中一个库(fastembed 不需要 PyTorch,更轻量):

   ```sh
   pip install fastembed
   # 或 pip install sentence-transformers
   ```

2. 首次运行时从 Hugging Face 下载模型(默认为通用多语言模型 `intfloat/multilingual-e5-large`,约 2.2GB,MIT),之后使用本地缓存(如 `~/.cache/huggingface`)。
   在网络受限的环境中,请允许 `huggingface.co` 及文件分发用的 `us.aws.cdn.hf.co`(视分发方式,还可能用到 `cdn-lfs.hf.co`、`cas-bridge.xethub.hf.co`)。

3. 为两部法律生成 embedding 并传给 `align.py`:

   ```sh
   cd skills/jcl-compare
   python3 scripts/embed.py work/jp.json work/cn.json --out-dir work/emb
   python3 scripts/align.py work/jp.json work/cn.json --chapter-cn 总则 \
       --embeddings work/emb/jp.*.emb.json work/emb/cn.*.emb.json -o work/cand.json --md work/cand.md
   ```

   embedding 按法律缓存在 `*.emb.json` 中(不纳入 git 管理),法律修改后只重新生成有变化的条文。如需更轻量的模型,可指定 `--model sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`(约 0.22GB,前 10 个候选的命中率略低),中日两侧须使用同一模型。

</details>

### 已知限制

- 尚未确认:安装 fastembed 后,`embed.py --check` 能否正确识别已缓存的模型;比较过程中的进度提示能否在 claude.ai 上显示。
- 国家法律法规数据库(flk.npc.gov.cn)的 API 没有公开文档,可能随时变更。如果获取中国法律失败,请先检查 jcl-cn。
- 已在 Claude Code、Codex、Gemini CLI 上确认安装(插件可加载,三个技能均可识别)。Cursor 和 GitHub Copilot 尚未确认,完整的比较流程目前只在 Claude 上跑通过。
- 主要在环境法(环境基本法 × 生态环境法典)上测试过。劳动法(劳动契约法 × 劳动合同法)只测量了对应候选的精度。所有标准答案集都是智能体编写的暂定版本,尚未经过法律专家审阅。
- 每个国家可以同时比较多部法律(法律群,`jcl-comparison/0.2`)。比较哪些法律由你指定;智能体只根据被引用的法律和法律目录检查遗漏并告知你,不会自行加入。「没有规定」的佐证检索在该国法律群的所有法律中进行(不检索法律群以外的法律)。施行令等下位法规目前不纳入法律群。
- 让模型阅读条文的方式(2、3)几乎不会回答「没有对应条文」。是否没有对应,由智能体阅读条文后确认。

## 开发者指南

### 目录结构

两个获取技能都输出通用格式 `jcl-law/0.1`(一部法律 = 一个 JSON 文件),由比较技能读取。规范:[`jcl-law-0.1.md`](skills/jcl-compare/references/jcl-law-0.1.md)

```
skills/
  jcl-jp/          SKILL.md, scripts/, LICENSE(上游 fork 的 MIT 声明)
  jcl-cn/          SKILL.md, scripts/
  jcl-compare/     SKILL.md, scripts/, references/(通用 schema、流程、方法论、评估), examples/, tests/
tests/
  fixtures/env-law/{jp,cn}/   测试用的已获取数据(环境法)
  fixtures/labor/{jp,cn}/     测试用的已获取数据(劳动法)
plugin.json                     Agent Plugins 清单(Codex、Cursor)
gemini-extension.json           Gemini CLI 扩展清单
.claude-plugin/                 plugin.json(Claude)、marketplace.json(Claude Code、Codex)
```

### 关于测试数据

主要测试用例以环境法为对象。在中国,2026-08-15 施行的《中华人民共和国生态环境法典》废止了《环境保护法》等法律,因此日本的《环境基本法》等与法典中的条文进行对应。为确认技能没有偏向环境法,还加入了劳动法(劳动契约法 × 劳动合同法)的组合。

<details>
<summary><b>重新打包插件</b></summary>

<br>

在仓库根目录执行:

```sh
python3 - <<'EOF'
# macOS 的 zip 命令不会为文件名设置 UTF-8 标志,含日文/中文文件名时 claude.ai 会拒绝上传。
# Python 的 zipfile 会为非 ASCII 文件名设置该标志,因此用它来打包。
# 每个技能在各自文件夹内自成一体。不包含测试数据(tests/)、提示词测试(evals/)和 marketplace 清单。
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
<summary><b>测试</b></summary>

<br>

```sh
python3 -m unittest skills/jcl-compare/tests/test_jcl_compare.py
```

所有测试均可离线运行。embedding 测试使用合成向量,无需下载模型或安装 fastembed。

提示词测试(`evals/`)会用 Claude Code 端到端运行技能。由于需要调用模型,会产生费用,耗时约 15 分钟。embedding 相关用例假定环境中未安装 fastembed 和 sentence-transformers。

```sh
claude plugin eval . --runs 1 --scaffold --allow-tools Bash Write Edit
```

</details>

## 许可证

作者:山田浩成(Kosei Yamada,[@yamagiraffe](https://github.com/yamagiraffe))。本仓库整体采用 [GNU General Public License v3.0](LICENSE)。

`skills/jcl-jp/` fork 自 [HighBridgeDragon/jp-law-skill](https://github.com/HighBridgeDragon/jp-law-skill)(MIT License),原版权声明和 MIT 许可证文本保留在该目录的 `LICENSE` 中(MIT 代码可以包含在 GPLv3 项目中)。详见 [`NOTICE.md`](NOTICE.md)。

> [!NOTE]
> 本工具的输出不构成法律建议。条文译文为非官方参考译文。重要判断请务必核对原文并咨询专业人士。
