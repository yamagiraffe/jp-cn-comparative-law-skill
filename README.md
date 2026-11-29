# jp-cn-comparative-law-skill

日本と中国の法令を、それぞれの公式データベースから最新版で取得し、条文単位で比較するためのAIエージェント向けスキル集です。

| スキル | 役割 | データ源 |
|---|---|---|
| [`skills/jp-egov-law/`](skills/jp-egov-law/) | 日本の法令の検索・取得・条文抽出 | e-Gov法令API v2 |
| [`skills/cn-flk-law/`](skills/cn-flk-law/) | 中国の法令の検索・取得・条文抽出 | 国家法律法规数据库 (flk.npc.gov.cn) |
| [`skills/jcl-compare/`](skills/jcl-compare/) | 正規化・条文対応付け・差異検証・報告 | 上の2つの出力 |

取得スキルはどちらも共通フォーマット `jcl-law/0.1`(1法令=1 JSONファイル)を出力し、比較スキルがそれを読み込みます。仕様は [`skills/jcl-compare/references/jcl-law-0.1.md`](skills/jcl-compare/references/jcl-law-0.1.md) にあります。

## ディレクトリ構成

```
skills/
  jp-egov-law/     SKILL.md, scripts/, LICENSE(フォーク元のMIT表記)
  cn-flk-law/      SKILL.md, scripts/
  jcl-compare/     SKILL.md, scripts/, references/(共通スキーマ・手順・方法論・評価), examples/, tests/
tests/
  fixtures/env-law/jp/   テスト用の取得済みデータ(環境法・日本)
  fixtures/env-law/cn/   テスト用の取得済みデータ(環境法・中国)
```

## 使い方(Claude Web版・デスクトップ版)

3つのスキルをまとめたプラグイン `jp-cn-comparative-law.plugin` を配布しています。

1. claude.ai の左の一覧から「プラグイン」を開き、右上の「追加」→「プラグインをアップロード」で `jp-cn-comparative-law.plugin` を選んで「アップロード」を押す。
2. 設定の「機能」でコード実行を有効にし、ネットワークの許可リスト(追加の許可ドメイン)に次を加える。
   - `laws.e-gov.go.jp`(日本の法令)
   - `flk.npc.gov.cn`、`flkoss.obs-bj2.cucloud.cn`(中国の法令)
   - 埋め込みを使うときだけ: `huggingface.co`、`us.aws.cdn.hf.co`、`pypi.org`、`files.pythonhosted.org`
3. 「日本の環境基本法と中国の生态环境法典の総則を比べて」のように頼む。

パッケージの作り直し(リポジトリのルートで):

```sh
python3 - <<'EOF'
# macOS の zip コマンドはファイル名の UTF-8 フラグを付けず、日本語・中国語のファイル名があると claude.ai がアップロードを拒否する。
# Python の zipfile は非ASCIIのファイル名にフラグを付けるので、こちらで作る。
# 各スキルはフォルダ内で完結させる。テスト用のデータ(tests/)と依頼文テスト(evals/)は入れない。
import fnmatch, os, zipfile
src = ['.claude-plugin', 'skills', 'README.md', 'LICENSE', 'NOTICE.md']
exclude = ['*/tests/*', '*/evals/*', '*__pycache__*', '*.DS_Store', '*.emb.json']
with zipfile.ZipFile('jp-cn-comparative-law.plugin', 'w', zipfile.ZIP_DEFLATED) as z:
    for s in src:
        paths = [s] if os.path.isfile(s) else [os.path.join(d, f) for d, _, fs in os.walk(s) for f in fs]
        for p in sorted(paths):
            if not any(fnmatch.fnmatch(p, e) for e in exclude):
                z.write(p)
EOF
```

## 使い方(Claude Code)

`skills/` 以下の各ディレクトリを `~/.claude/skills/`(またはプロジェクトの `.claude/skills/`)にコピーかシンボリックリンクすると、Claude Code からスキルとして使えます。

