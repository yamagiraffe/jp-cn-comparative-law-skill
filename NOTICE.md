# 第三者のソフトウェア

このリポジトリには、以下の第三者ソフトウェアに由来するコードが含まれます。各ライセンスの条件に従い、元の著作権表示とライセンス文を残しています。

| 含まれる場所 | 由来 | ライセンス |
|---|---|---|
| `skills/jcl-jp/` | [HighBridgeDragon/jp-law-skill](https://github.com/HighBridgeDragon/jp-law-skill) | MIT(`skills/jcl-jp/LICENSE`) |
| `skills/jcl-compare/references/workflow.md`(検証手順の考え方) | [Flosters/legal-research](https://github.com/Flosters/legal-research) の AI Cross-Examination Protocol | MIT(`skills/jcl-compare/LICENSE-legal-research`) |

他のプロジェクトから手順やコードを取り込んだ場合は、この表に追記し、元のライセンス文を該当ディレクトリに置いてください。

## 実行時に取得するもの(リポジトリには含まない)

| 使う場所 | 取得するもの | ライセンス |
|---|---|---|
| `skills/jcl-compare/scripts/embed.py`(既定モデル) | [intfloat/multilingual-e5-large](https://huggingface.co/intfloat/multilingual-e5-large)(Hugging Face から初回に取得) | MIT |
| 同(軽量モデル) | [sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2)(Hugging Face から初回に取得) | Apache-2.0 |
| 同(任意のモデル) | `--model` で指定したモデル | 各モデルのライセンスに従う |
