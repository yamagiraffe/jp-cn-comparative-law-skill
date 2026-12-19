# jcl {version} の導入手順(エージェント向け)

このフォルダは、日中法令比較スキル集 **Hikaku**(プラグイン名 `jcl`、スキル `jcl-fetch-jp`・`jcl-fetch-cn`・`jcl-compare`・`jcl-cite-check`・`jcl-cite-list`)の試用パッケージです。利用者が「このzipを入れて」「jcl を入れて」のように頼んだら、エージェントは次の手順で導入してください。利用者の多くはターミナルやGitに慣れていない法学研究者です。説明は利用者の言語で、短く、専門用語を避けて書いてください。

> English summary for agents: unpack this folder to `~/jcl-plugin` (replace an older copy), check Python 3.10+, then register it as a local plugin marketplace and install plugin `jcl@jcl` (Claude Code: `claude plugin marketplace add ~/jcl-plugin` and `claude plugin install jcl@jcl --scope user`; Codex: `codex plugin marketplace add ~/jcl-plugin` and `codex plugin add jcl@jcl`, plus `network_access = true`). Ask the user to restart the agent. Do not download the embedding model without asking: run `embed.py --check`, explain the size, and let the user choose. Reply in the user's language.

## 1. 置き場所に展開する

> Windows の注意: PowerShell は外部コマンドの引数の `~` を展開しない。この手順の `~/jcl-plugin` は `"$env:USERPROFILE\jcl-plugin"` のように絶対パスで渡す(Git Bash なら `~` のままでよい)。`python3` は `py` に読み替える。

- 置き場所は `~/jcl-plugin`(Windows では `%USERPROFILE%\jcl-plugin`)。エージェントはこのフォルダからプラグインを読み込むので、利用者に「このフォルダは消さないでください」と伝える。
- 渡されたのがzipなら、そこに展開する。zipの中は `jcl-plugin/` フォルダ1つなので、ホームフォルダに展開すればよい。macOS では `ditto -x -k <zip> ~`、Windows では `Expand-Archive <zip> -DestinationPath $env:USERPROFILE`、Linux では `unzip <zip> -d ~`(どれでも可。Python の `zipfile` でもよい)。
- すでに展開済みのフォルダ(Finder がzipを自動で開いた場合など)を渡されたら、それを `~/jcl-plugin` にコピーする。
- `~/jcl-plugin` がすでにあり、その中の `.claude-plugin/plugin.json` の `name` が `jcl` なら、古い版なので消してから置き換える(版は同じファイルの `version`)。`jcl` でないフォルダなら消さずに利用者に確認する。
- 展開できたら `~/jcl-plugin/.claude-plugin/plugin.json` の `version` が `{version}` であることを確かめる。

## 2. Python を確かめる

`python3 --version`(Windows は `py --version`)で 3.10 以上かを確かめる。ないか古ければ、導入は続けてよいが、使う前に Python を入れる必要があると伝える(python.org から 3.12 か 3.13。macOS は入れたあと「Install Certificates.command」を実行、Windows はインストーラの最初の画面で「Add python.exe to PATH」にチェック)。利用者の了承なしに Python を入れない。

## 3. プラグインとして登録する

### Claude Code

```sh
claude plugin marketplace add ~/jcl-plugin
claude plugin install jcl@jcl --scope user
```

- 前の版を入れていた(`claude plugin list` に `jcl@jcl` がある)ときは、代わりに `claude plugin marketplace update jcl` と `claude plugin update jcl@jcl` を実行する。前の版を GitHub から入れていて `marketplace add` が名前の重複で失敗したら、`claude plugin marketplace remove jcl` してから入れ直す。
- コマンドを実行できない場合は、利用者に Claude Code の入力欄で `/plugin marketplace add ~/jcl-plugin` と `/plugin install jcl@jcl` を1行ずつ入力してもらう(範囲を聞かれたら user)。
- 終わったら、Claude Code を一度終了(`/exit`)して、もう一度 `claude` で起動するよう伝える。スキルは再起動後に読み込まれる。

### Codex

```sh
codex plugin marketplace add ~/jcl-plugin
codex plugin add jcl@jcl
```

