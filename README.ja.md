<div align="center">

# jp-cn-comparative-law-skill

日本と中国の法令を公式データベースから最新版で取得し、条文単位で比較・検証するAIエージェント向けスキル集

[English](README.md) | **日本語** | [简体中文](README.zh-CN.md)

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](#必要なもの)
[![Version](https://img.shields.io/badge/version-0.8.0-green.svg)](.claude-plugin/plugin.json)
[![Agent Skills](https://img.shields.io/badge/Agent-Skills-D97757)](#クイックスタート)

[特長](#特長) · [クイックスタート](#クイックスタート) · [出力例](#出力例) · [スキル一覧](#スキル一覧) · [詳しい使い方](#詳しい使い方) · [開発者向け](#開発者向け) · [ライセンス](#ライセンス)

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

| 方式 | 使う場面 | 最上位が正解(労働法) | 上位3件に正解(労働法) | 費用の目安 |
|---|---|---|---|---|
| 1. 埋め込み | ライブラリとモデルが手元にある | 0.44 | 0.56 | ほぼ0(モデルを呼ばない) |
| 2. 軽量サブエージェント | Claude Code など | 0.81 | 1.00 | サブエージェント1体あたり約5.5万トークンの固定分 + 条文の量 |
| 3. エージェント自身 | claude.ai など | 未測定(2と同じ束を判定) | 未測定 | 条文の量だけ(小さな法令どうしなら2より少ない) |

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

- まだ確かめていないこと: fastembed を入れた環境で `embed.py --check` が取得済みのモデルを正しく見分けるか。比較の途中経過の表示が claude.ai で出るか。
- 国家法律法规数据库(flk.npc.gov.cn)の API は公開仕様がなく、予告なく変わることがあります。中国法の取得に失敗したら、まず jcl-cn を確認してください。
- インストールは Claude Code・Codex・Gemini CLI で確かめました(プラグインが読み込まれ、3つのスキルが見つかる)。Cursor と GitHub Copilot はまだ確かめておらず、比較を最後まで通したのは Claude だけです。
- 主に環境法(環境基本法×生态环境法典)で試しています。労働法(労働契約法×劳动合同法)は対応候補の精度だけを測りました。正解表はどれもエージェントが作った仮のもので、専門家のレビュー前です。
- 各国で複数の法令をまとめて比べられます(法令群、`jcl-comparison/0.2`)。比べる法令は利用者が指定し、エージェントは引用されている法令や法令一覧から漏れを確かめて知らせるだけで、自分の判断では加えません。「規定なし」の裏付け検索は、その国の法令群のすべての法令で行います(群の外の法令は調べません)。施行令などの下位法令は、現時点では法令群に入れません。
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
