# 共通フォーマット jcl-law/0.1

取得スキル(jcl-fetch-jp, jcl-fetch-cn)が出力し、比較スキル(jcl-compare)が読み込む、1法令=1 JSONファイルの形式。

基本方針:

- **原文テキストは改変しない。** 全角・括弧・句読点もそのまま。ルビの読み(e-Gov の `Rt`)だけは落とす。
- 比較用の正規化(id、平文、ハッシュ、字体の統一など)は jcl-compare の `normalize.py` が付ける。取得側は付けなくてよい。
- 下の表にないフィールドを追加してよい。読む側は知らないフィールドを無視する。

## トップレベル

| フィールド | 必須 | 型 | 説明 |
|---|---|---|---|
| `schema` | ○ | string | `"jcl-law/0.1"` |
| `jurisdiction` | ○ | string | `"JP"` / `"CN"` |
| `language` | ○ | string | `"ja"` / `"zh-Hans"` |
| `source` | ○ | object | 出典(下記) |
| `law` | ○ | object | 法令のメタデータ(下記) |
| `articles` | ○ | array | 本則の条文(下記) |
| `supplementary` | ○ | array | 附則/附则。無ければ `[]` |

## source

| フィールド | 必須 | 説明 |
|---|---|---|
| `database` | ○ | `"e-Gov法令API v2"` / `"国家法律法规数据库"` |
| `endpoint` | ○ | 実際に取得した URL |
| `retrieved_at` | ○ | 取得日時(ISO 8601、タイムゾーン付き) |
| `law_id` | ○ | DB 上の法令 ID(e-Gov の法令ID、flk の bbbs)。条文 id の一部になる |
| `revision_id` | | 版の ID |
| `format` | | 元データの形式 `json` / `xml` / `html` / `docx` / `pdf` / `text` |
| `web_url` / `detail_url` | | 人が開ける URL。報告の出典リンクに使う(無ければ `endpoint`) |
| `file_url` | | 原文ファイル(中国の docx など) |
| `sxx` | | flk の时效性コード(生値)。4=尚未生效, 3=有效, 2=已修改, 1=已废止 |

## law

| フィールド | 必須 | 説明 |
|---|---|---|
| `title` | ○ | 法令名(原文) |
| `law_number` | | 法令番号(日本: 「平成五年法律第九十一号」。中国は通常 null) |
| `law_type` | | 法令の種類(`Act` / `法律` / `行政法规` / `地方性法规` など) |
| `issuing_body` | | 制定機関(中国: 全国人民代表大会常务委员会 など。日本は null) |
| `promulgation_date` | ○※ | 公布日 `YYYY-MM-DD` |
| `version_effective_date` | ○※ | **この版**の施行日 `YYYY-MM-DD` |
| `last_amended_by` | | 最終改正の情報(日本: 改正法令名、中国: 題注の制定・改正経過) |
| `status` | ○ | `in_force` / `not_yet_in_force` / `amended`(改正前の過去の版) / `repealed` / `unknown` |
| `status_raw` / `status_label_zh` | | DB の生値 |
| `related_documents` / `other_versions` | | 中国: 関連文書・他の版の一覧(後継法探しに使う) |

※ 取れないときは null でよいが、正規化時に warning になり、報告の留意事項に載る。

## articles[]

| フィールド | 必須 | 説明 |
|---|---|---|
| `num` | ○ | 条番号。アラビア数字、枝番はハイフン(`2-2`)、中国の「第X条之一」は `X-1`、まとめ削除は範囲 `30:31` |
| `label` | ○ | 原文の条名(「第二条の二」「第十条」) |
| `caption` | | 条の見出し(原文どおり「（定義）」)。中国は通常 null |
| `path[]` | ○ | 所属する編・章・節。上位から順に `{"level", "num", "title"}` |
| `paragraphs[]` | ○ | 項/款(下記) |
| `deleted` | ○ | 削除された条なら true |

`path[].level`: `part`(編/编)、`subpart`(分编)、`chapter`(章)、`section`(節/节)、`subsection`(款)、`division`(目)。`title` は原文どおり(「第一章　総則」でも「总则」でもよい。番号を外した `title_plain` は正規化で付く)。

### paragraphs[] / items[]

| フィールド | 必須 | 説明 |
|---|---|---|
| `num` | ○ | 項番号。中国の款は改行ごとに 1, 2, 3… |
| `text` | ○ | 項本文(原文) |
| `items[]` | | 号/项: `{"num", "label", "text", "subitems[]"}`。`label` は原文の「一」「（一）」 |

e-Gov の号が段組み(Column)のときは、各段を全角空白で連結して `text` にする。

## supplementary[]

`{"label": "附則（平成X年法律第Y号）", "articles": [...]}`。条立てでない附則は `paragraphs` を直接持ってよい(正規化で 1 条として扱う)。

## 正規化で付くフィールド(取得側は不要)

`articles[].id`(`JP:<law_id>:art<num>`、附則は `JP:<law_id>:suppl<n>:art<num>`)、`articles[].text`(平文)、`sha256`、`char_count`、`path[].title_plain`、トップレベルの `normalization`(`content_sha256`、`warnings`、`errors`)。

## 例(抜粋)

```json
{
  "schema": "jcl-law/0.1", "jurisdiction": "CN", "language": "zh-Hans",
  "source": {"database": "国家法律法规数据库", "endpoint": "https://flk.npc.gov.cn/law-search/search/flfgDetails?bbbs=...",
             "retrieved_at": "2026-11-28T22:14:40+00:00", "law_id": "96630961659b4d87a65b7b1c595097fa", "format": "docx", "sxx": 3},
  "law": {"title": "中华人民共和国生态环境法典", "law_type": "法律", "issuing_body": "全国人民代表大会",
          "promulgation_date": "2026-03-12", "version_effective_date": "2026-08-15", "status": "in_force"},
  "articles": [
    {"num": "1", "label": "第一条", "caption": null,
     "path": [{"level": "part", "num": "1", "title": "总则"}, {"level": "chapter", "num": "1", "title": "基本规定"}],
     "paragraphs": [{"num": "1", "text": "为了保护生态环境，……根据宪法，制定本法。", "items": []}],
     "deleted": false}
  ],
  "supplementary": []
}
```