```sh
ln -s "$PWD/skills/jp-egov-law" ~/.claude/skills/jp-egov-law
ln -s "$PWD/skills/cn-flk-law"  ~/.claude/skills/cn-flk-law
ln -s "$PWD/skills/jcl-compare" ~/.claude/skills/jcl-compare
```

### 必要なもの

- Python 3.10 以上。取得・正規化・対応候補・検証・報告のスクリプトは標準ライブラリだけで動きます。
- 取得時に、e-Gov法令API(`laws.e-gov.go.jp`)と国家法律法规数据库(`flk.npc.gov.cn`、`flkoss.obs-bj2.cucloud.cn`)への接続が必要です。

### 埋め込みによる意味の類似(任意、推奨)

`jcl-compare` は、多言語の文埋め込みで条文どうしの意味の近さを測り、対応候補の並べ替えに使えます。正解表での評価では、最上位の候補が正解である割合が 0.24〜0.37 から 0.55〜0.69 に上がりました([`evaluation.md`](skills/jcl-compare/references/evaluation.md))。使わなくても他の機能はすべて動きます。

比較を始めるとき、Claude は `python3 scripts/embed.py --check` で埋め込みがすぐ使えるか(ライブラリとモデルが手元にあるか)を数秒で確かめます。使えなければ、インストールやモデルの取得はせず、埋め込みなし(コサインのみ)で進めて、その旨を伝えます。クラウド環境でモデルの取得に時間がかかる場合や、通信が許可されていない場合も、待たずに比較できます。埋め込みを使うよう頼めば、必要な準備を説明して了承を求めます。

1. ライブラリを入れる(どちらか一方。fastembed は PyTorch 不要で軽い)。

   ```sh
   pip install fastembed
   # または pip install sentence-transformers
   ```

2. 初回の実行時に、Hugging Face からモデルを取得します(既定は `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`、約0.22GB、Apache-2.0)。2回目以降はローカルのキャッシュ(`~/.cache/huggingface` など)を使います。
   通信を制限している環境では、`huggingface.co` と、ファイル配信用の `us.aws.cdn.hf.co` を許可してください(配信の仕組みによっては `cdn-lfs.hf.co`、`cas-bridge.xethub.hf.co` も使います)。Claude Code のクラウド環境では、環境設定のネットワーク許可リストに追加します。

3. 比較する両法令の埋め込みを作り、`align.py` に渡します。

   ```sh
   cd skills/jcl-compare
   python3 scripts/embed.py work/jp.json work/cn.json --out-dir work/emb
   python3 scripts/align.py work/jp.json work/cn.json --chapter-cn 总则 \
       --embeddings work/emb/jp.*.emb.json work/emb/cn.*.emb.json -o work/cand.json --md work/cand.md
   ```

   埋め込みは法令ごとに `*.emb.json` にキャッシュされ(git の管理対象外)、法令が改正されたら変わった条だけを作り直します。精度を上げたいときは `--model intfloat/multilingual-e5-large`(約2.2GB)を指定します(日中で同じモデルを使うこと)。

### テスト

```sh
python3 -m unittest skills/jcl-compare/tests/test_jcl_compare.py
```

埋め込みのテストは合成したベクトルを使うので、モデルの取得や fastembed は不要です。

## テストケース

環境法を対象にしています。中国では2026-08-15施行の《中华人民共和国生态环境法典》により环境保护法などが廃止されているため、日本の環境基本法などとは法典側の条文を対応付けます。

## ライセンス

このリポジトリ全体は GNU General Public License v3.0 です(ルートの [`LICENSE`](LICENSE))。

`skills/jp-egov-law/` は [HighBridgeDragon/jp-law-skill](https://github.com/HighBridgeDragon/jp-law-skill)(MIT License)をフォークしたもので、元の著作権表示とMITライセンス文を同ディレクトリの `LICENSE` に残しています(MITのコードはGPLv3のプロジェクトに含められます)。詳しくは [`NOTICE.md`](NOTICE.md) を参照してください。