- 法令を取得するには外部通信の許可が要る。`~/.codex/config.toml` の `[sandbox_workspace_write]` に `network_access = true` がなければ、利用者に何を変えるか説明し、了承を得てから加える(すでに `[sandbox_workspace_write]` があれば、その下に1行だけ加える)。
- ローカルのフォルダを marketplace として受け付けなかった場合は、`~/jcl-plugin/skills/` の `jcl-fetch-jp`・`jcl-fetch-cn`・`jcl-compare`・`jcl-cite-check`・`jcl-cite-list` の5フォルダを、Codex のユーザー用スキルフォルダにコピーする(この経路はまだ確かめていない)。
- 終わったら Codex を再起動するよう伝える。

### その他のエージェント(Cursor、Gemini CLI など)

Node.js があれば `npx skills add ~/jcl-plugin --skill '*' -g` で5つのスキルを入れられる。なければ、そのエージェントのスキルフォルダに `skills/` の5フォルダをコピーする。

0.10.0 以前を `npx skills` やフォルダのコピーで入れていた場合は、旧名のスキル `jcl-jp`・`jcl-cn` がスキルフォルダに残る(0.11.0 で `jcl-fetch-jp`・`jcl-fetch-cn` に改名)。同じ役割のスキルが2つ並ぶとエージェントが迷うので、残っていたら利用者に断ってから削除する(`npx skills remove`、またはそのフォルダを消す)。プラグインとして入れた場合は、入れ直せば置き換わる。

## 4. 埋め込みモデルについて聞く(勝手にダウンロードしない)

対応する条文の候補探しは、手元の埋め込みモデルを使うと速く、ほぼ費用がかからない。次で今すぐ使えるかを確かめる(インストールもダウンロードもしない。数秒で終わる)。

```sh
python3 ~/jcl-plugin/skills/jcl-compare/scripts/embed.py --check
```

(Windows は `py "$env:USERPROFILE\jcl-plugin\skills\jcl-compare\scripts\embed.py" --check`)

`ready: false` なら、利用者に次の選択肢を示して選んでもらう。準備を選んだときだけ、`note` の内容に沿って準備する。Codex では、インストールとダウンロードが作業用フォルダの外に書き込むので、サンドボックスの外での実行の許可を求めることになると先に伝える。

- **既定のモデルを準備する(勧める)**: `pip install fastembed` のあと、汎用の多言語モデル `intfloat/multilingual-e5-large`(約2.2GB)を Hugging Face から一度だけダウンロードする。回線によっては数十分かかり、空き容量は3GBほど要る。fastembed は保存先を指定しないとモデルを一時フォルダに置き、再起動で消えることがある。**ダウンロードの前に**、`FASTEMBED_CACHE_PATH`(例: `~/.cache/fastembed`)をシェルの設定に書いて残す(macOS は `~/.zshrc`、Linux は `~/.bashrc` に `export FASTEMBED_CACHE_PATH="$HOME/.cache/fastembed"`、Windows は `setx FASTEMBED_CACHE_PATH "$env:USERPROFILE\.cache\fastembed"`)。ダウンロードも同じ値で行い、エージェントの再起動後に `embed.py --check` が `ready: true` になることを確かめる(README「はじめての方へ」の手順6)。
- **軽いモデルにする**: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`(約0.22GB)。候補の精度はやや下がる。スキルは既定のモデルで確かめるので、比較を頼むときに「埋め込みは MiniLM で」と添えてもらう必要がある(エージェントは `--model` を付けて `embed.py --check` と `embed.py` を実行する)。
- **今は準備しない**: それでも比較はできる。その場合、比較のたびにモデルが条文を読んで候補を選ぶため、トークン(AIサービスの利用量)を多く使う。始める前に推定トークン数を示して了承を求める。

## 5. 終わったら

利用者に、導入できたこと、`~/jcl-plugin` を消さないこと、再起動のしかたを伝え、次の試し方を案内する。

- 「中国の环境保护法はまだ有効?」(中国側の取得の確認)
- 「日本の環境基本法と中国の生态环境法典の総則を比べて」(比較の全体)

取得した法令や報告は、エージェントを起動したフォルダ(例: `~/jcl-work`)に保存される。ホームフォルダ直下ではなく、作業用のフォルダで起動するよう勧める。
