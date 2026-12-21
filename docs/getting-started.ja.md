# はじめての方へ

Web版の Claude や ChatGPT は使っているけれど、ターミナルやコーディングエージェントは触ったことがない、という方向けの手順です。手元のパソコンでこのスキルを使えるようにするまでを説明します。

## 手元のパソコンで使う理由

条文の対応を探すとき、このスキルは**埋め込みモデル**(文の意味の近さを測るAIモデル)を使います。これを手元で動かすのがいちばん安く、速く済みます。

Web版の Claude でもスキルは使えます([クイックスタート](../README.ja.md#claude-web版デスクトップ版))。ただ、Web版はコードを動かす環境が会話ごとに作り直されるので、埋め込みモデルはたいてい使えません。その場合はAIが条文を読んで候補を選ぶため、トークン(AIサービスの利用量)を多く使います。始める前に推定量を示して確認を求めるので、まずWeb版で試し、続けて使うなら手元に入れる、という順でも構いません。

手元に入れるのは**コーディングエージェント**です。Claude Code や Codex のように、パソコン上でコマンドを実行しながら作業するAIです。エージェントを入れてしまえば、Python や埋め込みモデルの準備も日本語で頼めます。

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
  - Claude Code: Claude の Pro・Max・Ultra・Team・Enterprise プラン、または Anthropic Console のアカウント(無料プランでは使えません)
  - Codex: ChatGPT の Plus・Pro・Business・Edu・Enterprise プラン

スキルを動かすには Python 3.10 以上も要りますが、これは手順4でエージェントに準備を頼みます。

## 2. ターミナルを開く

ターミナルは、文字でコマンドを打ってパソコンを操作する画面です。ここで打つのは手順3と4のコマンドだけで、そのあとはエージェントに日本語で頼みます。

- macOS: Finder の「アプリケーション」→「ユーティリティ」→「ターミナル」(Spotlight で「ターミナル」と検索してもよい)
- Windows: スタートメニューで「PowerShell」と検索し、「Windows PowerShell」を開く

コマンドを貼り付けて Enter キーを押し、終わると行の先頭に `%`、`$`、`>` などが出て、次のコマンドを打てる状態に戻ります。

## 3. コーディングエージェントを入れてサインインする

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

3. 「Sign in with ChatGPT」を選び、ブラウザで ChatGPT のアカウントにサインインします。

4. Codex は初期設定では外部と通信しないので、法令を取得できるように設定を変えてもらいます。Codex の入力欄でこう頼みます。

   > ~/.codex/config.toml の [sandbox_workspace_write] に network_access = true を加えて

   作業用フォルダの外のファイルなので、実行の許可を求められます。内容を見て許可し、終わったら `/quit` で終了します。

インストールの方法は変わることがあります。うまくいかないときは [Codex の公式リポジトリ](https://github.com/openai/codex)を見てください。

## 4. スキルを入れて、準備を頼む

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

起動し直したら、残りの準備をエージェントに頼みます。

> jcl を使えるように準備して。Python が入っているか確かめて、なければ入れ方を教えて。埋め込みモデルも使えるようにして

エージェントは Python の有無と版を確かめ、足りなければ入れ方を案内します。続けて埋め込みモデルについて、要るもの(ライブラリとモデルのダウンロード)と、かかる時間・容量を説明してから了承を求めます。モデルのダウンロードは回線によっては数十分かかるので、時間のあるときに頼んでください。埋め込みを準備しなくても比較はできるので、「今は埋め込みはいらない」と答えても構いません。

途中でコマンドの実行を許可するか聞かれたら、内容を見て許可してください。Codex では作業用フォルダの外に書き込むので、サンドボックスの外での実行の許可を求められます。

Python のインストーラを自分で動かすよう案内されたときは、次の点に気をつけてください。

- macOS: python.org のインストーラが終わったら、「アプリケーション」→「Python 3.x」フォルダの「Install Certificates.command」をダブルクリックします。これを忘れると、法令の取得が証明書のエラーで失敗します。途中で「デベロッパツールをインストールしますか」と出ても、そこで入る Python は 3.9 で足りないので、キャンセルして構いません。
- Windows: インストーラの最初の画面で「Add python.exe to PATH」にチェックを入れてから「Install Now」を押します。

Python を入れたら、エージェントを `/exit`(Codex は `/quit`)で終了し、ターミナルを開き直してから起動し直して、「続きの準備をして」と頼みます。

埋め込みを準備しなかったときや使えなかったときは、AIが条文を読んで対応候補を選びます。Claude Code のようにサブエージェントを使える環境では軽量モデルのサブエージェントが、使えない環境ではエージェント自身が読みます。候補の精度は高めですが、トークンを多く使うので、エージェントは始める前に推定トークン数を示して了承を求めます(サブエージェントを使える環境では、サブエージェントに任せる場合と自分で読む場合の両方を示します)。あとから「jcl の埋め込みを使えるように準備して」と頼むこともできます。

## 5. 動作を確かめる

まず軽い質問をします。

> 中国の环境保护法はまだ有効?

生态环境法典の施行で廃止されたことなどを答えれば、中国側の取得は動いています。次に比較を頼みます。

> 日本の環境基本法と中国の生态环境法典の総則を比べて

エージェントは法令を取得し、対応する条文を探し、原文と照合してから報告をまとめます。途中で何度かコマンドの実行の許可を求められるので、内容を見て許可してください。法令の大きさによって数分から数十分かかります。報告(Markdown ファイル)は作業用のフォルダに保存されます。英語や中国語で頼めば、その言語で報告を書きます。

## 困ったとき

困ったら、まずエージェントにそのまま聞いてください(例: 「jcl を入れたけど、次は何をすればいい?」)。エラーの表示を貼り付けて聞くのも早道です。よくあるものは次のとおりです。

- `claude` や `codex` が見つからない: ターミナルを開き直してください。Claude Code は `claude doctor` で設定を診断できます。
- エージェントが `python3` を見つけられない: Python を入れたあと、ターミナルを開き直してからエージェントを起動したか確かめてください。Windows では「Windows なので python3 の代わりに py を使って」と伝えます。それでも見つからなければ、「Add python.exe to PATH」にチェックを入れずに入れた可能性があるので、入れ直します。
- `CERTIFICATE_VERIFY_FAILED` と出て法令を取得できない(macOS): 「Install Certificates.command」を実行していません(手順4)。
- 法令を取得できない: ネットワークの制限が考えられます。手順1のドメインに接続できるか確かめてください。公式データベースに届かないとき、スキルはWeb検索で代用せずに止まります。

<details>
<summary>埋め込みモデルを自分で準備する場合</summary>

エージェントの外のターミナルで次を実行します(Windows は `python3` を `py` に読み替えます)。

1. 埋め込み用のライブラリ fastembed を入れます。`externally-managed-environment` というエラーが出たら(macOS で Homebrew の Python が使われている場合など)、エラーを貼り付けてエージェントに任せてください。

   ```sh
   python3 -m pip install fastembed
   ```

2. モデルの保存先を決めます。決めないと fastembed は一時フォルダに保存するので、再起動などで消えて取り直しになることがあります。

   ```sh
   # macOS(zsh)。設定したらターミナルを開き直す
   echo 'export FASTEMBED_CACHE_PATH="$HOME/.cache/fastembed"' >> ~/.zshrc
   # Linux(bash)の場合は ~/.zshrc を ~/.bashrc に変える
   ```

   ```powershell
   # Windows(PowerShell)。設定したら PowerShell を開き直す
   setx FASTEMBED_CACHE_PATH "$env:USERPROFILE\.cache\fastembed"
   ```

3. モデルをダウンロードします(約 2.2GB)。

   ```sh
   python3 -c "from fastembed import TextEmbedding; TextEmbedding('intfloat/multilingual-e5-large')"
   ```

このモデル名は執筆時点の既定です。エージェントに「jcl の埋め込みが使えるか確かめて」と頼み、`ready: true` と出れば準備できています。`ready: false` なら、表示されたモデル名と説明に従って取り直してください。

</details>
