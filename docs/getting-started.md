# Getting started from scratch

This guide is for people who use Claude or ChatGPT in a web browser but have never used a terminal or a coding agent. It covers everything needed to run these skills on your own computer.

## Why your own computer?

To find corresponding articles, the skills use an **embedding model**, an AI model that measures how close two texts are in meaning. Running it on your own computer is the cheapest and fastest way.

The skills also work in claude.ai on the web ([Quick start](../README.md#claudeai-web--desktop)). But claude.ai sets up its code environment afresh for each conversation, so the embedding model usually isn't available there. The agent then has a model read the articles and pick candidates, which uses many more tokens (your AI service's usage). It shows an estimate and asks before it starts, so you can try the web version first and set up your own computer if you keep using the skills.

On your computer you install a **coding agent**: an AI such as Claude Code or Codex that works by running commands on your machine. Once the agent is installed, you can ask it in plain language to set up Python and the embedding model for you.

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
  - Claude Code: a Claude Pro, Max, Ultra, Team or Enterprise plan, or an Anthropic Console account (the free plan does not include Claude Code)
  - Codex: a ChatGPT Plus, Pro, Business, Edu or Enterprise plan

The skills also need Python 3.10 or later. You'll ask the agent to set that up in step 4.

## 2. Open a terminal

A terminal is a window where you control the computer by typing commands. You only type the commands in steps 3 and 4 there; after that, you ask the agent in plain language.

- macOS: in Finder, open Applications → Utilities → Terminal (or search for "Terminal" with Spotlight)
- Windows: search for "PowerShell" in the Start menu and open Windows PowerShell

Paste a command and press Enter. When it finishes, the line starts with `%`, `$`, `>` or similar, and you can type the next one.

## 3. Install a coding agent and sign in

Install either Claude Code or Codex. If unsure, pick the one that matches the AI service you already pay for. Full comparisons have so far been tested only with Claude.

### Claude Code

1. Follow the [official Claude Code setup guide](https://code.claude.com/docs/en/setup) for your operating system. Installers execute code on your computer; verify the download comes from the vendor and check any published signature or checksum before running it.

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

1. Follow the [official Codex CLI installation guide](https://developers.openai.com/codex/cli/) for your operating system. Installers execute code on your computer; verify the download comes from the vendor and check any published signature or checksum before running it.

2. Reopen the terminal, make a working folder called `jcl-work` and start `codex` in it. Fetched laws and comparison reports are saved there. Next time, run `cd jcl-work`, then `codex`.

   ```sh
   mkdir jcl-work
   cd jcl-work
   codex
   ```

3. Choose "Sign in with ChatGPT" and sign in through your browser.

4. Codex blocks network access by default, so ask it to change its settings so it can fetch laws:

   > Add network_access = true under [sandbox_workspace_write] in ~/.codex/config.toml

   The file is outside the working folder, so Codex asks for permission. Check the request and allow it, then quit with `/quit`.

Installation methods may change. If something doesn't work, see the [official Codex repository](https://github.com/openai/codex).

## 4. Install the skills and ask the agent to finish setup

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

Once the agent has restarted, ask it to do the rest:

> Set up jcl for me. Check whether Python is installed and tell me how to install it if it isn't. Also set up the embedding model.

The agent checks whether Python is installed and recent enough, and walks you through installing it if needed. For the embedding model, it explains what is needed (a library and a model download) and how much time and disk space that will take, then asks before going ahead. The download can take tens of minutes on a slow connection, so ask when you have time. Comparisons work without embeddings, so you can also answer "skip embeddings for now".

When the agent asks permission to run a command, read it and allow it. Codex will ask to run outside its sandbox, because the setup writes outside the working folder.

If the agent asks you to run the Python installer yourself:

- macOS: after the python.org installer finishes, double-click "Install Certificates.command" in Applications → Python 3.x. Without it, fetching laws fails with a certificate error. If macOS offers to install developer tools along the way, you can cancel; the Python it installs is 3.9, too old.
- Windows: on the installer's first screen, tick "Add python.exe to PATH" before clicking "Install Now".

After installing Python, quit the agent (`/exit`, or `/quit` in Codex), reopen the terminal, start the agent again and ask it to "continue the setup".

Without embeddings, a model reads the articles and picks candidates: a lightweight sub-agent where sub-agents are available (as in Claude Code), otherwise the agent itself. The candidates tend to be more accurate, but this uses many tokens, so the agent shows an estimated token count and asks before starting. Where sub-agents are available, it shows estimates for both a sub-agent and reading the articles itself, and lets you choose. You can ask "set up jcl so it can use embeddings" at any time later.

## 5. Try it out

Begin with a light question:

> Is China's Environmental Protection Law still in force?

If it answers, for example, that the law was repealed when the Ecological Environment Code took effect, fetching Chinese law works. Then ask for a comparison:

> Compare the general provisions of Japan's Basic Environment Act and China's Ecological Environment Code

The agent fetches the laws, finds corresponding articles, checks quotes against the source text and writes a report. It asks permission to run commands several times along the way; read each request and allow it. Depending on the size of the laws, this takes a few minutes to tens of minutes. The report (a Markdown file) is saved in your working folder. Ask in Japanese or Chinese and the report is written in that language.

## Troubleshooting

When stuck, ask the agent first (e.g. "I installed jcl. What should I do next?"). Pasting an error message and asking about it also works. Common problems:

- `claude` or `codex` not found: reopen the terminal. For Claude Code, `claude doctor` checks the installation.
- The agent can't find `python3`: make sure you reopened the terminal after installing Python before starting the agent. On Windows, tell the agent "this is Windows, use py instead of python3". If that doesn't help, Python was probably installed without "Add python.exe to PATH"; reinstall it.
- Fetching fails with `CERTIFICATE_VERIFY_FAILED` (macOS): "Install Certificates.command" hasn't been run (step 4).
- Other fetch failures: the network may be restricted. Check that the domains in step 1 are reachable. When an official database can't be reached, the skills stop instead of falling back to web search.

<details>
<summary>Setting up the embedding model yourself</summary>

Run these in a terminal, outside the agent (on Windows, use `py` instead of `python3`).

1. Install the embedding library, fastembed. If you get an `externally-managed-environment` error (for example with Homebrew's Python on macOS), paste the error to the agent and let it do the setup.

   ```sh
   python3 -m pip install fastembed
   ```

2. Choose where the model is kept. Otherwise fastembed saves it in a temporary folder, where it may be deleted, for example on restart, and downloaded again.

   ```sh
   # macOS (zsh). Reopen the terminal afterwards
   echo 'export FASTEMBED_CACHE_PATH="$HOME/.cache/fastembed"' >> ~/.zshrc
   # On Linux (bash), use ~/.bashrc instead of ~/.zshrc
   ```

   ```powershell
   # Windows (PowerShell). Reopen PowerShell afterwards
   setx FASTEMBED_CACHE_PATH "$env:USERPROFILE\.cache\fastembed"
   ```

3. Download the model (about 2.2 GB).

   ```sh
   python3 -c "from fastembed import TextEmbedding; TextEmbedding('intfloat/multilingual-e5-large')"
   ```

This was the default model when this guide was written. Ask the agent "check whether jcl can use embeddings": `ready: true` means you're set. If it says `ready: false`, download the model it names, following its explanation.

</details>
