---
name: 出力スキーマ jcl-law/0.1（日本側）
description: fetch_articles.py の出力形式と、e-Gov のデータ項目・中国法の構造単位との対応
---

# jcl-law/0.1 — 日本側の出力

日中比較の共通フォーマット（正式仕様は jcl-compare スキルの `references/jcl-law-0.1.md`）。1法令=1ファイル。
中国側スキルも同じ形で出すので、後段は国を意識せずに条文を対応付けられる。
「追加」と書いた項目は日本側の拡張で、後段は無視してよい。

## トップレベル

| キー | 内容 |
|---|---|
| `schema` | `"jcl-law/0.1"` |
| `jurisdiction` | `"JP"` |
| `language` | `"ja"` |
| `source` | 取得元（下表） |
| `law` | 法令メタデータ（下表） |
| `articles[]` | 本則の条文（下記） |
| `supplementary[]` | 附則。既定は空。`--suppl original` / `all` で入る |
| `query` | 追加。実行時の指定。法令名が複数ヒットした場合は `other_candidates` |
| `warnings[]` | 追加。見つからない条文、過去版・廃止などの注意 |

## source

| キー | e-Gov の出どころ |
|---|---|
| `database` | 固定 `"e-Gov法令API v2"` |
| `endpoint` | 実際に叩いた URL（`/law_data/{law_id}`） |
| `retrieved_at` | 取得時刻（UTC, ISO 8601） |
| `law_id` | `law_info.law_id` |
| `revision_id` | `revision_info.law_revision_id`（どの版かを一意に示す） |
| `format` | `"json"` |
| `web_url` | 追加。`https://laws.e-gov.go.jp/law/{law_id}`（法令全体・現行版のページ） |
| `data_updated` | 追加。`revision_info.updated`（正誤等によるデータ更新日時） |
| `requested_asof` | 追加。`--asof` の値 |

## law

| キー | e-Gov の出どころ |
|---|---|
| `title` | `revision_info.law_title` |
| `law_number` | `law_info.law_num`（例: 平成五年法律第九十一号） |
| `law_type` | `law_info.law_type`（Act / CabinetOrder / MinisterialOrdinance など） |
| `promulgation_date` | `law_info.promulgation_date`（制定時の公布日） |
| `version_effective_date` | `revision_info.amendment_enforcement_date`（この版の施行日） |
| `last_amended_by` | `amendment_law_title`（`amendment_law_num`） |
| `status` | 下の対応表 |
| `issuing_body` | 常に `null`（e-Gov API は制定機関を返さない） |
| `law_type_ja` / `title_kana` / `abbrev` / `category` / `status_raw` | 追加 |

`status` の対応:

| e-Gov | status |
|---|---|
| `current_revision_status=CurrentEnforced` | `in_force` |
| `UnEnforced` | `not_yet_in_force` |
| `repeal_status` が Repeal / Expire / LossOfEffectiveness、または `Repeal` | `repealed` |
| `PreviousEnforced`（`--asof` で取った過去版） | `amended` |
| `Suspend` ほか | `unknown`（`warnings` に理由） |

## articles[]

| キー | 内容 |
|---|---|
| `num` | 条番号。枝番はハイフン（第十四条の二 → `14-2`、第十五条の二の二 → `15-2-2`）。まとめ削除は `30:31`（第三十条及び第三十一条　削除） |
| `label` | 原文の条名（`第二条の二`） |
| `caption` | 原文の見出し（`（定義）`）。見出しのない条文は `null`（節名が見出しを兼ねる条文がある。例: 環境基本法16条） |
| `path[]` | 所属する編章節款目。`{level, num, title}`、`title` は原文（`第一章　総則`） |
| `deleted` | 削除条文なら `true` |
| `paragraphs[]` | 項。`{num, label, text, items[], caption, anchor, sentences[]}` |
| `unit_id` | 追加。`JP:{law_id}:art{Num}`（附則は `suppl{n}-art{Num}`） |
| `cite` | 追加。`環境基本法第2条` |
| `caption_plain` | 追加。括弧を外した見出し |
| `text` | 追加。e-Gov 表示風の平文（条名・項番号・号番号付き） |

項 `paragraphs[]`:
- `num` は `"1"` から。`label` は第1項が空、第2項以降は `２` `３`
- `text` は項の本文。ルビの読みは落とす。表（TableStruct）は行ごとに ` | ` 区切り
- `sentences[]` は追加。`function` が `main` / `proviso`（ただし書き）/ `column` / `table`

号 `items[]` と号細分 `subitems[]`（再帰）: `{level, num, label, text, subitems[], anchor, deleted, sentences[]}`。
`label` は `一` `二`（号）、`イ` `ロ`（第1段の細分）、`(1)` など。号の中が段組み（Column）のときは全角空白で連結
（例: 「二以上の都道府県の区域にわたる地域又は水域であって政令で定めるもの　政府」）。

## supplementary[]

`{label, amend_law_num, extract, articles[], paragraphs[]}`。`label` は「附　則」に改正法令番号を括弧で付けたもの。
附則は条立てでないこと（項だけ）が多いので `paragraphs[]` も見る。

## 日中の構造単位の対応（目安）

| 日本（e-Gov タグ） | 中国 |
|---|---|
| 編 Part | 编 |
| 章 Chapter | 章 |
| 節 Section | 节 |
| 款 Subsection / 目 Division | （対応なし） |
| 条 Article | 条 |
| 項 Paragraph | 款 |
| 号 Item | 项 |
| イ・ロ Subitem1 | 目 |

「款」は日本では節の下の構造単位、中国では条の下の段落で、同じ字が別の階層を指す。対応付けでは字面でなく `level` で揃えること。
