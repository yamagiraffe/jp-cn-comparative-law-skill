# はじめての方へ

Web版の Claude や ChatGPT は使っているけれど、ターミナルやコーディングエージェントは触ったことがない、という方向けの手順です。手元のパソコンでこのスキルを使えるようにするまでを説明します。

## 手元のパソコンで使う理由

条文の対応を探すとき、このスキルは**埋め込みモデル**(文の意味の近さを測るAIモデル)を使います。これを手元で動かすのがいちばん安く、速く済みます。

Web版の Claude でもスキルは使えます([クイックスタート](../README.ja.md#claude-web版デスクトップ版))。ただ、Web版はコードを動かす環境が会話ごとに作り直されるので、埋め込みモデルはたいてい使えません。その場合はAIが条文を読んで候補を選ぶため、トークン(AIサービスの利用量)を多く使います。始める前に推定量を示して確認を求めるので、まずWeb版で試し、続けて使うなら手元に入れる、という順でも構いません。

手元に入れるのは**コーディングエージェント**です。Claude Code や Codex のように、パソコン上でコマンドを実行しながら作業するAIです。これにスキルと埋め込みモデルを入れます。準備は初回だけで、あとはチャットと同じように日本語で頼めば動きます。

| | Web版 Claude | 手元のコーディングエージェント |
|---|---|---|
| 準備 | プラグインのアップロードと設定 | この手順(初回だけ) |
| 対応条文の候補探し | 主にAIが条文を読む(トークンを多く使う) | 埋め込みモデル(ほぼ費用なし) |
| 取得した法令や報告 | 会話の中に残る | パソコンのフォルダに残る |

埋め込みで出る候補は、AIが読んで選ぶ方式より粗めです([対応する条文の候補を探す仕組み](../README.ja.md#対応する条文の候補を探す仕組み))。どちらの方式でも、最終的な対応はエージェントが条文を読んで決めます。

## 1. 必要なもの

- パソコン: macOS 13 以降、Windows 10(1809 以降)または 11、Linux(Ubuntu 20.04 以降など)。メモリ 4GB 以上。埋め込みを使うなら空き容量を 3GB ほど(モデルは選ぶものによって約 0.2〜2.2GB で、既定のモデルは今後変わることがあります)。
- インターネット接続: 法令は e-Gov法令API(`laws.e-gov.go.jp`)と国家法律法规数据库(`flk.npc.gov.cn`、`flkoss.obs-bj2.cucloud.cn`)から、埋め込みモデルは初回だけ Hugging Face(`huggingface.co` など)から取得します。大学や会社のネットワークでこれらへの接続が制限されていたら、管理者に確認してください。
- 有料のAIサービスのアカウント(どちらか一つ)
  - Claude Code: Claude の Pro・Max・Team・Enterprise プラン、または Anthropic Console のアカウント(無料プランでは使えません)
  - Codex: ChatGPT の Plus・Pro・Business・Edu・Enterprise プラン
- Python 3.10 以上(手順3で入れます)

## 2. ターミナルを開く

ターミナルは、文字でコマンドを打ってパソコンを操作する画面です。この先は、ここに書かれたコマンドをコピーしてターミナルに貼り付け、Enter キーを押す、の繰り返しです。

- macOS: Finder の「アプリケーション」→「ユーティリティ」→「ターミナル」(Spotlight で「ターミナル」と検索してもよい)
- Windows: スタートメニューで「PowerShell」と検索し、「Windows PowerShell」を開く

コマンドが終わると、行の先頭に `%`、`$`、`>` などが出て、次のコマンドを打てる状態に戻ります。

## 3. Python を入れる

スキルのスクリプトは Python で動きます。まず入っているかを確かめます。

```sh
python3 --version      # macOS・Linux
py --version           # Windows
```

`Python 3.12.7` のように 3.10 以上が表示されたら、次の手順へ進んでください。エラーが出るか 3.9 以下なら、[python.org](https://www.python.org/downloads/) からインストーラをダウンロードして実行します。版は 3.12 か 3.13 にしてください(出たばかりの版には、埋め込み用のライブラリがまだ対応していないことがあります)。

- macOS: `python3 --version` で「デベロッパツールをインストールしますか」と出たら、キャンセルして構いません(そこで入る Python は 3.9 で足りません)。python.org のインストーラが終わったら、「アプリケーション」→「Python 3.x」フォルダの「Install Certificates.command」をダブルクリックします。これを忘れると、法令の取得が証明書のエラーで失敗します。ターミナルを開き直して、もう一度 `python3 --version` で確かめます。
- Windows: インストーラの最初の画面で「Add python.exe to PATH」にチェックを入れてから「Install Now」を押します。PowerShell を開き直し、`py --version` で確かめます。この手順の `python3` は `py` に読み替えてください。エージェントが `python3` を見つけられずに止まったら、「Windows なので python3 の代わりに py を使って」と伝えます。

## 4. コーディングエージェントを入れてサインインする

Claude Code か Codex のどちらかを入れます。迷ったら、普段使っているAIサービスのほうを選んでください。ただ、比較を最後まで通して確かめたのは Claude だけです。

### Claude Code の場合

1. ターミナルで次を実行します。

   ```sh
   # macOS・Linux
   curl -fsSL https://claude.ai/install.sh | bash
   ```

   ```powershell
   # Windows(PowerShell)
   irm https://claude.ai/install.ps1 | iex
   ```

   Windows では [Git for Windows](https://git-scm.com/downloads/win) も入れてください。スキルの手順には bash のコマンドが含まれていて、これがないとエージェントが実行できません。

2. ターミナルを開き直し、`claude --version` でバージョン番号が出ることを確かめます。

3. 作業用のフォルダ `jcl-work` を作り、そこで Claude Code を起動します。取得した法令や比較報告はこのフォルダに保存されます。

   ```sh
   mkdir jcl-work
   cd jcl-work
   claude
   ```

   2回目からは、ターミナルを開いて `cd jcl-work` のあと `claude` を実行します。

4. 初回はブラウザが開くので、Claude のアカウントでサインインします。このフォルダを信頼するか聞かれたら、信頼すると答えます。終了するときは `/exit` と入力します。

ターミナルを使いたくなければ、Claude のデスクトップアプリからも Claude Code を使えます([公式の導入手順](https://code.claude.com/docs/ja/setup))。この手順はターミナル版を前提にしています。

### Codex の場合

1. ターミナルで次を実行します。

   ```sh
   # macOS・Linux
   curl -fsSL https://chatgpt.com/codex/install.sh | sh
   ```

   ```powershell
   # Windows(PowerShell)
   powershell -ExecutionPolicy ByPass -c "irm https://chatgpt.com/codex/install.ps1 | iex"
   ```

2. ターミナルを開き直し、作業用のフォルダ `jcl-work` を作って `codex` を起動します。取得した法令や比較報告はこのフォルダに保存されます。2回目からは `cd jcl-work` のあと `codex` です。

   ```sh
   mkdir jcl-work
   cd jcl-work
   codex
   ```

3. 「Sign in with ChatGPT」を選び、ブラウザで ChatGPT のアカウントにサインインします。終わったら `/quit` でいったん終了します。

4. Codex は初期設定では外部と通信しないので、法令を取得できるよう設定ファイル `config.toml` を変えます。次のコマンドで開きます(ファイルがなければ新しく作られます)。

   ```sh
   # macOS(テキストエディットで開く)
   mkdir -p ~/.codex && touch ~/.codex/config.toml && open -e ~/.codex/config.toml
   ```

   ```powershell
   # Windows(メモ帳で開く。ファイルを作るか聞かれたら「はい」)
   New-Item -ItemType Directory -Force "$env:USERPROFILE\.codex" | Out-Null; notepad "$env:USERPROFILE\.codex\config.toml"
   ```

   次の2行を加えて保存します。`[sandbox_workspace_write]` の行がすでにあれば、その下に `network_access = true` だけを加えます。テキストエディットで書式を変えられる表示になっていたら、先に「フォーマット」→「標準テキストにする」を選んでください。

   ```toml
   [sandbox_workspace_write]
   network_access = true
   ```

インストールの方法は変わることがあります。うまくいかないときは [Codex の公式リポジトリ](https://github.com/openai/codex)を見てください。

## 5. スキルを入れる

Claude Code の場合は、`claude` を起動して入力欄に次の2行を1行ずつ入力します。インストールする範囲を聞かれたら user(自分のすべてのプロジェクト)を選びます。終わったら `/exit` で終了し、`claude` で起動し直します。

```
/plugin marketplace add yamagiraffe/jp-cn-comparative-law-skill
/plugin install jcl@jcl
```

Codex の場合は、Codex を起動していないターミナルで次を実行してから `codex` を起動します。

```sh
codex plugin marketplace add yamagiraffe/jp-cn-comparative-law-skill
codex plugin add jcl@jcl
```

ほかのエージェントは[クイックスタート](../README.ja.md#クイックスタート)を見てください。

## 6. 埋め込みモデルを準備する(任意、勧めます)

飛ばしてもスキルは動きますが、準備すると対応条文の候補探しが速く、ほぼ無料になります。

エージェントに頼むのがいちばん簡単です。

> jcl の埋め込みを使えるように準備して

エージェントは、今すぐ使えるかを確かめたうえで、足りないもの(ライブラリのインストールとモデルのダウンロード)と、かかる時間・容量を説明してから了承を求めます。コマンドの実行を許可するか聞かれたら、内容を見て許可してください。Codex では作業用フォルダの外に書き込むので、サンドボックスの外での実行の許可を求められます。

自分で準備するなら、エージェントの外のターミナルで次を実行します。

1. 埋め込み用のライブラリ fastembed を入れます。

   ```sh
   python3 -m pip install fastembed     # Windows は py -m pip install fastembed
   ```

   `externally-managed-environment` というエラーが出たら(macOS で Homebrew の Python が使われている場合など)、エラーを貼り付けてエージェントに任せてください。

2. モデルの保存先を決めます(勧めます)。決めないと fastembed は一時フォルダに保存するので、再起動などで消えて取り直しになることがあります。

   ```sh
   # macOS(zsh)。設定したらターミナルを開き直す
   echo 'export FASTEMBED_CACHE_PATH="$HOME/.cache/fastembed"' >> ~/.zshrc
   # Linux(bash)の場合は ~/.zshrc を ~/.bashrc に変える
   ```

   ```powershell
   # Windows(PowerShell)。設定したら PowerShell を開き直す
   setx FASTEMBED_CACHE_PATH "$env:USERPROFILE\.cache\fastembed"
   ```

3. モデルをダウンロードします。約 0.2〜2.2GB(モデルによる)で、回線によっては数十分かかるので、時間のあるときに速い回線で行ってください。

   ```sh
   python3 -c "from fastembed import TextEmbedding; TextEmbedding('intfloat/multilingual-e5-large')"
   # Windows は先頭の python3 を py に変える
   ```

   このモデル名は執筆時点の既定です。エージェントに「jcl の埋め込みが使えるか確かめて」と頼み、`ready: true` と出れば準備できています。`ready: false` なら、表示されたモデル名と説明に従って取り直してください(エージェントに任せても構いません)。

埋め込みを準備しなかったときや使えなかったときも、比較はできます。その場合はAIが条文を読んで対応候補を選びます。Claude Code のようにサブエージェントを使える環境では軽量モデルのサブエージェントが、使えない環境ではエージェント自身が読みます。候補の精度は高めですが、トークンを多く使うので、エージェントは始める前に推定トークン数を示して了承を求めます(サブエージェントを使える環境では、サブエージェントに任せる場合と自分で読む場合の両方を示します)。詳しくは[対応する条文の候補を探す仕組み](../README.ja.md#対応する条文の候補を探す仕組み)を見てください。

## 7. 動作を確かめる

エージェントを起動し、まず軽い質問をします。

> 中国の环境保护法はまだ有効?

生态环境法典の施行で廃止されたことなどを答えれば、中国側の取得は動いています。次に比較を頼みます。

> 日本の環境基本法と中国の生态环境法典の総則を比べて

エージェントは法令を取得し、対応する条文を探し、原文と照合してから報告をまとめます。途中で何度かコマンドの実行の許可を求められるので、内容を見て許可してください。法令の大きさによって数分から数十分かかります。報告(Markdown ファイル)は作業用のフォルダに保存されます。英語や中国語で頼めば、その言語で報告を書きます。

## 困ったとき

- `python3`(`py`)が見つからない: Python を入れたあとターミナルを開き直したか確かめてください。Windows では「Add python.exe to PATH」にチェックを入れたかを確かめ、入れていなければインストールし直します。
- `claude` や `codex` が見つからない: ターミナルを開き直してください。Claude Code は `claude doctor` で設定を診断できます。
- `CERTIFICATE_VERIFY_FAILED` と出て法令を取得できない(macOS): 「Install Certificates.command」を実行してください(手順3)。
- 法令を取得できない: ネットワークの制限が考えられます。手順1のドメインに接続できるか確かめてください。公式データベースに届かないとき、スキルはWeb検索で代用せずに止まります。
- 次に何をすればよいか分からない: エージェントにそのまま聞いてください(例: 「jcl を入れたけど、次は何をすればいい?」)。エラーを貼り付けて聞くのも早道です。
