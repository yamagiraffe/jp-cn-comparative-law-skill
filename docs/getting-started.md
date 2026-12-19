# Getting started from scratch

This guide is for people who use Claude or ChatGPT in a web browser but have never used a terminal or a coding agent. It covers everything needed to run these skills on your own computer.

## Why your own computer?

To find corresponding articles, the skills use an **embedding model**, an AI model that measures how close two texts are in meaning. Running it on your own computer is the cheapest and fastest way.

The skills also work in claude.ai on the web ([Quick start](../README.md#claudeai-web--desktop)). But claude.ai sets up its code environment afresh for each conversation, so the embedding model usually isn't available there. The agent then has a model read the articles and pick candidates, which uses many more tokens (your AI service's usage). It shows an estimate and asks before it starts, so you can try the web version first and set up your own computer if you keep using the skills.

On your computer you install a **coding agent**: an AI such as Claude Code or Codex that works by running commands on your machine. You add the skills and the embedding model to it once, and from then on you ask in plain language, as in a chat.

| | claude.ai on the web | Coding agent on your computer |
|---|---|---|
| Setup | Upload the plugin and change a few settings | This guide (once) |
| Finding candidate articles | Mostly a model reading the articles (many tokens) | Embedding model (almost free) |
| Fetched laws and reports | Stay in the conversation | Saved in a folder on your computer |

Candidates from embeddings are less precise than those a model picks by reading the articles ([How matching articles are found](../README.md#how-matching-articles-are-found)). Either way, the agent reads the articles before it decides which ones correspond.

## 1. What you need

- A computer: macOS 13 or later, Windows 10 (1809 or later) or 11, or Linux (Ubuntu 20.04 or later, etc.), with at least 4 GB of RAM. For embeddings, keep about 3 GB of disk free (models range from about 0.2 to 2.2 GB, and the default model may change).
- An internet connection. Laws come from the e-Gov Law API (`laws.e-gov.go.jp`) and the National Database of Laws and Regulations (`flk.npc.gov.cn`, `flkoss.obs-bj2.cucloud.cn`), and the embedding model is downloaded once from Hugging Face (`huggingface.co` and related hosts). If your university or company network restricts these sites, ask your administrator.
- A paid AI account, one of:
  - Claude Code: a Claude Pro, Max, Team or Enterprise plan, or an Anthropic Console account (the free plan does not include Claude Code)
  - Codex: a ChatGPT Plus, Pro, Business, Edu or Enterprise plan
- Python 3.10 or later (installed in step 3)

## 2. Open a terminal

A terminal is a window where you control the computer by typing commands. From here on, you copy a command from this guide, paste it into the terminal and press Enter.

- macOS: in Finder, open Applications → Utilities → Terminal (or search for "Terminal" with Spotlight)
- Windows: search for "PowerShell" in the Start menu and open Windows PowerShell

When a command finishes, the line starts with `%`, `$`, `>` or similar, and you can type the next one.

## 3. Install Python

The skills' scripts run on Python. First check whether it is installed:

```sh
python3 --version      # macOS, Linux
py --version           # Windows
```

If it prints 3.10 or later (e.g. `Python 3.12.7`), go to the next step. If you see an error, or 3.9 or lower, download and run an installer from [python.org](https://www.python.org/downloads/). Use 3.12 or 3.13; the embedding library may not support a just-released version yet.

- macOS: if `python3 --version` offers to install developer tools, cancel it (the Python it installs is 3.9, too old). After the python.org installer finishes, double-click "Install Certificates.command" in Applications → Python 3.x. Without it, fetching laws fails with a certificate error. Reopen the terminal and check `python3 --version` again.
- Windows: on the installer's first screen, tick "Add python.exe to PATH" before clicking "Install Now". Reopen PowerShell and check `py --version`. On Windows, read `python3` in this guide as `py`. If the agent stops because it cannot find `python3`, tell it "this is Windows, use py instead of python3".

## 4. Install a coding agent and sign in

Install either Claude Code or Codex. If unsure, pick the one that matches the AI service you already pay for. Full comparisons have so far been tested only with Claude.

### Claude Code

1. Run this in the terminal:

   ```sh
   # macOS, Linux
   curl -fsSL https://claude.ai/install.sh | bash
   ```

   ```powershell
   # Windows (PowerShell)
   irm https://claude.ai/install.ps1 | iex
   ```

   On Windows, also install [Git for Windows](https://git-scm.com/downloads/win). The skills include bash commands, and the agent cannot run them without it.

2. Reopen the terminal and check that `claude --version` prints a version number.

3. Make a working folder called `jcl-work` and start Claude Code in it. Fetched laws and comparison reports are saved there.

   ```sh
   mkdir jcl-work
   cd jcl-work
   claude
   ```

   Next time, open the terminal, run `cd jcl-work`, then `claude`.

4. The first time, a browser opens; sign in with your Claude account. If asked whether to trust this folder, answer yes. Type `/exit` to quit.

If you'd rather not use a terminal, Claude Code is also available in the Claude desktop app ([official setup guide](https://code.claude.com/docs/en/setup)). This guide assumes the terminal version.

### Codex

1. Run this in the terminal:

   ```sh
   # macOS, Linux
   curl -fsSL https://chatgpt.com/codex/install.sh | sh
   ```

   ```powershell
   # Windows (PowerShell)
   powershell -ExecutionPolicy ByPass -c "irm https://chatgpt.com/codex/install.ps1 | iex"
   ```

2. Reopen the terminal, make a working folder called `jcl-work` and start `codex` in it. Fetched laws and comparison reports are saved there. Next time, run `cd jcl-work`, then `codex`.

   ```sh
   mkdir jcl-work
   cd jcl-work
   codex
   ```

3. Choose "Sign in with ChatGPT" and sign in through your browser. Then quit Codex with `/quit`.

4. Codex blocks network access by default, so change its settings file `config.toml` to let it fetch laws. Open the file with this command (it is created if missing):

   ```sh
   # macOS (opens in TextEdit)
   mkdir -p ~/.codex && touch ~/.codex/config.toml && open -e ~/.codex/config.toml
   ```

   ```powershell
   # Windows (opens in Notepad; answer Yes if asked to create the file)
   New-Item -ItemType Directory -Force "$env:USERPROFILE\.codex" | Out-Null; notepad "$env:USERPROFILE\.codex\config.toml"
   ```

   Add these two lines and save. If a `[sandbox_workspace_write]` line is already there, add only `network_access = true` below it. If TextEdit shows formatting controls, first choose Format → Make Plain Text.

   ```toml
   [sandbox_workspace_write]
   network_access = true
   ```

Installation methods may change. If something doesn't work, see the [official Codex repository](https://github.com/openai/codex).

## 5. Install the skills

In Claude Code, start `claude` and type these two lines one at a time. If asked where to install, choose the user scope (all your projects). Then quit with `/exit` and start `claude` again.

```
/plugin marketplace add yamagiraffe/jp-cn-comparative-law-skill
/plugin install jcl@jcl
```

For Codex, run these in a terminal where Codex is not running, then start `codex`.

```sh
codex plugin marketplace add yamagiraffe/jp-cn-comparative-law-skill
codex plugin add jcl@jcl
```

For other agents, see [Quick start](../README.md#quick-start).

## 6. Prepare the embedding model (optional, recommended)

The skills work without this step, but with it, finding candidate articles is fast and almost free.

The easiest way is to ask the agent:

> Set up jcl so it can use embeddings

The agent checks what is available, explains what is missing (a library to install and a model to download) and how much time and disk space that will take, then asks before going ahead. When it asks permission to run a command, read it and allow it. Codex will ask to run outside its sandbox, because the install and download write outside the working folder.

To do it yourself, run these in a terminal, outside the agent:

1. Install the embedding library, fastembed:

   ```sh
   python3 -m pip install fastembed     # Windows: py -m pip install fastembed
   ```

   If you get an `externally-managed-environment` error (for example with Homebrew's Python on macOS), paste the error to the agent and let it do the setup.

2. Choose where the model is kept (recommended). Otherwise fastembed saves it in a temporary folder, where it may be deleted, for example on restart, and downloaded again.

   ```sh
   # macOS (zsh). Reopen the terminal afterwards
   echo 'export FASTEMBED_CACHE_PATH="$HOME/.cache/fastembed"' >> ~/.zshrc
   # On Linux (bash), use ~/.bashrc instead of ~/.zshrc
   ```

   ```powershell
   # Windows (PowerShell). Reopen PowerShell afterwards
   setx FASTEMBED_CACHE_PATH "$env:USERPROFILE\.cache\fastembed"
   ```

3. Download the model. It is about 0.2 to 2.2 GB depending on the model and can take tens of minutes, so do it when you have time and a fast connection.

   ```sh
   python3 -c "from fastembed import TextEmbedding; TextEmbedding('intfloat/multilingual-e5-large')"
   # On Windows, replace the leading python3 with py
   ```

   This was the default model when this guide was written. Ask the agent "check whether jcl can use embeddings": `ready: true` means you're set. If it says `ready: false`, download the model it names, following its explanation, or let the agent do it.

If you skip this step, or embeddings can't be used, comparisons still work. A model reads the articles and picks candidates: a lightweight sub-agent where sub-agents are available (as in Claude Code), otherwise the agent itself. The candidates tend to be more accurate, but this uses many tokens, so the agent shows an estimated token count and asks before starting. Where sub-agents are available, it shows estimates for both a sub-agent and reading the articles itself, and lets you choose. See [How matching articles are found](../README.md#how-matching-articles-are-found).

## 7. Try it out

Start the agent and begin with a light question:

> Is China's Environmental Protection Law still in force?

If it answers, for example, that the law was repealed when the Ecological Environment Code took effect, fetching Chinese law works. Then ask for a comparison:

> Compare the general provisions of Japan's Basic Environment Act and China's Ecological Environment Code

The agent fetches the laws, finds corresponding articles, checks quotes against the source text and writes a report. It asks permission to run commands several times along the way; read each request and allow it. Depending on the size of the laws, this takes a few minutes to tens of minutes. The report (a Markdown file) is saved in your working folder. Ask in Japanese or Chinese and the report is written in that language.

## Troubleshooting

- `python3` (`py`) not found: make sure you reopened the terminal after installing Python. On Windows, check that you ticked "Add python.exe to PATH"; if not, reinstall.
- `claude` or `codex` not found: reopen the terminal. For Claude Code, `claude doctor` checks the installation.
- Fetching fails with `CERTIFICATE_VERIFY_FAILED` (macOS): run "Install Certificates.command" (step 3).
- Other fetch failures: the network may be restricted. Check that the domains in step 1 are reachable. When an official database can't be reached, the skills stop instead of falling back to web search.
- Not sure what to do next: ask the agent (e.g. "I installed jcl. What should I do next?"). Pasting an error message and asking about it also works.
