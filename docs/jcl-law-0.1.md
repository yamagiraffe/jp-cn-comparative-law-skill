# 共通フォーマット jcl-law/0.1

取得スキル(jp-egov-law, cn-flk-law)が出力し、比較スキル(jcl-compare)が読み込む、1法令=1 JSONファイルの形式です。

正式な仕様は jcl-compare の担当者がこのファイルに書き込みます(現在は合意済みの要点のみ)。

- トップレベル: `schema`, `jurisdiction`(`JP`/`CN`), `language`(`ja`/`zh-Hans`), `source`, `law`, `articles`, `supplementary`
- `source`: `database`, `endpoint`, `retrieved_at`, `law_id`, `revision_id`, `format`
- `law`: `title`, `law_number`, `law_type`, `issuing_body`, `promulgation_date`, `version_effective_date`, `last_amended_by`, `status`(`in_force` / `not_yet_in_force` / `amended` / `repealed` / `unknown`)
- `articles[]`: `num`(アラビア数字、枝番は `2-2`), `label`(原文表記), `caption`, `path[]`(`level`: `part`/`subpart`/`chapter`/`section`…), `paragraphs[]`(`num`, `text`, `items[]`), `deleted`
- 原文テキストは改変しない。比較用の正規化やハッシュは jcl-compare 側で付ける。
