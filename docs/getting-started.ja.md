# はじめての方へ

普段は Web版の Claude や ChatGPT でチャットしていて、ターミナルやコーディングエージェントは使ったことがない方向けに、手元のパソコンでこのスキルを使えるようにするまでを順に説明します。

## なぜ手元のパソコンなのか

このスキルは、対応する条文を探すときに、条文の意味の近さを測る**埋め込みモデル**(学習済みのAIモデル)を手元で動かすのが最も安く速い方法です。Web版の Claude でもスキル自体は使えますが([クイックスタート](../README.ja.md#claude-web版デスクトップ版))、コード実行の環境が会話ごとに用意し直されるため、埋め込みモデルを使うには毎回インストールとダウンロードが必要になり、たいていは次に説明する「モデルが条文を読む方式」になってトークンを多く使います。**Web版では対応条文探しに埋め込みモデルを使えないことがあり、その場合はAIが条文を読んで候補を探すため、利用量が増えます。実行前に見積もりを示して確認します。まずWeb版で試し、継続して使う場合は Claude Code などの導入をおすすめします。**

そこで、手元のパソコンに**コーディングエージェント**(Claude Code や Codex など、パソコン上でコマンドを実行しながら作業してくれるAI)を入れ、そこにこのスキルと埋め込みモデルを入れて使うことを勧めます。一度準備すれば、あとはチャットと同じように日本語で頼むだけです。

なお、埋め込みは安く速い代わりに、出てくる候補はモデルが条文を読む方式より粗めです([詳しい使い方](../README.ja.md#詳しい使い方)の表)。どちらの方式でも、対応関係はエージェントが条文を読んで決めます。

| | Web版 Claude | 手元のコーディングエージェント |
|---|---|---|
| 準備 | プラグインのアップロードと設定だけ | このセクションの手順(初回だけ) |
| 対応条文の探し方 | 主にモデルが条文を読む(トークンを多く使う) | 埋め込みモデル(ほぼ費用なし) |
| 取得した法令や報告 | 会話の中に残る | パソコンのフォルダに残り、後から開ける |

全体の流れは次のとおりです。

1. 必要なものをそろえる
2. ターミナルを開く
3. Python を入れる
4. コーディングエージェントを入れてサインインする
5. スキルを入れる
6. 埋め込みモデルを準備する(任意、推奨)
7. 動作を確かめる

## 1. 必要なもの

- **パソコン**: macOS 13 以降、Windows 10(1809 以降)または 11、Linux(Ubuntu 20.04 以降など)。メモリ 4GB 以上。埋め込みを使うなら、ライブラリとモデルのための空き容量が要ります。モデルの大きさは選ぶモデルによって約 0.2〜2.2GB で、既定のモデルは今後変わることがあるので、余裕をみて 3GB ほど空けておくと安心です。
- **インターネット接続**: 法令は e-Gov法令API(`laws.e-gov.go.jp`)と国家法律法规数据库(`flk.npc.gov.cn`、`flkoss.obs-bj2.cucloud.cn`)から取得します。埋め込みモデルは初回だけ Hugging Face(`huggingface.co` など)から取得します(最大 2GB 程度のダウンロードになります)。大学や会社のネットワークでこれらへの接続が制限されている場合は、管理者に確認してください。
- **有料のAIサービスのアカウント**(どちらか一つ):
  - Claude Code: Claude の Pro・Max・Team・Enterprise プラン、または Anthropic Console のアカウント。無料プランでは使えません。
  - Codex: ChatGPT の Plus・Pro・Business・Edu・Enterprise プラン。
- **Python 3.10 以上**(手順3で入れます)。

## 2. ターミナルを開く

ターミナルは、文字でコマンドを打ってパソコンを操作する画面です。この先は、READMEに書かれたコマンドをコピーしてターミナルに貼り付け、Enter キーを押す、という操作の繰り返しです。

- **macOS**: Finder の「アプリケーション」→「ユーティリティ」→「ターミナル」を開く(Spotlight で「ターミナル」と検索しても開けます)。
- **Windows**: スタートメニューで「PowerShell」と検索し、「Windows PowerShell」を開く。

コマンドの実行が終わると、次のコマンドを打てる状態(行の先頭に `%`、`$`、`>` などが出る)に戻ります。

## 3. Python を入れる

このスキルのスクリプトは Python で動きます。まず、入っているかを確かめます。

```sh
python3 --version      # macOS・Linux
py --version           # Windows
```

`Python 3.10` 以上(例: `Python 3.12.7`)と表示されれば、次の手順へ進んでください。エラーが出る、または 3.9 以下なら、[python.org](https://www.python.org/downloads/) からインストーラをダウンロードして実行します。版は 3.12 か 3.13 を勧めます(出たばかりの最新版には、埋め込み用のライブラリがまだ対応していないことがあります)。

- **macOS**: `python3 --version` を実行したときに「デベロッパツールをインストールしますか」という画面が出たら、キャンセルして構いません(そこで入る Python は 3.9 で、足りません)。python.org のインストーラの指示どおりに進め、**終わったら「アプリケーション」→「Python 3.x」フォルダの「Install Certificates.command」をダブルクリックします**(これをしないと、法令の取得が証明書のエラーで失敗します)。ターミナルを一度閉じて開き直し、もう一度 `python3 --version` で確かめます。
- **Windows**: インストーラの最初の画面で **「Add python.exe to PATH」にチェックを入れてから**「Install Now」を押します。入れたら PowerShell を開き直し、`py --version` で確かめます。Windows では、このREADMEの `python3` を `py` に読み替えてください。エージェントが `python3` を見つけられずに止まったときは、「Windows なので python3 の代わりに py を使って」と伝えます。

## 4. コーディングエージェントを入れてサインインする

Claude Code か Codex のどちらかを入れます。迷ったら、普段使っているAIサービスのほうを選んでください(比較を最後まで通して確かめたのは Claude だけです)。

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

   Windows では、[Git for Windows](https://git-scm.com/downloads/win) も入れてください。このスキルの手順には bash のコマンドが含まれ、Git for Windows がないとエージェントがそのまま実行できません。

2. ターミナルを開き直し、`claude --version` でバージョン番号が出ることを確かめます。

3. 作業用のフォルダを作って移動し、Claude Code を起動します。取得した法令や比較報告は、このフォルダ(ホームフォルダの中の `jcl-work`)に保存されます。

   ```sh
   mkdir jcl-work
   cd jcl-work
   claude
   ```

   2回目からは `mkdir` は要りません。ターミナルを開いて `cd jcl-work` のあと `claude` を実行します。

4. 初回はブラウザが開くので、Claude のアカウントでサインインします。このフォルダを信頼するか聞かれたら、信頼すると答えます。終わるとターミナルに Claude Code の入力欄が出ます。終了するときは `/exit` と入力します。

ターミナルを使いたくない場合は、Claude のデスクトップアプリからも Claude Code を使えます。詳しくは[公式の導入手順](https://code.claude.com/docs/ja/setup)を参照してください(このREADMEの手順はターミナル版を前提にしています)。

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

2. ターミナルを開き直し、作業用のフォルダを作って移動してから `codex` を起動します。取得した法令や比較報告は、このフォルダ(ホームフォルダの中の `jcl-work`)に保存されます。2回目からは `cd jcl-work` のあと `codex` を実行します。

   ```sh
   mkdir jcl-work
   cd jcl-work
   codex
   ```

3. 「Sign in with ChatGPT」を選び、ブラウザで ChatGPT のアカウントにサインインします。終わったら `/quit` で Codex をいったん終了します。

4. Codex は既定で外部への通信を止めているので、法令を取得できるように設定ファイル `config.toml` を変えます。次のコマンドで開きます(ファイルがなければ作ります)。

   ```sh
   # macOS(テキストエディットで開く)
   mkdir -p ~/.codex && touch ~/.codex/config.toml && open -e ~/.codex/config.toml
   ```

   ```powershell
   # Windows(メモ帳で開く。ファイルを作るか聞かれたら「はい」)
   New-Item -ItemType Directory -Force "$env:USERPROFILE\.codex" | Out-Null; notepad "$env:USERPROFILE\.codex\config.toml"
   ```

   次の2行を加えて保存します。すでに `[sandbox_workspace_write]` の行があれば、その下に `network_access = true` だけを加えます。テキストエディットで文字の書式を変えられる表示になっていたら、先に「フォーマット」→「標準テキストにする」を選びます。

   ```toml
   [sandbox_workspace_write]
   network_access = true
   ```

インストールの方法は変わることがあります。うまくいかないときは [Codex の公式リポジトリ](https://github.com/openai/codex)を確認してください。

## 5. スキルを入れる

- **Claude Code**: `claude` を起動し、入力欄に次の2行を1行ずつ入力します。インストールする範囲を聞かれたら、自分のすべてのプロジェクトで使える範囲(user)を選びます。入れ終わったら `/exit` で一度終了し、もう一度 `claude` で起動します。

  ```
  /plugin marketplace add yamagiraffe/jp-cn-comparative-law-skill
  /plugin install jcl@jcl
  ```

- **Codex**: Codex を起動していない状態のターミナルで次を実行してから、`codex` を起動します。

  ```sh
  codex plugin marketplace add yamagiraffe/jp-cn-comparative-law-skill
  codex plugin add jcl@jcl
  ```

ほかのエージェントの場合は[クイックスタート](../README.ja.md#クイックスタート)を参照してください。

## 6. 埋め込みモデルを準備する(任意、推奨)

ここを飛ばしてもスキルは動きます。ただ、準備しておくと、対応する条文の候補探しがほぼ無料で速くなります。

**いちばん簡単な方法は、エージェントに頼むことです。** エージェントを起動して、次のように頼みます。

> jcl の埋め込みを使えるように準備して

エージェントは今使えるかを確かめ、足りないもの(ライブラリのインストール、モデルのダウンロード)と、かかる時間・容量を説明して了承を求めます。コマンドの実行を許可するか聞かれたら、内容を確かめて許可してください(Codex では、インストールとダウンロードを作業用フォルダの外で行うため、サンドボックスの外での実行の許可を求められます)。

自分で準備する場合は、ターミナル(エージェントの外)で次を実行します。

1. 埋め込み用のライブラリ(fastembed)を入れます。

   ```sh
   python3 -m pip install fastembed     # Windows は py -m pip install fastembed
   ```

   `externally-managed-environment` というエラーが出たら(macOS で Homebrew の Python が使われている場合など)、エラーの表示を貼り付けてエージェントに準備を任せてください。

2. (勧めます)モデルの保存先を決めておきます。fastembed は、指定しないとモデルを一時フォルダに保存するため、パソコンの再起動などで消えて取り直しになることがあります。

   ```sh
   # macOS(zsh)。設定したらターミナルを開き直す
   echo 'export FASTEMBED_CACHE_PATH="$HOME/.cache/fastembed"' >> ~/.zshrc
   # Linux(bash)の場合は ~/.zshrc を ~/.bashrc に変える
   ```

   ```powershell
   # Windows(PowerShell)。設定したら PowerShell を開き直す
   setx FASTEMBED_CACHE_PATH "$env:USERPROFILE\.cache\fastembed"
   ```

3. モデルをダウンロードします。大きさはモデルによって約 0.2〜2.2GB で、回線によっては数十分かかります。時間のとれるときに、速い回線で行ってください。

   ```sh
   python3 -c "from fastembed import TextEmbedding; TextEmbedding('intfloat/multilingual-e5-large')"
   # Windows は先頭の python3 を py に変える
   ```

   モデル名は執筆時点の既定です。既定のモデルは変わることがあるので、エージェントに「jcl の埋め込みが使えるか確かめて」と頼み、`ready: true` になるかを見てください。`ready: false` のときは、表示されたモデル名と説明に従って取り直します(エージェントに任せても構いません)。

**準備しなかった場合、または使えなかった場合**も、比較はできます。エージェントはモデルに条文を読ませて対応候補を選びます。Claude Code のようにサブエージェントを使える環境では軽量モデルのサブエージェントが、使えない環境ではエージェント自身が判定します。この方式は候補の精度が高いこともありますが、トークン(AIサービスの利用量)を多く使います。そのため、始める前に推定トークン数を示して了承を求めます(サブエージェントを使える環境では、サブエージェントに任せる場合とエージェント自身が読む場合の両方を示して選んでもらいます)。詳しくは[対応候補の探し方](../README.ja.md#対応候補の探し方)を参照してください。

## 7. 動作を確かめる

エージェントを起動して、まず軽い質問から試します。

> 中国の环境保护法はまだ有効?

国家法律法规数据库から法令の状態を取得し、生态环境法典の施行により廃止されたことなどを答えれば、中国側の取得は動いています。次に、比較を頼みます。

> 日本の環境基本法と中国の生态环境法典の総則を比べて

エージェントは法令を取得し、比較方法を選び、対応する条文を探し、原文と照合してから報告をまとめます。途中で何度かコマンドの実行の許可を求められるので、内容を確かめて許可してください。法令の大きさによって数分から数十分かかります。報告(Markdown ファイル)は作業用のフォルダに保存されます。英語や中国語で頼めば、その言語で答え、報告を書きます。

## 困ったとき

- **`python3`(`py`)が見つからない**: Python を入れたあとにターミナルを開き直したか確かめてください。Windows では、インストール時に「Add python.exe to PATH」にチェックを入れたかを確かめ、入れていなければインストールし直します。
- **`claude` や `codex` が見つからない**: ターミナルを開き直してください。Claude Code は `claude doctor` で設定を診断できます。
- **`CERTIFICATE_VERIFY_FAILED` と出て法令の取得に失敗する(macOS)**: python.org の Python を入れたあとの「Install Certificates.command」を実行していません。手順3を参照してください。
- **法令の取得に失敗する**: ネットワークの制限が考えられます。手順1のドメインに接続できるかを確かめてください。スキルは公式データベースに届かないとき、Web検索で代わりの情報を探さずに止まります。
- **何をすればよいか分からない**: エージェントにそのまま聞いてください(例: 「jcl をインストールしたけど、次に何をすればいい?」)。エラーの表示を貼り付けて聞くのも有効です。
