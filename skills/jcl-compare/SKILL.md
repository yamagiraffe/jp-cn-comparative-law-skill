---
name: jcl-compare
description: 日本と中国の法令を条文レベルで比較する。jp-egov-law / cn-flk-law で取得した jcl-law/0.1 形式の法令を正規化し、機能に基づいて条文の対応関係を見つけ、差異を原文引用つきで整理し、引用の原文照合と「規定なし」の裏付け検索で機械的に検証してから、日本語の比較報告を作る。「日本の○○法と中国の△△法を比べて」「日中で□□の規制はどう違う?」のような依頼で使う。
---

# 日中法令比較 (jcl-compare)

取得スキルの後段。**取得 → 正規化 → 対応付け → 差異の整理 → 検証 → 報告** の順に進める。各段の詳細は `references/workflow.md` にある。最初に一度読むこと。

## 前提

- 入力は 1法令=1ファイルの jcl-law/0.1 JSON(仕様: リポジトリの `docs/jcl-law-0.1.md`)。
  - 日本: `skills/jp-egov-law/scripts/fetch_articles.py` の出力
  - 中国: `skills/cn-flk-law/scripts/flk.py` の出力
  - e-Gov API v2 の生 JSON / XML、中国法令のプレーンテキストも `normalize.py` で変換できる
- Python 3.10 以上。スクリプトはすべて `scripts/` にあり、標準ライブラリだけで動く。
- `scripts/` はこのスキルのフォルダからの相対パス。`work/` などの出力は、スキルのフォルダではなく書き込める作業フォルダ(ユーザーの作業ディレクトリや出力先)に作る。スキルのフォルダは読み取り専用のことがある。
- 任意: 埋め込みによる意味の類似を使うときだけ `pip install fastembed`(または sentence-transformers)。初回はモデル(既定 0.22GB)を Hugging Face から取得する。

## 手順(概要)

0. **取得元の疎通を確かめる。** 他の作業より先に、両方の取得スキルの check を実行する(`python3 <jp-egov-lawのフォルダ>/scripts/fetch_articles.py --check` と `python3 <cn-flk-lawのフォルダ>/scripts/flk.py check`)。どちらかが `ok: false` なら比較に進まず、各取得スキルの「最初に疎通を確かめる」の手順でユーザーに許可を求める(カード、または手動での許可リストへの追加方法)。
1. **問いと対象とアプローチを決める。** ユーザーの問いを一文にし、比較する法令の組と範囲(全体か、特定の章か)を決める。
   比較のアプローチ(機能的比較・文言対照・構造比較・規制強度比較・沿革比較・文脈的比較)は、**ユーザーが指定すればそれに従い、指定がなければ問いの形から選ぶ**(選び方は `references/approaches.md`、迷ったら機能的比較)。選んだものと理由、比較の目的(認識・解釈・立法・統一・実務)と重点(共通点・相違点・両方)は比較 JSON の `approach` に書き、エージェントが選んだときは返答でも一言伝える。
   中国法は改廃が速い。取得結果の `law.status` が `in_force` でなければ、後継法を探す(例: 环境保护法は 2026-08-15 に生态环境法典へ統合され已废止)。過去法と比べるのは、ユーザーが望んだときだけ。
2. **取得して正規化する。** 取得スキルで両国の法令を取り、`normalize.py` に通す。warnings(欠番、版の日付なし、現行でない等)は報告の留意事項に必ず載せる。
   ```bash
   python3 scripts/normalize.py JP_RAW.json -o work/jp.json
   python3 scripts/normalize.py CN_RAW.json -o work/cn.json
   ```
3. **対応候補を出す。** `align.py` は観点・用語・漢字の重なりで候補を並べるだけで、確定はしない。`--approach textual` は文言の近さと位置を重視し、`--approach structural` は章構成の対照表も出す。
   埋め込みが使える環境では、先に `embed.py` で両法令の埋め込みを作り、`--embeddings` を付ける。多言語の文埋め込みによる意味の類似が加わり、最上位の候補が正解である割合が 0.24〜0.37 から 0.55〜0.69 に上がった(`references/evaluation.md`)。埋め込みは法令ごとにキャッシュされ、改正後は変わった条だけを作り直す。使えない環境(モデルを取得できない等)では付けずに進めてよい。
   ```bash
   python3 scripts/embed.py work/jp.json work/cn.json --out-dir work/emb      # 任意
   python3 scripts/align.py work/jp.json work/cn.json --approach functional --chapter-cn 总则 \
       --embeddings work/emb/jp.*.emb.json work/emb/cn.*.emb.json -o work/cand.json --md work/cand.md
   ```
   候補表を読み、`lawtool.py show/range` で両側の条文を実際に読んで対応を決める。候補に出ない対応もある(例: 環境の日 ↔ 全国生态日 は候補上位に出なかった)。対象範囲の章は通読すること。
