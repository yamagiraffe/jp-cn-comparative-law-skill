<div align="center">

# jp-cn-comparative-law-skill

从官方数据库获取最新版日本与中国法律法规,逐条比较并对照原文核验的 AI 智能体技能集

[English](README.md) | [日本語](README.ja.md) | **简体中文**

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](#环境要求)
[![Version](https://img.shields.io/badge/version-0.4.1-green.svg)](.claude-plugin/plugin.json)
[![Claude Skills](https://img.shields.io/badge/Claude-Skills-D97757?logo=anthropic&logoColor=white)](#快速开始)

[快速开始](#快速开始) · [特点](#特点) · [输出示例](#输出示例) · [技能一览](#技能一览) · [进阶用法](#进阶用法) · [许可证](#许可证)

</div>

逐条对照中日法律法规,附原文引用总结差异。只需说出要比较的法律,从获取条文到撰写报告都由 Claude 完成。

> [!WARNING]
> **测试版(Beta)。** 命令、输出格式以及 `jcl-law` / `jcl-comparison` 规范可能随时变更,恕不另行通知。如遇问题,请在 [Issues](https://github.com/yamagiraffe/jp-cn-comparative-law-skill/issues) 中反馈。

<p align="center">
  <img src="assets/pipeline.zh-CN.svg" alt="流程:从官方数据库获取中日法律,统一格式,查找对应条文,整理差异,对照原文核验(如有错误或不足则修正后再核验),生成比较报告" width="100%">
</p>

> [!NOTE]
> 比较报告以日语撰写。中文条文按原文引用,中文到日语的译文标注为"参考訳(非公式)"(非官方参考译文)。

## 特点

- **从官方数据库获取最新版**:日本法取自 e-Gov 法令 API v2,中国法取自国家法律法规数据库(flk.npc.gov.cn)。也可以获取指定时点的版本,或确认某部法律现行有效还是已经废止。
- **所有引用都与原文比对**:写"无对应规定"须有检索词佐证,写"更严/更宽"须写明依据。置信度低的对应会标记为"要確認"(需确认)。
- **按问题选择比较方法**:可选功能比较、文本对照、结构比较、规制强度比较、沿革比较、语境比较。功能比较按条文的作用而不是条号来对应,因此单行法与结构不同的法典也能比较。
- **统一简体字与日本汉字**:比对前会统一字形,"环境"与"環境"视为同一词。中文译文标注"参考訳(非公式)"(非官方参考译文)。
- **无需额外安装**:脚本只需 Python 3.10 以上及其标准库。可选的多语言句向量(embedding)能提高对应候选的准确度。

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

```sh
git clone https://github.com/yamagiraffe/jp-cn-comparative-law-skill.git
cd jp-cn-comparative-law-skill
ln -s "$PWD/skills/jp-egov-law" ~/.claude/skills/jp-egov-law
ln -s "$PWD/skills/cn-flk-law"  ~/.claude/skills/cn-flk-law
ln -s "$PWD/skills/jcl-compare" ~/.claude/skills/jcl-compare
```

如只在某个项目中使用,请链接到该项目的 `.claude/skills/`,而非 `~/.claude/skills/`。

### 可以这样提问

- "比较日本的○○法和中国的△△法"
- "中日在□□方面的规制有何不同?"(无需给出法律名称,Claude 会自行查找对应法律)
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
| [`jp-egov-law`](skills/jp-egov-law/) | 检索、获取、提取日本法律条文 | e-Gov 法令 API v2 |
| [`cn-flk-law`](skills/cn-flk-law/) | 检索、获取、提取中国法律条文 | 国家法律法规数据库 |
| [`jcl-compare`](skills/jcl-compare/) | 规范化、条文对应、差异核验、报告 | 上述两者的输出 |

两个获取技能都输出通用格式 `jcl-law/0.1`(一部法律 = 一个 JSON 文件),由比较技能读取。规范:[`jcl-law-0.1.md`](skills/jcl-compare/references/jcl-law-0.1.md)

```
skills/
  jp-egov-law/     SKILL.md, scripts/, LICENSE(上游 fork 的 MIT 声明)
  cn-flk-law/      SKILL.md, scripts/
  jcl-compare/     SKILL.md, scripts/, references/(通用 schema、流程、方法论、评估), examples/, tests/
tests/
  fixtures/env-law/{jp,cn}/   测试用的已获取数据(环境法)
```

## 进阶用法

### 环境要求

- Python 3.10 以上。获取、规范化、对应候选、核验、报告脚本仅使用标准库。
- 获取时需要能访问 e-Gov 法令 API(`laws.e-gov.go.jp`)和国家法律法规数据库(`flk.npc.gov.cn`、`flkoss.obs-bj2.cucloud.cn`)。

<details>
<summary><b>基于 embedding 的语义相似度(可选,推荐)</b></summary>

<br>

`jcl-compare` 可以用多语言句向量衡量条文之间的语义接近程度,用于对应候选的排序。在标准答案集上的评估中,首位候选的正确率从 0.24–0.37 提升到 0.55–0.69([`evaluation.md`](skills/jcl-compare/references/evaluation.md))。不使用也不影响其他功能。

开始比较时,Claude 会运行 `python3 scripts/embed.py --check`,在几秒内确认 embedding 是否立即可用(库和模型是否已在本地)。如不可用,不会安装或下载任何东西,而是仅用余弦相似度继续,并告知用户。如果你要求使用 embedding,Claude 会说明所需准备并征求同意。

1. 安装其中一个库(fastembed 不需要 PyTorch,更轻量):

   ```sh
   pip install fastembed
   # 或 pip install sentence-transformers
   ```

2. 首次运行时从 Hugging Face 下载模型(默认 `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`,约 0.22GB,Apache-2.0),之后使用本地缓存(如 `~/.cache/huggingface`)。
   在网络受限的环境中,请允许 `huggingface.co` 及文件分发用的 `us.aws.cdn.hf.co`(视分发方式,还可能用到 `cdn-lfs.hf.co`、`cas-bridge.xethub.hf.co`)。

3. 为两部法律生成 embedding 并传给 `align.py`:

   ```sh
   cd skills/jcl-compare
   python3 scripts/embed.py work/jp.json work/cn.json --out-dir work/emb
   python3 scripts/align.py work/jp.json work/cn.json --chapter-cn 总则 \
       --embeddings work/emb/jp.*.emb.json work/emb/cn.*.emb.json -o work/cand.json --md work/cand.md
   ```

   embedding 按法律缓存在 `*.emb.json` 中(不纳入 git 管理),法律修改后只重新生成有变化的条文。如需更高精度,可指定 `--model intfloat/multilingual-e5-large`(约 2.2GB),中日两侧须使用同一模型。

</details>

<details>
<summary><b>重新打包插件</b></summary>

<br>

在仓库根目录执行:

```sh
python3 - <<'EOF'
# macOS 的 zip 命令不会为文件名设置 UTF-8 标志,含日文/中文文件名时 claude.ai 会拒绝上传。
# Python 的 zipfile 会为非 ASCII 文件名设置该标志,因此用它来打包。
# 每个技能在各自文件夹内自成一体。不包含测试数据(tests/)和提示词测试(evals/)。
import fnmatch, os, zipfile
src = ['.claude-plugin', 'skills', 'assets', 'README.md', 'README.ja.md', 'README.zh-CN.md', 'LICENSE', 'NOTICE.md']
exclude = ['*/tests/*', '*/evals/*', '*__pycache__*', '*.DS_Store', '*.emb.json']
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

### 已知限制

- 尚未确认:安装 fastembed 后,`embed.py --check` 能否正确识别已缓存的模型;比较过程中的进度提示能否在 claude.ai 上显示。
- 国家法律法规数据库(flk.npc.gov.cn)的 API 没有公开文档,可能随时变更。如果获取中国法律失败,请先检查 cn-flk-law。
- 主要在环境法(环境基本法 × 生态环境法典)上测试过,其他领域测试较少。

### 关于测试用例

测试用例以环境法为对象。在中国,2026-08-15 施行的《中华人民共和国生态环境法典》废止了《环境保护法》等法律,因此日本的《环境基本法》等与法典中的条文进行对应。

## 许可证

作者:Kosei Yamada([@yamagiraffe](https://github.com/yamagiraffe))。本仓库整体采用 [GNU General Public License v3.0](LICENSE)。

`skills/jp-egov-law/` fork 自 [HighBridgeDragon/jp-law-skill](https://github.com/HighBridgeDragon/jp-law-skill)(MIT License),原版权声明和 MIT 许可证文本保留在该目录的 `LICENSE` 中(MIT 代码可以包含在 GPLv3 项目中)。详见 [`NOTICE.md`](NOTICE.md)。

> [!IMPORTANT]
> 本工具的输出不构成法律意见。中文译文为非官方参考译文。重要判断请务必核对原文并咨询专业人士。
