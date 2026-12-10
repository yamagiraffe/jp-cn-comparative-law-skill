<div align="center">

<img src="assets/hikaku.svg" width="96" height="96" alt="">

# Hikaku

<sub>jp-cn-comparative-law-skill ・ プラグイン名 <code>jcl</code></sub>

日本と中国の法令を公式データベースから最新版で取得し、条文単位で比較・検証するAIエージェント向けスキル集

[English](README.md) | **日本語** | [简体中文](README.zh-CN.md)

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](#必要なもの)
[![Version](https://img.shields.io/badge/version-0.10.0-green.svg)](.claude-plugin/plugin.json)
[![Agent Skills](https://img.shields.io/badge/Agent-Skills-D97757)](#クイックスタート)

[特長](#特長) · [クイックスタート](#クイックスタート) · [はじめての方へ](#はじめての方へ) · [出力例](#出力例) · [スキル一覧](#スキル一覧) · [詳しい使い方](#詳しい使い方) · [開発者向け](#開発者向け) · [ライセンス](#ライセンス)

</div>

Claude(Web版・デスクトップ版・Claude Code)、Codex、Gemini CLI、Cursor、GitHub Copilot など、Agent Skills に対応したエージェントで使えます。

> [!WARNING]
> **ベータ版です。** コマンド、出力形式、`jcl-law` / `jcl-comparison` の仕様は予告なく変わることがあります。不具合は [Issues](https://github.com/yamagiraffe/jp-cn-comparative-law-skill/issues) で知らせてください。

<p align="center">
  <img src="assets/pipeline.ja.svg" alt="処理の流れ: 日本と中国の法令を公式データベースから取得し、形式をそろえ、対応する条文を探し、違いを整理し、原文と照合して(誤りや改善点があれば直して再照合)、比較報告にまとめる" width="100%">
</p>

> [!NOTE]
> 返答と報告は、質問に使った言語で書かれます。日本語で聞けば日本語、英語なら英語、中国語なら中国語の報告になります(それ以外の言語では、報告の決まった見出しをAIが訳します)。条文は常に原文のまま引用し、報告の言語への訳には参考訳(非公式)と明記します。

## 特長

- **法令もプロンプトも要らない**: AIを使うそこの法学者さん、苦労して法令を探してきてチャットにアップロードし、比べ方を細かく指示するのにうんざりしていませんか?このスキルなら「日本の○○法と中国の△△法を比べて」と頼むだけで、法令の取得、比較の指示、さらには対応関係の整理やレポートの執筆まで一発です。
- **公式データベースから最新版を取得**: 素のAIエージェントは記憶やWeb検索に頼るため、原文を参照せずに回答してしまいます。ひどいときには、存在しない条文を勝手に作り出したり、ニュースや誰かのブログ記事を参照してしまったり。このスキルでは公式の法令データベースから最新の法令を取得します。日本の法令は [e-Gov法令API v2](https://laws.e-gov.go.jp/apitop/) から、中国の法令は[国家法律法规数据库](https://flk.npc.gov.cn/)から取得します。
- **AIがやりがちな誤りを防ぐ**: AIに法令を比べさせると、条文の文言を変えて引いたり、調べきらずに「規定がない」と言い切ったりしがちです。そして「ちゃんと原文を使った?」と聞くと、自信満々に「そうです!」と答えるけどなんだか信じられないってことありますよね。このスキルはAIエージェントが条文を扱う際に公式データベースから取得した原文と突き合わせて検証を行わせます。AIエージェントが自信のない箇所には「要確認」が付きます。
- **問いに合わせて比較方法を選ぶ**: 機能的比較・文言対照・構造比較・規制強度比較などから選びます。機能的比較なら条文の働きで対応させるので、比較対象にする法域同士で構成が違う場合にも比べられます。
- **どの法分野でも同じ手順**: 対応する条文は、分野ごとの辞書ではなく、意味の類似(埋め込み)か、モデルが条文を読んだ判定で探します。環境法でも労働法でも、ほかの分野でも同じ手順で動きます。
- **簡体字と日本の字体の違いを吸収**: 世の中、漢字の違いが分からないAIだらけ、ほんと嫌になってしまいます。このスキルでは漢字体の違いにも対応可能です(現時点では、日本で使われる漢字と簡体字)。例えば「环境」と「環境」を同じ語として照合します。条文の訳には「参考訳(非公式)」と明記します。
- **追加のインストールは不要**: Python 3.10 以上があれば動きます。埋め込みによる対応関係の探索も入れてありますが、重たいので任意です。

## クイックスタート

### Claude Web版・デスクトップ版

> [!TIP]
> コーディングエージェントを使ったことがない方は、[はじめての方へ](#はじめての方へ)で、手元のパソコンに Claude Code などを入れてこのスキルを使うまでを順に説明しています。Web版でも使えますが、対応条文探しに使う埋め込みモデルを手元で動かせるので、速く、トークンの消費も少なく済みます。

1. [Releases](https://github.com/yamagiraffe/jp-cn-comparative-law-skill/releases) から `jp-cn-comparative-law.plugin` をダウンロードする。
2. claude.ai の左の一覧から「プラグイン」を開き、右上の「追加」→「プラグインをアップロード」で、そのファイルを選んで「アップロード」を押す。
3. 設定の「機能」でコード実行を有効にし、ネットワークの許可リスト(追加の許可ドメイン)に次を加える。
   - `laws.e-gov.go.jp`(日本の法令)
   - `flk.npc.gov.cn`、`flkoss.obs-bj2.cucloud.cn`(中国の法令)
   - 埋め込みを使うときだけ: `huggingface.co`、`us.aws.cdn.hf.co`、`pypi.org`、`files.pythonhosted.org`
4. 頼む:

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

Codex は既定のサンドボックスで外部通信を止めています。法令を取得するには、`~/.codex/config.toml` の `[sandbox_workspace_write]` に `network_access = true` を書きます。

### Gemini CLI

```sh
gemini extensions install https://github.com/yamagiraffe/jp-cn-comparative-law-skill
```

### Cursor・GitHub Copilot・その他のエージェント

[Agent Skills](https://agentskills.io)(SKILL.md)に対応したエージェントなら、[skills CLI](https://github.com/vercel-labs/skills) で3つのスキルを入れられます。

```sh
npx skills add yamagiraffe/jp-cn-comparative-law-skill --skill '*' -g          # 入れる先のエージェントを対話で選ぶ
npx skills add yamagiraffe/jp-cn-comparative-law-skill --skill '*' -g -a cursor # エージェントを指定する
```

`-g` を外すと、今のプロジェクトだけに入ります。Cursor では、このリポジトリをプラグインとして読み込むこともできます(直下の `plugin.json` が Agent Plugins の標準形式です)。

エージェントがコマンドをサンドボックスで実行する場合は、[必要なもの](#必要なもの)に挙げたドメインへの外部通信を許可してください。

### こんな頼み方ができます

- 「日本の○○法と中国の△△法を比べて」
- 「日中で□□の規制はどう違う?」(法令名を挙げなくても、対応する法令を探します)
- 「環境基本法第10条に当たる中国の条文は?」
- 「中国の环境保护法はまだ有効?」

## はじめての方へ

普段は Web版の Claude や ChatGPT でチャットしていて、ターミナルやコーディングエージェントは使ったことがない方向けに、手元のパソコンでこのスキルを使えるようにするまでを順に説明します。

### なぜ手元のパソコンなのか

このスキルは、対応する条文を探すときに、条文の意味の近さを測る**埋め込みモデル**(学習済みのAIモデル)を手元で動かすのが最も安く速い方法です。Web版の Claude でもスキル自体は使えますが([クイックスタート](#claude-web版デスクトップ版))、コード実行の環境が会話ごとに用意し直されるため、埋め込みモデルを使うには毎回インストールとダウンロードが必要になり、たいていは次に説明する「モデルが条文を読む方式」になってトークンを多く使います。

そこで、手元のパソコンに**コーディングエージェント**(Claude Code や Codex など、パソコン上でコマンドを実行しながら作業してくれるAI)を入れ、そこにこのスキルと埋め込みモデルを入れて使うことを勧めます。一度準備すれば、あとはチャットと同じように日本語で頼むだけです。

なお、埋め込みは安く速い代わりに、出てくる候補はモデルが条文を読む方式より粗めです([詳しい使い方](#詳しい使い方)の表)。どちらの方式でも、対応関係はエージェントが条文を読んで決めます。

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

### 1. 必要なもの

- **パソコン**: macOS 13 以降、Windows 10(1809 以降)または 11、Linux(Ubuntu 20.04 以降など)。メモリ 4GB 以上。埋め込みを使うなら、ライブラリとモデルのための空き容量が要ります。モデルの大きさは選ぶモデルによって約 0.2〜2.2GB で、既定のモデルは今後変わることがあるので、余裕をみて 3GB ほど空けておくと安心です。
- **インターネット接続**: 法令は e-Gov法令API(`laws.e-gov.go.jp`)と国家法律法规数据库(`flk.npc.gov.cn`、`flkoss.obs-bj2.cucloud.cn`)から取得します。埋め込みモデルは初回だけ Hugging Face(`huggingface.co` など)から取得します(最大 2GB 程度のダウンロードになります)。大学や会社のネットワークでこれらへの接続が制限されている場合は、管理者に確認してください。
- **有料のAIサービスのアカウント**(どちらか一つ):
  - Claude Code: Claude の Pro・Max・Team・Enterprise プラン、または Anthropic Console のアカウント。無料プランでは使えません。
  - Codex: ChatGPT の Plus・Pro・Business・Edu・Enterprise プラン。
- **Python 3.10 以上**(手順3で入れます)。

### 2. ターミナルを開く

ターミナルは、文字でコマンドを打ってパソコンを操作する画面です。この先は、READMEに書かれたコマンドをコピーしてターミナルに貼り付け、Enter キーを押す、という操作の繰り返しです。

- **macOS**: Finder の「アプリケーション」→「ユーティリティ」→「ターミナル」を開く(Spotlight で「ターミナル」と検索しても開けます)。
- **Windows**: スタートメニューで「PowerShell」と検索し、「Windows PowerShell」を開く。

コマンドの実行が終わると、次のコマンドを打てる状態(行の先頭に `%`、`$`、`>` などが出る)に戻ります。

### 3. Python を入れる

このスキルのスクリプトは Python で動きます。まず、入っているかを確かめます。

```sh
python3 --version      # macOS・Linux
py --version           # Windows
```

`Python 3.10` 以上(例: `Python 3.12.7`)と表示されれば、次の手順へ進んでください。エラーが出る、または 3.9 以下なら、[python.org](https://www.python.org/downloads/) からインストーラをダウンロードして実行します。版は 3.12 か 3.13 を勧めます(出たばかりの最新版には、埋め込み用のライブラリがまだ対応していないことがあります)。

- **macOS**: `python3 --version` を実行したときに「デベロッパツールをインストールしますか」という画面が出たら、キャンセルして構いません(そこで入る Python は 3.9 で、足りません)。python.org のインストーラの指示どおりに進め、**終わったら「アプリケーション」→「Python 3.x」フォルダの「Install Certificates.command」をダブルクリックします**(これをしないと、法令の取得が証明書のエラーで失敗します)。ターミナルを一度閉じて開き直し、もう一度 `python3 --version` で確かめます。
- **Windows**: インストーラの最初の画面で **「Add python.exe to PATH」にチェックを入れてから**「Install Now」を押します。入れたら PowerShell を開き直し、`py --version` で確かめます。Windows では、このREADMEの `python3` を `py` に読み替えてください。エージェントが `python3` を見つけられずに止まったときは、「Windows なので python3 の代わりに py を使って」と伝えます。

### 4. コーディングエージェントを入れてサインインする

Claude Code か Codex のどちらかを入れます。迷ったら、普段使っているAIサービスのほうを選んでください(比較を最後まで通して確かめたのは Claude だけです)。

#### Claude Code の場合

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

#### Codex の場合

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

### 5. スキルを入れる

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

ほかのエージェントの場合は[クイックスタート](#クイックスタート)を参照してください。

### 6. 埋め込みモデルを準備する(任意、推奨)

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

**準備しなかった場合、または使えなかった場合**も、比較はできます。エージェントはモデルに条文を読ませて対応候補を選びます。Claude Code のようにサブエージェントを使える環境では軽量モデルのサブエージェントが、使えない環境ではエージェント自身が判定します。この方式は候補の精度が高いこともありますが、トークン(AIサービスの利用量)を多く使います。そのため、始める前に推定トークン数を示して了承を求めます(サブエージェントを使える環境では、サブエージェントに任せる場合とエージェント自身が読む場合の両方を示して選んでもらいます)。詳しくは[詳しい使い方](#詳しい使い方)の「対応候補の探し方」(折りたたみ)を参照してください。

### 7. 動作を確かめる

エージェントを起動して、まず軽い質問から試します。

> 中国の环境保护法はまだ有効?

国家法律法规数据库から法令の状態を取得し、生态环境法典の施行により廃止されたことなどを答えれば、中国側の取得は動いています。次に、比較を頼みます。

> 日本の環境基本法と中国の生态环境法典の総則を比べて

エージェントは法令を取得し、比較方法を選び、対応する条文を探し、原文と照合してから報告をまとめます。途中で何度かコマンドの実行の許可を求められるので、内容を確かめて許可してください。法令の大きさによって数分から数十分かかります。報告(Markdown ファイル)は作業用のフォルダに保存されます。英語や中国語で頼めば、その言語で答え、報告を書きます。

### 困ったとき

- **`python3`(`py`)が見つからない**: Python を入れたあとにターミナルを開き直したか確かめてください。Windows では、インストール時に「Add python.exe to PATH」にチェックを入れたかを確かめ、入れていなければインストールし直します。
- **`claude` や `codex` が見つからない**: ターミナルを開き直してください。Claude Code は `claude doctor` で設定を診断できます。
- **`CERTIFICATE_VERIFY_FAILED` と出て法令の取得に失敗する(macOS)**: python.org の Python を入れたあとの「Install Certificates.command」を実行していません。手順3を参照してください。
- **法令の取得に失敗する**: ネットワークの制限が考えられます。手順1のドメインに接続できるかを確かめてください。スキルは公式データベースに届かないとき、Web検索で代わりの情報を探さずに止まります。
- **何をすればよいか分からない**: エージェントにそのまま聞いてください(例: 「jcl をインストールしたけど、次に何をすればいい?」)。エラーの表示を貼り付けて聞くのも有効です。

## 出力例

[`skills/jcl-compare/examples/kihon_x_code/report.md`](skills/jcl-compare/examples/kihon_x_code/report.md) より(環境基本法 × 生态环境法典、総則):

| # | 観点 | 日本 | 中国 | 関係 | 主な差異 | 確認 |
|---|---|---|---|---|---|---|
| P03 | 地理的適用範囲(域外適用) | — | 第三条 | 中国のみ | 域外適用の明文規定は中国のみ。 | ✓ |
| P05 | 国際協調 | 第五条 | 第十四条 | ほぼ同等 | 中国は条約上の義務の履行と、国際ルールの研究・制定への積極的参加を明記する。 | ✓ |
| P07 | 地方政府の責務 | 第七条 | 第八条 | 一部対応 | 中国は地方政府に区域の環境の質そのものへの責任を課し、日本は施策の策定・実施の責務にとどまる。 | 要確認 |
| P10 | 環境の日/全国生態日 | 第十条 | 第十五条 | ほぼ同等 | 環境に関する記念日を法律で定め、啓発活動を行う点は共通(日付は異なる)。 | ✓ |

報告には、対象法令の版・施行日・取得日時・出典URL、選んだ比較アプローチとその限界、各対応の原文引用と確信度が入ります。

## スキル一覧

| スキル | 役割 | データ源 |
|---|---|---|
| [`jcl-jp`](skills/jcl-jp/) | 日本の法令の検索・取得・条文抽出 | [e-Gov法令API v2](https://laws.e-gov.go.jp/apitop/) |
| [`jcl-cn`](skills/jcl-cn/) | 中国の法令の検索・取得・条文抽出 | [国家法律法规数据库](https://flk.npc.gov.cn/) |
| [`jcl-compare`](skills/jcl-compare/) | 正規化・条文対応付け・差異検証・報告 | 上の2つの出力 |

`jcl-jp` は [HighBridgeDragon/jp-law-skill](https://github.com/HighBridgeDragon/jp-law-skill)(MIT License)をフォークしたものです。

## 詳しい使い方

### 必要なもの

- Python 3.10 以上。取得・正規化・対応候補・検証・報告のスクリプトは標準ライブラリだけで動きます。
- 取得時に、e-Gov法令API(`laws.e-gov.go.jp`)と国家法律法规数据库(`flk.npc.gov.cn`、`flkoss.obs-bj2.cucloud.cn`)への接続が必要です。

<details>
<summary><b>対応候補の探し方: 埋め込み(任意、推奨)とモデルによる判定</b></summary>

<br>

`jcl-compare` は、多言語の文埋め込みで条文どうしの意味の近さを測り、対応候補の並べ替えに使えます。正解表での評価では、上位10件に正解が入る割合が 0.86〜0.91(環境法)、0.88(労働法)でした([`evaluation.md`](skills/jcl-compare/references/evaluation.md))。使わなくても他の機能はすべて動きます。

比較を始めるとき、エージェントは `python3 scripts/embed.py --check` で埋め込みがすぐ使えるか(ライブラリとモデルが手元にあるか)を数秒で確かめます。使えなければ、インストールやモデルの取得はせず、モデルに条文を読ませて対応候補を選ばせます。サブエージェントが使える環境(Claude Code など)では Haiku のような軽量モデルのサブエージェントに、使えない環境(claude.ai など)ではエージェント自身が、章で絞った条文の束ごとに判定します(`bundle.py`)。トークンを多く使うので、始める前に推定トークン数を示して了承を求めます。分野ごとの辞書は使わないので、どの法分野でも同じ手順で動きます。埋め込みを使うよう頼めば、必要な準備を説明して了承を求めます。

この2つは別の系統として進みます。埋め込み(系統A)では、トークンがかからないので日本の全条と中国の全条を比べます。法令・章の対応表(map)で絞らないので、map から外れた章の正解を取りこぼしません。モデルが条文を読む場合(系統B)は、トークンを節約するため、先に map で中国側を絞ります。map は章の名前から作るので、`bundle.py make` が map から外れた中国の編・章を警告し、`bundle.py rescue` が確信度の低い条だけを map の外の条(冒頭だけ)と照らして拾い直します。その費用も最初にまとめて示します。

| 方式 | 使う場面 | 最上位が正解(労働法) | 上位3件に正解(労働法) | 費用の目安 |
|---|---|---|---|---|
| A. 埋め込み(全条を比較) | ライブラリとモデルが手元にある | 0.44 | 0.56 | ほぼ0(モデルを呼ばない) |
| B. 軽量サブエージェント(map で絞る) | Claude Code など | 0.81 | 1.00 | サブエージェント1体あたり約5.5万トークンの固定分 + 条文の量 |
| B. エージェント自身(map で絞る) | claude.ai など | 未測定(サブエージェントと同じ束を判定) | 未測定 | 条文の量だけ(小さな法令どうしならサブエージェントより少ない) |

数値は労働契約法×劳动合同法の仮の正解表での結果です。どの方式でも出てくるのは候補だけで、対応関係はエージェントが条文を読んで決め、報告の「限界」にどの方式で候補を出したかを書きます。

1. ライブラリを入れる(どちらか一方。fastembed は PyTorch 不要で軽い)。

   ```sh
   pip install fastembed
   # または pip install sentence-transformers
   ```

2. 初回の実行時に、Hugging Face からモデルを取得します(既定は汎用の多言語モデル `intfloat/multilingual-e5-large`、約2.2GB、MIT)。2回目以降はローカルのキャッシュ(`~/.cache/huggingface` など)を使います。
   通信を制限している環境では、`huggingface.co` と、ファイル配信用の `us.aws.cdn.hf.co` を許可してください(配信の仕組みによっては `cdn-lfs.hf.co`、`cas-bridge.xethub.hf.co` も使います)。

3. 比較する両法令の埋め込みを作り、`align.py` に渡します。

   ```sh
   cd skills/jcl-compare
   python3 scripts/embed.py work/jp.json work/cn.json --out-dir work/emb
   python3 scripts/align.py work/jp.json work/cn.json --chapter-cn 总则 \
       --embeddings work/emb/jp.*.emb.json work/emb/cn.*.emb.json -o work/cand.json --md work/cand.md
   ```

   埋め込みは法令ごとに `*.emb.json` にキャッシュされ(git の管理対象外)、法令が改正されたら変わった条だけを作り直します。軽くしたいときは `--model sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`(約0.22GB、上位10件の候補に正解が入る割合はやや下がる)を指定します(日中で同じモデルを使うこと)。

</details>

### 既知の制限

- まだ確かめていないこと: 比較の途中経過の表示が claude.ai で出るか。fastembed で取得済みのモデルを `embed.py --check` が見分けることは、Linux(fastembed 0.9.1)で確かめました。macOS と Windows ではまだ確かめていません。
- 国家法律法规数据库(flk.npc.gov.cn)の API は公開仕様がなく、予告なく変わることがあります。中国法の取得に失敗したら、まず jcl-cn を確認してください。
- インストールは Claude Code・Codex・Gemini CLI で確かめました(プラグインが読み込まれ、3つのスキルが見つかる)。Cursor と GitHub Copilot はまだ確かめておらず、比較を最後まで通したのは Claude だけです。
- 主に環境法(環境基本法×生态环境法典)で試しています。労働法(労働契約法×劳动合同法)は対応候補の精度だけを測りました。正解表はどれもエージェントが作った仮のもので、専門家のレビュー前です。
- 各国で複数の法令をまとめて比べられます(法令群、`jcl-comparison/0.2`)。比べる法令は利用者が指定し、エージェントは引用されている法令や法令一覧から漏れを確かめて知らせるだけで、自分の判断では加えません。「規定なし」の裏付け検索は、その国の法令群のすべての法令で行います。群の外の法律は公式データベースの全文検索で確かめ、語が見つかれば報告に「主張は法令群の範囲に限る」と書き添えます(中国の全文検索は語の一部でも当たるため、手がかりとして扱います)。施行令などの下位法令は、現時点では法令群に入れません。
- モデルに条文を読ませる方式(2・3)は、「対応する条文がない」とはほとんど答えません。対応なしの判断は、エージェントが条文を読んで確かめます。

## 開発者向け

### 構成

取得スキルはどちらも共通フォーマット `jcl-law/0.1`(1法令=1 JSONファイル)を出力し、比較スキルがそれを読み込みます。仕様: [`jcl-law-0.1.md`](skills/jcl-compare/references/jcl-law-0.1.md)

```
skills/
  jcl-jp/          SKILL.md, scripts/, LICENSE(フォーク元のMIT表記)
  jcl-cn/          SKILL.md, scripts/
  jcl-compare/     SKILL.md, scripts/, references/(共通スキーマ・手順・方法論・評価), examples/, tests/
tests/
  fixtures/env-law/{jp,cn}/   テスト用の取得済みデータ(環境法)
  fixtures/labor/{jp,cn}/     テスト用の取得済みデータ(労働法)
plugin.json                     Agent Plugins のマニフェスト(Codex・Cursor)
gemini-extension.json           Gemini CLI 拡張機能のマニフェスト
.claude-plugin/                 plugin.json(Claude)、marketplace.json(Claude Code・Codex)
tools/build_trial_zip.py        GitHub を使わない人に配る試用zipの作成
trial/                          試用zipに入れるエージェント向けの導入手順(INSTALL.md)、配布用の手順書
```

### テストデータについて

主なテストケースは環境法です。中国では2026-08-15施行の《中华人民共和国生态环境法典》により环境保护法などが廃止されているため、日本の環境基本法などとは法典側の条文を対応付けます。環境法の事情にスキルが引っ張られていないか確かめるため、労働法(労働契約法×劳动合同法)の組も入れています。

<details>
<summary><b>プラグインパッケージの作り直し</b></summary>

<br>

リポジトリのルートで実行します。

```sh
python3 - <<'EOF'
# macOS の zip コマンドはファイル名の UTF-8 フラグを付けず、日本語・中国語のファイル名があると claude.ai がアップロードを拒否する。
# Python の zipfile は非ASCIIのファイル名にフラグを付けるので、こちらで作る。
# 各スキルはフォルダ内で完結させる。テスト用のデータ(tests/)、依頼文テスト(evals/)、マーケットプレイスの定義は入れない。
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
<summary><b>試用zipの作成(GitHub を使わない人への配布)</b></summary>

<br>

```sh
python3 tools/build_trial_zip.py      # -> out/jcl-trial-<version>.zip
```

zip の中は `jcl-plugin/` フォルダ1つで、エージェント向けの導入手順 `INSTALL.md`([`trial/INSTALL.md`](trial/INSTALL.md))と、このフォルダ自身を指すローカルの marketplace が入ります。受け取った人が Claude Code などに「このzipを入れて」と頼むと、エージェントが `~/jcl-plugin` に展開してプラグインとして登録し、埋め込みモデルを準備するか尋ねます。配る手順書(A4 1枚、日英中)の原稿は [`trial/`](trial/) の `handout.*.html` で、ブラウザで開いてPDFに印刷できます。Claude Code での導入は確かめました。Codex はまだ確かめていません。

</details>

<details>
<summary><b>テスト</b></summary>

<br>

```sh
python3 -m unittest skills/jcl-compare/tests/test_jcl_compare.py
```

テストはすべてオフラインで動きます。埋め込みのテストは合成したベクトルを使うので、モデルの取得や fastembed は不要です。

依頼文テスト(`evals/`)は、Claude Code でスキルを最初から最後まで動かします。モデルを呼ぶので費用がかかり、15分ほどかかります。埋め込みのケースは、fastembed と sentence-transformers が入っていない環境を前提にしています。

```sh
claude plugin eval . --runs 1 --scaffold --allow-tools Bash Write Edit
```

</details>

## ライセンス

作者: 山田浩成(Kosei Yamada, [@yamagiraffe](https://github.com/yamagiraffe))。このリポジトリ全体は [GNU General Public License v3.0](LICENSE) です。

`skills/jcl-jp/` は [HighBridgeDragon/jp-law-skill](https://github.com/HighBridgeDragon/jp-law-skill)(MIT License)をフォークしたもので、元の著作権表示とMITライセンス文を同ディレクトリの `LICENSE` に残しています(MITのコードはGPLv3のプロジェクトに含められます)。詳しくは [`NOTICE.md`](NOTICE.md) を参照してください。

> [!NOTE]
> このツールの出力は法的アドバイスではありません。条文の訳は参考訳(非公式)です。重要な判断には、必ず原文と専門家の確認をとってください。
