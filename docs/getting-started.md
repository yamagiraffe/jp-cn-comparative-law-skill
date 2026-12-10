# Getting started from scratch

This section is for readers who normally chat with Claude or ChatGPT in a web browser and have never used a terminal or a coding agent. It walks through everything needed to use these skills on your own computer.

## Why your own computer?

To find corresponding articles, the cheapest and fastest method is to run an **embedding model** (a pretrained AI model that measures how close two articles are in meaning) on your machine. The skills also work in claude.ai on the web ([Quick start](../README.md#claudeai-web--desktop)), but its code execution environment is set up afresh for each conversation, so the embedding model would have to be installed and downloaded every time. In practice the agent usually falls back to having a model read the articles (described below), which uses many more tokens.

We therefore recommend installing a **coding agent** (an AI such as Claude Code or Codex that works on your computer by running commands) and adding these skills and the embedding model to it. Once set up, you just ask in plain language, as in a chat.

Note that embeddings are cheap and fast, but their candidates are rougher than those from a model reading the articles (see the table in [Advanced usage](../README.md#advanced-usage)). Either way, the agent reads the articles before deciding on correspondences.

| | claude.ai on the web | Coding agent on your computer |
|---|---|---|
| Setup | Upload the plugin and change a few settings | The steps in this section (once) |
| How corresponding articles are found | Mostly by a model reading the articles (many tokens) | Embedding model (almost free) |
| Fetched laws and reports | Stay in the conversation | Saved in a folder on your computer |

The steps are:

1. Check what you need
2. Open a terminal
3. Install Python
4. Install a coding agent and sign in
5. Install the skills
6. Prepare the embedding model (optional, recommended)
7. Try it out

## 1. What you need

- **A computer**: macOS 13 or later, Windows 10 (1809 or later) or 11, or Linux (Ubuntu 20.04 or later, etc.), with at least 4 GB of RAM. Embeddings need disk space for the library and the model. Models range from about 0.2 to 2.2 GB, and the default model may change, so leaving about 3 GB free is a safe margin.
- **An internet connection**: laws are fetched from the e-Gov Law API (`laws.e-gov.go.jp`) and the National Database of Laws and Regulations (`flk.npc.gov.cn`, `flkoss.obs-bj2.cucloud.cn`). The embedding model is downloaded once from Hugging Face (`huggingface.co` and related hosts); this can be a download of up to about 2 GB. If your university or company network restricts these sites, ask your administrator.
- **A paid AI account** (one of):
  - Claude Code: a Claude Pro, Max, Team or Enterprise plan, or an Anthropic Console account. The free plan does not include Claude Code.
  - Codex: a ChatGPT Plus, Pro, Business, Edu or Enterprise plan.
- **Python 3.10 or later** (installed in step 3).

## 2. Open a terminal

A terminal is a window where you control the computer by typing commands. From here on, you copy a command from this README, paste it into the terminal and press Enter.

- **macOS**: in Finder, open Applications → Utilities → Terminal (or search for "Terminal" with Spotlight).
- **Windows**: search for "PowerShell" in the Start menu and open Windows PowerShell.

When a command finishes, the terminal is ready for the next one (the line starts with `%`, `$`, `>` or similar).

## 3. Install Python

The skills' scripts run on Python. First check whether it is installed:

```sh
python3 --version      # macOS, Linux
py --version           # Windows
```

If it prints `Python 3.10` or later (e.g. `Python 3.12.7`), go to the next step. If you see an error, or the version is 3.9 or lower, download and run an installer from [python.org](https://www.python.org/downloads/). We recommend 3.12 or 3.13 (the embedding library may not yet support a just-released version).

- **macOS**: if running `python3 --version` brings up a dialog offering to install developer tools, you can cancel it (the Python it installs is 3.9, which is too old). Follow the python.org installer, and **when it finishes, double-click "Install Certificates.command" in Applications → Python 3.x** (without this, fetching laws fails with a certificate error). Close and reopen the terminal and check `python3 --version` again.
- **Windows**: on the installer's first screen, **tick "Add python.exe to PATH"** before clicking "Install Now". Afterwards, reopen PowerShell and check `py --version`. On Windows, read `python3` in this README as `py`. If the agent stops because it cannot find `python3`, tell it "this is Windows, use py instead of python3".

## 4. Install a coding agent and sign in

Install either Claude Code or Codex. If unsure, pick the one that matches the AI service you already pay for (full comparisons have so far been run only with Claude).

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

   On Windows, also install [Git for Windows](https://git-scm.com/downloads/win). The skills' steps include bash commands, which the agent cannot run as written without it.

2. Reopen the terminal and check that `claude --version` prints a version number.

3. Make a working folder, move into it and start Claude Code. Fetched laws and comparison reports are saved in this folder (`jcl-work` in your home folder).

   ```sh
   mkdir jcl-work
   cd jcl-work
   claude
   ```

   Next time you don't need `mkdir`: open the terminal, run `cd jcl-work`, then `claude`.

4. The first time, a browser opens; sign in with your Claude account. If asked whether to trust this folder, answer yes. The Claude Code prompt then appears in the terminal. Type `/exit` to quit.

If you prefer not to use a terminal, Claude Code is also available in the Claude desktop app; see the [official setup guide](https://code.claude.com/docs/en/setup). The steps in this README assume the terminal version.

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

2. Reopen the terminal, make a working folder, move into it and start `codex`. Fetched laws and comparison reports are saved in this folder (`jcl-work` in your home folder). Next time, run `cd jcl-work`, then `codex`.

   ```sh
   mkdir jcl-work
   cd jcl-work
   codex
   ```

3. Choose "Sign in with ChatGPT" and sign in to your ChatGPT account in the browser. Then quit Codex with `/quit`.

4. Codex blocks network access by default, so change its settings file `config.toml` to allow fetching laws. Open it with this command (it is created if missing):

   ```sh
   # macOS (opens in TextEdit)
   mkdir -p ~/.codex && touch ~/.codex/config.toml && open -e ~/.codex/config.toml
   ```

   ```powershell
   # Windows (opens in Notepad; answer Yes if asked to create the file)
   New-Item -ItemType Directory -Force "$env:USERPROFILE\.codex" | Out-Null; notepad "$env:USERPROFILE\.codex\config.toml"
   ```

   Add these two lines and save. If there is already a `[sandbox_workspace_write]` line, add only `network_access = true` below it. If TextEdit shows rich-text formatting controls, first choose Format → Make Plain Text.

   ```toml
   [sandbox_workspace_write]
   network_access = true
   ```

Installation methods may change. If something does not work, see the [official Codex repository](https://github.com/openai/codex).

## 5. Install the skills

- **Claude Code**: start `claude` and type these two lines one at a time. If asked where to install, choose the scope that covers all your projects (user). Then quit with `/exit` and start `claude` again.

  ```
  /plugin marketplace add yamagiraffe/jp-cn-comparative-law-skill
  /plugin install jcl@jcl
  ```

- **Codex**: run these in a terminal where Codex is not running, then start `codex`.

  ```sh
  codex plugin marketplace add yamagiraffe/jp-cn-comparative-law-skill
  codex plugin add jcl@jcl
  ```

For other agents, see [Quick start](../README.md#quick-start).

## 6. Prepare the embedding model (optional, recommended)

The skills work without this step, but with it, finding candidate articles becomes fast and almost free.

**The easiest way is to ask the agent.** Start it and ask:

> Set up jcl so it can use embeddings

The agent checks what is available, explains what is missing (installing a library, downloading the model) with the time and disk space it takes, and asks for your go-ahead. When it asks permission to run a command, read it and allow it (Codex asks for permission to run outside its sandbox, because the installation and download happen outside the working folder).

To do it yourself, run these in a terminal (outside the agent):

1. Install the embedding library (fastembed):

   ```sh
   python3 -m pip install fastembed     # Windows: py -m pip install fastembed
   ```

   If you get an `externally-managed-environment` error (for example when Homebrew's Python is used on macOS), paste the error to the agent and let it do the setup.

2. (Recommended) Choose where the model is kept. Unless told otherwise, fastembed saves the model in a temporary folder, where it may be deleted (e.g. on restart) and downloaded again.

   ```sh
   # macOS (zsh). Reopen the terminal afterwards
   echo 'export FASTEMBED_CACHE_PATH="$HOME/.cache/fastembed"' >> ~/.zshrc
   # On Linux (bash), use ~/.bashrc instead of ~/.zshrc
   ```

   ```powershell
   # Windows (PowerShell). Reopen PowerShell afterwards
   setx FASTEMBED_CACHE_PATH "$env:USERPROFILE\.cache\fastembed"
   ```

3. Download the model. Depending on the model it is about 0.2 to 2.2 GB, which can take tens of minutes on a slow connection, so do this when you have time and a fast connection:

   ```sh
   python3 -c "from fastembed import TextEmbedding; TextEmbedding('intfloat/multilingual-e5-large')"
   # On Windows, replace the leading python3 with py
   ```

   This is the default model at the time of writing, and the default may change. Ask the agent "check whether jcl can use embeddings" and see whether it reports `ready: true`. If it reports `ready: false`, download the model it names, following its explanation (or let the agent do it).

**If you skip this step, or embeddings cannot be used**, comparisons still work. The agent has a model read the articles and pick candidates: a lightweight sub-agent where sub-agents are available (as in Claude Code), otherwise the agent itself. This can give more accurate candidates but uses many tokens (your AI service's usage), so the agent shows an estimated token count and asks before starting (where sub-agents are available, it shows estimates both for a sub-agent and for reading the articles itself, and lets you choose). See [How candidates are found](../README.md#how-candidates-are-found).

## 7. Try it out

Start the agent and begin with a light question:

> Is China's Environmental Protection Law still in force?

If it fetches the law's status from the National Database of Laws and Regulations and answers, for example, that it was repealed when the Ecological Environment Code took effect, fetching Chinese law works. Then ask for a comparison:

> Compare the general provisions of Japan's Basic Environment Act and China's Ecological Environment Code

The agent fetches the laws, chooses a comparison approach, finds corresponding articles, checks quotes against the source text and writes a report. It asks for permission to run commands several times along the way; read each request and allow it. Depending on the size of the laws, this takes from a few minutes to tens of minutes. The report (a Markdown file) is saved in your working folder. Replies and reports follow the language you ask in, so asking in Japanese or Chinese gives a report in that language.

## Troubleshooting

- **`python3` (`py`) not found**: make sure you reopened the terminal after installing Python. On Windows, check that you ticked "Add python.exe to PATH"; if not, reinstall.
- **`claude` or `codex` not found**: reopen the terminal. For Claude Code, `claude doctor` diagnoses the installation.
- **Fetching a law fails with `CERTIFICATE_VERIFY_FAILED` (macOS)**: "Install Certificates.command" has not been run after installing the python.org Python. See step 3.
- **Fetching a law fails**: the network may be restricted. Check that the domains in step 1 are reachable. When an official database cannot be reached, the skills stop rather than look for substitutes with web search.
- **Not sure what to do next**: just ask the agent (e.g. "I installed jcl. What should I do next?"). Pasting an error message and asking about it also helps.
