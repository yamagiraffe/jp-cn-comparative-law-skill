# jp-cn-comparative-law-skill

日本と中国の法令を、それぞれの公式データベースから最新版で取得し、条文単位で比較するためのAIエージェント向けスキル集です。

| スキル | 役割 | データ源 |
|---|---|---|
| [`skills/jp-egov-law/`](skills/jp-egov-law/) | 日本の法令の検索・取得・条文抽出 | e-Gov法令API v2 |
| [`skills/cn-flk-law/`](skills/cn-flk-law/) | 中国の法令の検索・取得・条文抽出 | 国家法律法规数据库 (flk.npc.gov.cn) |
| [`skills/jcl-compare/`](skills/jcl-compare/) | 正規化・条文対応付け・差異検証・報告 | 上の2つの出力 |

取得スキルはどちらも共通フォーマット `jcl-law/0.1`(1法令=1 JSONファイル)を出力し、比較スキルがそれを読み込みます。仕様は [`docs/jcl-law-0.1.md`](docs/jcl-law-0.1.md) にあります。

## ディレクトリ構成

```
skills/
  jp-egov-law/     SKILL.md, scripts/, LICENSE(フォーク元のMIT表記)
  cn-flk-law/      SKILL.md, scripts/
  jcl-compare/     SKILL.md, scripts/
docs/              共通スキーマなどの設計文書
tests/
  fixtures/env-law/jp/   テスト用の取得済みデータ(環境法・日本)
  fixtures/env-law/cn/   テスト用の取得済みデータ(環境法・中国)
```

## 使い方(Claude Code)

`skills/` 以下の各ディレクトリを `~/.claude/skills/`(またはプロジェクトの `.claude/skills/`)にコピーかシンボリックリンクすると、Claude Code からスキルとして使えます。

```sh
ln -s "$PWD/skills/jp-egov-law" ~/.claude/skills/jp-egov-law
ln -s "$PWD/skills/cn-flk-law"  ~/.claude/skills/cn-flk-law
ln -s "$PWD/skills/jcl-compare" ~/.claude/skills/jcl-compare
```

スクリプトは Python 3.9 以上の標準ライブラリのみで動く方針です。

## テストケース

環境法を対象にしています。中国では2026-08-15施行の《中华人民共和国生态环境法典》により环境保护法などが廃止されているため、日本の環境基本法などとは法典側の条文を対応付けます。

## ライセンス

このリポジトリ全体は GNU General Public License v3.0 です(ルートの [`LICENSE`](LICENSE))。

`skills/jp-egov-law/` は [HighBridgeDragon/jp-law-skill](https://github.com/HighBridgeDragon/jp-law-skill)(MIT License)をフォークしたもので、元の著作権表示とMITライセンス文を同ディレクトリの `LICENSE` に残しています(MITのコードはGPLv3のプロジェクトに含められます)。詳しくは [`NOTICE.md`](NOTICE.md) を参照してください。