4. **比較 JSON を書く。** 形式は `references/comparison-schema.md`。対応の組ごとに関係(ほぼ同等/一部対応/片方のみ…)と差異を書き、差異には**両側の原文を逐語で引用**する。中国側の引用には参考訳を付ける。「より厳しい/緩い」と書くときは基準を必ず書く。「相手側に規定がない」と言うときは探した語を `absences` に書き、同じ働きをする仕組みをどこまで探したか(別の条・別の法律・下位法令・判例・慣行)を `equivalents_considered` に書く。
   **比較 JSON は一度に書かず、分けて書く。** 検証エラーへの対応や、ユーザーの追加指示での修正を、該当する断片の書き直しだけで済ませるため。`work/parts/` に、ファイル名の順で結合される断片を1ファイルずつ Write する。
   - `00_head.json`: `schema`・`question`・`approach`・`laws`・`scope` など(`pairs` 以外の項目)
   - `10_P01-P03.json`, `20_P04-P06.json`, …: `{"pairs": [...]}`。1ファイルに入れる組は2〜4個まで
   - `90_tail.json`: `absences`・`conclusions`・`limitations`

   直すときは、該当する断片だけを Edit または Write で書き直す。全体を書き直したり、Python のパッチで書き換えたりしない。`laws.*.file` は結合後のファイル(`work/comparison.json`)から見た相対パスで書く。
   ```bash
   python3 scripts/assemble.py work/parts -o work/comparison.json
   ```
   リストの項目(`pairs`・`absences` など)は結合時につなげる。リスト以外の項目が断片どうしで食い違うときと、`pair_id` が重複するときはエラーになる。
5. **検証する。** エラーが 0 になるまで直す。修正は断片に対して行い、結合してから再検証する。
   ```bash
   python3 scripts/assemble.py work/parts -o work/comparison.json && python3 scripts/verify.py work/comparison.json   # -> work/comparison.verified.json
   ```
   引用が原文に無い、存在しない条文、基準のない強度比較、検索語がヒットするのに「規定なし」、現行でない法令、アプローチの未記入やアプローチごとの条件の不足、代わりの仕組みを探した範囲のない「片方のみ」(機能的比較のとき)、などをエラーにする。日中で意味の違う語に頼った「ほぼ同等」は警告する。確信度 0.9 未満の組は自動で「要確認」になる。
6. **報告する。**
   ```bash
   python3 scripts/report.py work/comparison.verified.json -o work/report.md
   ```
   ユーザーへの返答では、要旨と大きな違い3点程度を先に述べ、報告ファイルを添える。要確認の組と、比較範囲外にしたものは必ず伝える。

## 守ること

- **条文は jp-egov-law / cn-flk-law の公式取得元からだけ取る。** 取得に失敗したら(通信が許可されていない等)比較に進まず、そこで止めてユーザーに警告する。Web検索や他サイト・記憶で条文を補わない(詳細は各取得スキルの「最初に疎通を確かめる」)。ユーザーが条文ファイルを渡したときはそれを使ってよい。
- 原文に無いことを書かない。差異の主張には必ず引用を付け、検証を通す。
- 条番号や訳語が同じだけで対応させない。条文の機能(誰に何を求め、どんな効果があるか)で対応させる。同じ字でも意味の違う語がある(`terms.json` の `false_friends`)。
- 同じ名前の制度がないことを、それだけで相違の結論にしない。同じ働きをする仕組みを探す。
- 中国法の訳はすべて「参考訳(非公式)」と明示する。法的助言ではないことを報告に入れる(report.py が自動で入れる)。
- 版を明示する。報告の冒頭に両法令の施行日・状態・取得日時・出典 URL を載せる(report.py が自動で入れる)。
- 下位法令(施行令・条例など)、判例、運用は、ユーザーが求めない限り範囲外とし、そう書く。

## ファイル

| パス | 内容 |
|---|---|
| `scripts/normalize.py` | 正規化と検査(jcl-law / e-Gov v2 JSON・XML / 中国法令テキスト) |
| `scripts/align.py` | 条文対応の候補生成(`--embeddings` で意味の類似を加味) |
| `scripts/embed.py` | 条文の多言語埋め込みの作成とキャッシュ(任意。fastembed か sentence-transformers が必要) |
| `scripts/lawtool.py` | 条文の表示・検索(簡体字と日本の字体を同一視して検索) |
| `scripts/assemble.py` | `work/parts/*.json` の断片を結合して1つの比較 JSON にする |
| `scripts/verify.py` | 比較 JSON の機械的検証 |
| `scripts/report.py` | 日本語 Markdown 報告の生成 |
| `scripts/evaluate.py` | 正解表(`references/gold/`)による対応候補スコアの評価と重みの学習。結果は `references/evaluation.md` |
| `references/workflow.md` | 手順の詳細と判断基準 |
| `references/approaches.md` / `approaches.json` | 比較のアプローチの一覧、選び方、三つの軸での位置、目的と重点、アプローチごとの検証条件 |
| `references/methodology.md` | 比較法の方法論の要約(滝沢『比較法』、『比較法ハンドブック』)と、スキルへの当てはめ |
| `references/comparison-schema.md` | 比較 JSON (jcl-comparison/0.1) の仕様 |
| `references/dimensions.json` / `terms.json` | 比較の観点と日中の用語対応(候補生成用、追記してよい) |
| `examples/kihon_x_code/` | 環境基本法 × 生态环境法典(総則)の実行例 |
