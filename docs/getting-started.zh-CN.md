# 新手入门

本指南面向平时在浏览器里用 Claude 或 ChatGPT、但没用过终端和编程智能体的读者,说明如何在自己的电脑上用上这套技能。

## 为什么要在自己的电脑上使用

查找对应条文时,这套技能使用**嵌入模型**(embedding)。这是一种衡量文本语义相近程度的 AI 模型,在自己的电脑上运行最便宜,也最快。

网页版 claude.ai 也能使用这些技能([快速开始](../README.zh-CN.md#claudeai网页版--桌面版))。但网页版的代码执行环境每次对话都会重新准备,通常用不上嵌入模型。这时由 AI 阅读条文来挑选候选,会消耗更多 token(AI 服务的用量)。开始前智能体会出示预估用量并征求同意,所以也可以先在网页版试用,打算长期使用时再装到自己的电脑上。

装到电脑上的是**编程智能体**:Claude Code、Codex 这类在电脑上执行命令来完成工作的 AI。装好智能体之后,Python 和嵌入模型的准备也可以直接用中文请它来做。

| | 网页版 claude.ai | 本机编程智能体 |
|---|---|---|
| 准备工作 | 上传插件并修改几项设置 | 本指南的步骤(仅首次) |
| 查找对应条文候选 | 主要由 AI 阅读条文(token 消耗多) | 嵌入模型(几乎没有费用) |
| 获取的法规和报告 | 留在对话中 | 保存在电脑的文件夹里 |

嵌入模型给出的候选比 AI 阅读后挑选的粗略([候选条文如何查找](../README.zh-CN.md#候选条文如何查找))。无论哪种方式,最终的对应关系都由智能体阅读条文后决定。

## 1. 所需条件

- 电脑:macOS 13 及以上,Windows 10(1809 及以上)或 11,Linux(Ubuntu 20.04 及以上等),内存 4GB 以上。使用嵌入模型时请预留约 3GB 磁盘空间(模型视所选约 0.2~2.2GB,默认模型今后可能更换)。
- 网络连接:法规从 e-Gov 法令 API(`laws.e-gov.go.jp`)和国家法律法规数据库(`flk.npc.gov.cn`、`flkoss.obs-bj2.cucloud.cn`)获取,嵌入模型仅首次从 Hugging Face(`huggingface.co` 等)下载。如果所在大学或单位的网络限制访问这些网站,请咨询管理员。
- 付费 AI 服务账号(任选其一)
  - Claude Code:Claude 的 Pro、Max、Ultra、Team、Enterprise 套餐,或 Anthropic Console 账号(免费套餐不能使用 Claude Code)
  - Codex:ChatGPT 的 Plus、Pro、Business、Edu、Enterprise 套餐

技能运行还需要 Python 3.10 及以上,这一项在第 4 步请智能体来准备。

## 2. 打开终端

终端是通过输入命令来操作电脑的窗口。只有第 3、4 步的命令需要在这里输入,之后用中文向智能体提出请求即可。

- macOS:在访达中打开"应用程序"→"实用工具"→"终端"(也可以用聚焦搜索"终端")
- Windows:在开始菜单中搜索"PowerShell",打开 Windows PowerShell

粘贴命令后按回车键。命令执行完后,行首会出现 `%`、`$`、`>` 等,这时可以输入下一条命令。

## 3. 安装编程智能体并登录

Claude Code 和 Codex 任选其一。拿不准时,选与你已付费的 AI 服务对应的那个。目前完整的比较流程只在 Claude 上验证过。

### Claude Code

1. 在终端中执行:

   ```sh
   # macOS、Linux
   curl -fsSL https://claude.ai/install.sh | bash
   ```

   ```powershell
   # Windows(PowerShell)
   irm https://claude.ai/install.ps1 | iex
   ```

   在 Windows 上,请同时安装 [Git for Windows](https://git-scm.com/downloads/win)。技能中有 bash 命令,没有它智能体无法执行。

2. 重新打开终端,确认 `claude --version` 能显示版本号。

3. 新建工作文件夹 `jcl-work`,在其中启动 Claude Code。获取的法规和比较报告保存在这里。

   ```sh
   mkdir jcl-work
   cd jcl-work
   claude
   ```

   以后打开终端,执行 `cd jcl-work`,再执行 `claude` 即可。

4. 首次启动时会打开浏览器,用 Claude 账号登录。如果询问是否信任此文件夹,请选择信任。输入 `/exit` 退出。

如果不想用终端,也可以在 Claude 桌面应用中使用 Claude Code([官方安装指南](https://code.claude.com/docs/zh-CN/setup))。本指南以终端版为前提。

### Codex

1. 在终端中执行:

   ```sh
   # macOS、Linux
   curl -fsSL https://chatgpt.com/codex/install.sh | sh
   ```

   ```powershell
   # Windows(PowerShell)
   powershell -ExecutionPolicy ByPass -c "irm https://chatgpt.com/codex/install.ps1 | iex"
   ```

2. 重新打开终端,新建工作文件夹 `jcl-work`,在其中启动 `codex`。获取的法规和比较报告保存在这里。以后执行 `cd jcl-work`,再执行 `codex` 即可。

   ```sh
   mkdir jcl-work
   cd jcl-work
   codex
   ```

3. 选择"Sign in with ChatGPT",在浏览器中登录。

4. Codex 默认禁止联网,请它修改设置以便获取法规。在 Codex 的输入框中这样提出:

   > 在 ~/.codex/config.toml 的 [sandbox_workspace_write] 下加入 network_access = true

   这个文件在工作文件夹之外,Codex 会请求执行许可。确认内容后允许,完成后输入 `/quit` 退出。

安装方法可能会变。遇到问题时请查看 [Codex 官方仓库](https://github.com/openai/codex)。

## 4. 安装技能,请智能体完成准备

Claude Code:启动 `claude`,在输入框中逐行输入以下两行。如果询问安装范围,请选 user(你的所有项目)。完成后输入 `/exit` 退出,再用 `claude` 重新启动。

```
/plugin marketplace add yamagiraffe/jp-cn-comparative-law-skill
/plugin install jcl@jcl
```

Codex:在未运行 Codex 的终端中执行以下命令,然后启动 `codex`。

```sh
codex plugin marketplace add yamagiraffe/jp-cn-comparative-law-skill
codex plugin add jcl@jcl
```

其他智能体请参见[快速开始](../README.zh-CN.md#快速开始)。

重新启动后,把剩下的准备交给智能体:

> 帮我把 jcl 准备好。先检查有没有装 Python,没有的话告诉我怎么装。嵌入模型也一起准备好。

智能体会检查 Python 是否安装、版本是否够新,不够时会告诉你怎么安装。接着,它会说明嵌入模型需要什么(安装库、下载模型)以及所需时间和空间,征得同意后再进行。网速慢时下载可能需要几十分钟,请在时间充裕时提出。没有嵌入模型也能比较,所以也可以回答"暂时不需要嵌入模型"。

智能体请求执行命令的许可时,请确认内容后允许。Codex 会请求在沙箱外执行,因为准备工作要写到工作文件夹之外。

如果智能体请你自己运行 Python 安装程序,请注意:

- macOS:python.org 的安装程序完成后,在"应用程序"→"Python 3.x"文件夹中双击"Install Certificates.command"。不做这一步,获取法规时会因证书错误而失败。中途如果弹出"是否安装开发者工具",可以取消(它装的 Python 是 3.9,版本不够)。
- Windows:在安装程序的第一个界面先勾选"Add python.exe to PATH",再点击"Install Now"。

装好 Python 后,用 `/exit`(Codex 用 `/quit`)退出智能体,重新打开终端,再启动智能体,请它"继续完成准备"。

没有嵌入模型时,由 AI 阅读条文来挑选候选:能使用子智能体的环境(如 Claude Code)中由轻量模型的子智能体阅读,否则由智能体自己阅读。候选精度往往更高,但 token 消耗大,所以开始前会出示预估 token 数并征求同意。能使用子智能体时,会同时出示交给子智能体和自己阅读两种预估,由你选择。以后随时可以请它"帮我把 jcl 的嵌入模型准备好"。

## 5. 试运行

先问一个简单的问题:

> 中国的《环境保护法》还有效吗?

如果它回答"已因生态环境法典施行而废止"之类的内容,说明中国法的获取正常。接着请求比较:

> 比较日本《环境基本法》和中国《生态环境法典》的总则

智能体会获取法规、查找对应条文、与原文核对,然后写成报告。途中会多次请求执行命令的许可,请确认内容后允许。视法规篇幅,需要几分钟到几十分钟。报告(Markdown 文件)保存在工作文件夹中。用日语或英语提问,就会得到相应语言的报告。

## 遇到问题时

遇到问题时,先直接问智能体(例如"我装好了 jcl,接下来该做什么?")。把错误信息贴上去提问也很有效。常见情况如下:

- 找不到 `claude` 或 `codex`:重新打开终端。Claude Code 可以用 `claude doctor` 检查安装情况。
- 智能体找不到 `python3`:确认装好 Python 后,是否重新打开终端再启动了智能体。在 Windows 上,告诉它"这是 Windows,请用 py 代替 python3"。仍然不行的话,可能安装时没有勾选"Add python.exe to PATH",请重新安装。
- 出现 `CERTIFICATE_VERIFY_FAILED`,获取法规失败(macOS):没有运行"Install Certificates.command"(第 4 步)。
- 获取法规失败:可能是网络受限。请确认能否访问第 1 步中的域名。官方数据库无法访问时,技能会停下,不会改用网络搜索。

<details>
<summary>自己准备嵌入模型</summary>

在智能体之外的终端中执行(Windows 请把 `python3` 换成 `py`)。

1. 安装嵌入库 fastembed。如果出现 `externally-managed-environment` 错误(例如 macOS 上用的是 Homebrew 的 Python),请把错误信息贴给智能体,交给它准备。

   ```sh
   python3 -m pip install fastembed
   ```

2. 指定模型的保存位置。不指定的话,fastembed 会把模型放在临时文件夹,重启电脑等情况下可能被删除,需要重新下载。

   ```sh
   # macOS(zsh)。设置后重新打开终端
   echo 'export FASTEMBED_CACHE_PATH="$HOME/.cache/fastembed"' >> ~/.zshrc
   # Linux(bash)请把 ~/.zshrc 换成 ~/.bashrc
   ```

   ```powershell
   # Windows(PowerShell)。设置后重新打开 PowerShell
   setx FASTEMBED_CACHE_PATH "$env:USERPROFILE\.cache\fastembed"
   ```

3. 下载模型(约 2.2GB)。

   ```sh
   python3 -c "from fastembed import TextEmbedding; TextEmbedding('intfloat/multilingual-e5-large')"
   ```

这是撰写时的默认模型。请让智能体"检查 jcl 能否使用嵌入模型",显示 `ready: true` 就说明准备好了。如果是 `ready: false`,按显示的模型名和说明重新下载。

</details>
