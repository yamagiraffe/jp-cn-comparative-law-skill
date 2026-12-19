<div align="center">

<img src="assets/hikaku.svg" width="96" height="96" alt="">

# Hikaku

<sub>jp-cn-comparative-law-skill ・ プラグイン名 <code>jcl</code></sub>

日本と中国の法令を公式データベースから最新版で取得し、条文単位で比較・検証するAIエージェント向けスキル集

[English](README.md) | **日本語** | [简体中文](README.zh-CN.md)

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](#必要なもの)
[![Version](https://img.shields.io/badge/version-0.11.0-green.svg)](.claude-plugin/plugin.json)
[![Agent Skills](https://img.shields.io/badge/Agent-Skills-D97757)](#クイックスタート)

[このスキルでできること](#このスキルでできること) · [クイックスタート](#クイックスタート) · [はじめての方へ](#はじめての方へ) · [出力例](#出力例) · [スキル一覧](#スキル一覧) · [詳しい使い方](#詳しい使い方) · [開発者向け](#開発者向け) · [ライセンス](#ライセンス)

</div>

Claude(Web版・デスクトップ版・Claude Code)、Codex、Gemini CLI、Cursor、GitHub Copilot など、Agent Skills に対応したエージェントで使えます。

> [!WARNING]
> **ベータ版です。** コマンド、出力形式、`jcl-law` / `jcl-comparison` の仕様は予告なく変わることがあります。不具合は [Issues](https://github.com/yamagiraffe/jp-cn-comparative-law-skill/issues) で知らせてください。

```mermaid
%%{init: {"theme": "base", "themeVariables": {"lineColor": "#397A67", "primaryTextColor": "#203A32", "edgeLabelBackground": "#F5F1E7"}}}%%
flowchart LR
    A["<b>① 取得</b><br>日中の法令を<br>公式DBから取得"]:::fetch --> B["<b>② 対応・比較</b><br>対応条文を探し<br>違いを整理"]:::match --> C["<b>③ 原文と照合</b><br>引用と根拠を<br>原文で確認"]:::check --> R["<b>比較報告</b>"]:::report
    C -. 直す .-> B
    classDef fetch fill:#F5F1E7,stroke:#397A67,color:#203A32
    classDef match fill:#DDE7DC,stroke:#397A67,color:#203A32
    classDef check fill:#FBF0D6,stroke:#C9874F,color:#203A32
    classDef report fill:#397A67,stroke:#397A67,color:#F8F5EC
```

## このスキルでできること

- **比較をプロンプト1つで**: 「日本の○○法と中国の△△法を比べて」と言えば、法令の取得から条文の対応づけ、比較レポートの執筆までエージェントが実行。法令を手作業で集めてアップロードしたり、細かな指示を出さなくてよくなります。
- **日本・中国の最新法令データを自動取得**: 法令は [e-Gov法令API v2](https://laws.e-gov.go.jp/apitop/) と[国家法律法规数据库](https://flk.npc.gov.cn/)から取得します。AIの記憶やWeb検索によって生じるハルシネーションを防ぎます。
- **比較方法を選べる**: 機能的比較・文言対照・構造比較・規制強度比較などを選べます。例えば、機能的比較なら、法令の構成が違っても比べられます。
- **対訳辞書がない法分野にも対応**: 漢字の重なり、意味の近さ、AIエージェントによる判読を組み合わせて条文の対応関係を探すため、対訳辞書がない分野にも対応できます。
- **引用した条文を原文と照合**: レポート生成後に取得した法令と突き合わせて検証します。AIが確信の持てない箇所には「要確認」が付きます。

## クイックスタート

### Claude Web版・デスクトップ版

> [!TIP]
> コーディングエージェントを使ったことがない方は、[はじめての方へ](#はじめての方へ)で、手元のパソコンに Claude Code などを入れてこのスキルを使うまでを順に説明しています。Web版でも使えますが、対応条文探しに使う埋め込みモデルを手元で動かせるので、速く、トークンの消費も少なく済みます。

> [!NOTE]
> **Web版では、対応条文探しに埋め込みモデルを使えないことがあります。** その場合、絞り込みなしでAIが候補となる条文を全て読んで候補を探すため、**トークンの消費量が大きくなる可能性**があります。埋め込みが使えない場合には、実行前に見積もりを示して確認するので、許容できるか判断してください。継続して使う場合は、埋め込みモデルを手元で動かせる Claude Code などの導入がおすすめです。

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

[Agent Skills](https://agentskills.io)(SKILL.md)に対応したエージェントなら、[skills CLI](https://github.com/vercel-labs/skills) で5つのスキルを入れられます。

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

> [!NOTE]
> 返答と報告は、質問に使った言語で書かれます。日本語で聞けば日本語、英語なら英語、中国語なら中国語の報告が出力されます(それ以外の言語では、報告の決まった見出しをAIが訳します)。条文は常に原文のまま引用し、報告の言語への訳には参考訳(非公式)と明記します。

## はじめての方へ

ターミナルを使ったことがなくても、4ステップで始められます。手元のパソコンなら対応条文の候補探しに埋め込みモデルを使えるので、Web版より速く、トークンもずっと少なく済みます。

1. **Python 3.10 以上を入れる。** [python.org](https://www.python.org/downloads/) からインストーラーを取得して実行します。Windows ではインストーラーの最初の画面で「Add python.exe to PATH」にチェックを入れ、macOS では終わったら「アプリケーション」→「Python 3.x」の「Install Certificates.command」をダブルクリックします。
2. **Claude Code を入れる**(Claude の有料プランが必要)。ターミナル(macOS)か PowerShell(Windows)を開き、次を貼り付けて Enter を押します。

   ```sh
   # macOS, Linux
   curl -fsSL https://claude.ai/install.sh | bash
   ```

   ```powershell
   # Windows (PowerShell)
   irm https://claude.ai/install.ps1 | iex
   ```

3. **作業フォルダを作って Claude Code を起動する。** 報告はこのフォルダに保存されます。初回はブラウザで Claude アカウントにログインします。

   ```sh
   mkdir jcl-work
   cd jcl-work
   claude
   ```

4. **スキルを追加する。** Claude Code で次の2行を入力し、`/exit` で終了してから `claude` を起動し直します。

   ```
   /plugin marketplace add yamagiraffe/jp-cn-comparative-law-skill
   /plugin install jcl@jcl
   ```

あとは「jcl で埋め込みを使えるようにして」「日本の環境基本法と中国の生态环境法典の総則を比べて」のように頼むだけです。うまくいかないときは、エラーメッセージをそのままエージェントに貼り付けて聞いてください。

OS ごとの注意点、Codex の場合、困ったときの対処は [docs/getting-started.ja.md](docs/getting-started.ja.md) にまとめています。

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
| [`jcl-fetch-jp`](skills/jcl-fetch-jp/) | 日本の法令の検索・取得・条文抽出 | [e-Gov法令API v2](https://laws.e-gov.go.jp/apitop/) |
| [`jcl-fetch-cn`](skills/jcl-fetch-cn/) | 中国の法令の検索・取得・条文抽出 | [国家法律法规数据库](https://flk.npc.gov.cn/) |
| [`jcl-compare`](skills/jcl-compare/) | 正規化・条文対応付け・差異検証・報告 | 上の2つの出力 |
| [`jcl-cite-check`](skills/jcl-cite-check/) | 文書(報告書・レジュメ・論文・スライド)で引用した条文を原文と照合 | 文書 + `jcl-fetch-jp` / `jcl-fetch-cn` で取得した原文 |
| [`jcl-cite-list`](skills/jcl-cite-list/) | 文書で引用した条文の一覧・表・参照条文(本文つき)を作る | 同上 |

`jcl-cite-check` と `jcl-cite-list` はスラッシュコマンドでも呼び出せます(Claude Code では `/jcl:jcl-cite-check 原稿.docx`、`/jcl:jcl-cite-list レジュメ.docx 参照条文`。Codex では `$jcl-cite-check`)。読める文書は `.md`・`.txt`・`.docx`・`.pptx` で、PDF はテキストに変換してから読みます。

v0.10.0 までは `jcl-fetch-jp` を `jcl-jp`、`jcl-fetch-cn` を `jcl-cn` と呼んでいました。プラグインとして入れた場合は更新すると新しい名前に置き換わります。`npx skills add` で入れた場合は旧名が残るので、削除してください。

`jcl-fetch-jp` は [HighBridgeDragon/jp-law-skill](https://github.com/HighBridgeDragon/jp-law-skill)(MIT License)をフォークしたものです。

## 詳しい使い方

### 必要なもの

- Python 3.10 以上(標準ライブラリだけで動きます)。
- 取得時に法令データベース（ `laws.e-gov.go.jp`、`flk.npc.gov.cn`、`flkoss.obs-bj2.cucloud.cn`） へのアクセスが必要です。

### 対応する条文の候補を探す仕組み

まず、比較する双方の法律について候補となる条文を絞り込み、エージェントがその候補を実際に読んで内容の比較を行います。候補の挙げ方は2通りあり、環境に応じて自動で選びます。

| 方式 | 選ばれる場面 | 候補の当たり方(労働法での評価) | 費用 |
|---|---|---|---|
| 埋め込み(条文の意味の近さを計算) | 埋め込みモデルを入れた手元のパソコン | 1位が正解: 44%、上位10件に正解: 94% | ほぼかからない |
| AIが条文を読んで選ぶ | 埋め込みを使えないとき(Web版など) | 1位が正解: 81%、上位3件に正解: 100% | トークンを多く使う |

埋め込みは1位の正解率こそ低いものの上位の候補を絞り込めているため、エージェントが使うトークン消費を抑えるためのフィルターとして採用しています。なお、この数値は仮の正解表での結果です。詳しくは [`evaluation.md`](skills/jcl-compare/references/evaluation.md)。

### 既知の制約・問題

#### 方法論上の制約・問題

- **漢字の一致度を評価する方法**: 漢字の字体（簡体字と日本の漢字体）を合わせてから照合しています。この方法は日本語と中国語で「同じ漢字が同じ意味を持つ」ことを前提としていますが、実際には異形同義語や同形異義語が存在します。現在は、漢字の一致度に加えて、埋め込みを用いることで対処していますが、日中法令用語の対訳辞書を導入できないか検討しています。
- **比較の方法をどう与えるか**: 比較法学における主要なアプローチの考え方をプロンプトの一部として与えているのみで、詳細な比較の手順を設計したり、特定のツールの利用を強制しているわけではありません。参考文献: 五十嵐清 『比較法ハンドブック』 (勁草書房, 2015)、滝沢正 『比較法』 (三省堂, 2009)。スキルには文献の文章ではなく、文献を参考に決めた規則と該当頁だけを書いています([`methodology.md`](skills/jcl-compare/references/methodology.md))。
- **汎用の埋め込みモデルの利用**: 日本語・中国語の法律分野に特化した既存のモデルがないため、現時点では多言語対応の汎用モデルを使っています。汎用の埋め込みモデルを用いることがタスクの結果にどう影響するかは未検証ですが、法律の分野で用いられる言語には、日常の言語とは大きく異なる用語や表現が多いため、より適切な埋め込みモデルの選択を検討しています。

#### 検証の範囲

- テスト条件の制約: モデルは Claude(Opus 5.5)、対象は主に日中の環境法です(労働法は対応候補の精度のみ)。
- 正解表(環境法3件・労働法1件)はエージェントが作った仮のもので、まだレビューを経ていません。正解データの作成などでスキルの評価に協力してくれる方を募集しています。
- Cursor・GitHub Copilot でのインストールは未確認です。

#### 取得できる法令

| | 取得できる | 取得できない |
|---|---|---|
| 日本([e-Gov](https://laws.e-gov.go.jp/)収録分) | 憲法・法律・政令・勅令・府省令・規則 | 告示・通達・ガイドライン・条例・条約 |
| 中国([国家法律法规数据库](https://flk.npc.gov.cn/)収録分) | 憲法・法律・行政法規・監察法規・地方性法規(自治条例・単行条例・経済特区法規を含む)・司法解釈 | 部門規章・地方政府規章・規範性文件・標準・条約 |

どちらの国でも、次の点に注意してください。

- 「第X条」の構造がない文書(中国の法律解釈など)は取得に失敗します。
- 中国の法令は公式の DOCX から読むため、表・図・附件は取り込まれません。
- 中国の国家法律法規データベース（flk.npc.gov.cn） の API は非公開仕様で、予告なく変わることがあります。中国国外からの接続が遮断されることもあります。

#### 比較の範囲

- 各国で複数の法令をまとめて比べられます。漏れていそうな法令は知らせますが、自動では加えません。
- 下位法令(施行令・省令・行政法規など)は取得できても、比較対象にはまだ入れられません。判例・運用も対象外です。

#### 埋め込みモデルのダウンロード・処理にかかる時間

- 初回に埋め込みモデル(約2.2GB)をダウンロードします。
- 埋め込みでの類似度評価にかかる時間は、コンピューターの性能や対象となる法令・条文の数に依存します。
- 例: 生态环境法典(1,242条)のような大きな法令では作成に10分前後かかります(4コアCPUの目安。2回目からはキャッシュを使用)。

## 開発者向け

構成・テスト・パッケージの作り方は [CONTRIBUTING.md](.github/CONTRIBUTING.md)(英語)を参照してください。

## ライセンス

作者: [@yamagiraffe](https://github.com/yamagiraffe)。このリポジトリ全体は [GNU General Public License v3.0](LICENSE) です。

`skills/jcl-fetch-jp/` は [HighBridgeDragon/jp-law-skill](https://github.com/HighBridgeDragon/jp-law-skill)(MIT License)をフォークしたもので、元の著作権表示とMITライセンス文を同ディレクトリの `LICENSE` に残しています(MITのコードはGPLv3のプロジェクトに含められます)。詳しくは [`NOTICE.md`](NOTICE.md) を参照してください。

> [!NOTE]
> このツールの出力は法的アドバイスではありません。条文の訳は参考訳(非公式)です。重要な判断には、必ず原文と専門家の確認をとってください。
