---
name: jcl-fetch-cn
description: 中国の法令(憲法・法律・行政法規・監察法規・地方性法規・司法解釈)を公式の国家法律法规数据库(flk.npc.gov.cn)から最新版(または指定の版)で取得し、条文を共通JSON(jcl-law/0.1)で返す。中国の条文の確認・引用、現行性・廃止と後継法の確認、jcl-compare・jcl-cite-check・jcl-cite-list の前処理に使う。日中の法令を比べるのは jcl-compare、文書の中の条文引用を照合するのは jcl-cite-check。Use when fetching Chinese laws or articles from the official national database.
---

# 中国法令の取得(国家法律法规数据库)

全国人大常委会法工委が運営する公式データベース <https://flk.npc.gov.cn> の非公開(ドキュメントなし)の JSON API と、
同サイトが配布する公式 DOCX 原文を使う。条文本文は API からは返らないため、必ず DOCX を取得して解析する。

`scripts/flk.py` は Python 3.9+ 標準ライブラリだけで動く。`python3` が見つからない環境(Windows など)では `python` で実行する。

## 最初に疎通を確かめる。取得元が使えないときは止める(最重要)

条文は必ず公式の国家法律法规数据库(`scripts/flk.py`)から取得する。**スキルを使い始めたら、他の作業より先に**疎通を確かめる。

```bash
python3 scripts/flk.py check      # {"ok": true} なら終了コード 0。届かなければ {"ok": false, "action": "STOP: …"} で 1
```

`ok: false` のとき、またはこの後の取得で出力に `"action": "STOP: …"` が出たときは、**その場で作業を止める**。
Web検索・他のサイト・記憶・推測で条文を補ってはならない。非公式の出典の条文は版も正確さも保証できず、比較の前提が崩れる。
止めたら、チャットでユーザーに次のどちらかで知らせる。

1. **カードで尋ねる。** ユーザーに選択肢を出すツール(Claude Code の `AskUserQuestion` など)が使えるなら、それで尋ねる。
   質問: 「公式の法令データベース(flk.npc.gov.cn)に接続できません。外部通信の許可が必要です。どうしますか?」
   選択肢: 「許可したので再確認する」/「条文を自分で渡す(貼り付け・ファイル)」/「中止する」。
   「再確認」が選ばれたら `python3 scripts/flk.py check` をやり直し、通るまで取得に進まない。
   このカードは許可を求めるためのもので、カード自体が通信を許可するわけではない。許可の設定はユーザーが行う。
2. **カードが使えないときは、手動で許可リストに加える方法を示す。** 次の内容を伝えて、返事を待つ。
   - 取得できなかった法令名と、check の `hosts` に出たエラー
   - 許可が必要なドメイン:
     - `flk.npc.gov.cn`
     - `flkoss.obs-bj2.cucloud.cn`
   - 許可の仕方(いま動いているエージェントの分を伝える):
     - Claude.ai: 設定の「機能」にあるコード実行のネットワークアクセス(外部通信)を有効にし、許可ドメインに上記を加える。
       チームや企業のプランでは、組織の管理者しか変えられないことがある。
     - Claude Code: コマンド実行時の許可確認で許可する。サンドボックスを使っているなら、設定のネットワーク許可ドメインに上記を加える。
     - Codex: 既定のサンドボックス(workspace-write)は外部通信を止めている。`~/.codex/config.toml` の `[sandbox_workspace_write]` に `network_access = true` を書く。
     - Cursor: サンドボックスで実行しているなら、`sandbox.json`(ユーザー単位、またはリポジトリの `.cursor/sandbox.json`)のネットワーク許可に上記を加える。
     - それ以外(Gemini CLI・GitHub Copilot など): コマンド実行時の許可確認で許可する。サンドボックスを使っているなら、その設定で外部通信を許可する。

ユーザーが別の取得方法(条文の貼り付け・ファイルの提供など)をはっきり指示したときだけ、それに従う。そのときは、出典が公式の取得元ではないことを結果に書く。

## 使い方

```bash
S=scripts/flk.py
python3 $S search 生态环境法典                         # 題名検索(版ごとに1行)
python3 $S search "排污许可" --scope text --status in_force --laws-only   # 本文検索・絞り込み
python3 $S get 中华人民共和国生态环境法典 --articles 1,5..7,1242 --format text
python3 $S get 刑法 --chapter 破坏环境资源保护罪 --out out.json          # 「中华人民共和国」は省略可
python3 $S get 中华人民共和国大气污染防治法 --version-date 2015-08-29    # 版を公布日で指定
python3 $S get --bbbs 96630961659b4d87a65b7b1c595097fa                # 版IDで直接指定
python3 $S successor 环境保护法                                      # 廃止法の後継法を探す
```

- `--articles` は `50`、`第五十条`、`10-1`/`第十条之一`(条之一)、範囲 `10..20` をカンマで併記できる。
- `--keyword` は本文に語を含む条文だけ、`--chapter` は見出し(编/分编/章/节)に語を含む条文だけを返す。
- 終了コード: 0 成功 / 2 候補から選ぶ必要あり(候補一覧をJSONで出力) / 3 該当なし / 4 条文が見つからない / 1 エラー。
- DOCX は版ID単位でキャッシュする(`~/.cache/jcl-cn/`、`FLK_CACHE_DIR` で変更)。版IDの内容は変わらない前提(推測、下記参照)。

## 版の選び方(重要)

flk は同じ題名の法令を版ごとに別レコードで持つ。`get` は題名が完全一致する版のうち
**有效 → 尚未生效 → 已修改 → 已废止** の順で、同じ状態なら公布日が新しいものを選ぶ。
選んだ版が現行でなければ `warnings` に書く。回答では必ず `status` と公布日・施行日を併記すること。

廃止済みの法令は珍しくない。例: 2026-08-15 施行の《中华人民共和国生态环境法典》第1242条により
环境保护法・环境影响评价法・海洋环境保护法・大气污染防治法・水污染防治法・土壤污染防治法・
固体废物污染环境防治法・噪声污染防治法・放射性污染防治法・清洁生产促进法 が同時に廃止された。
廃止法を聞かれたら `successor` で後継法を確認してから答える。

## 出力形式 jcl-law/0.1

日本法令(e-Gov)側と同じ共通形式。1法令1ファイル。主なフィールド:

| フィールド | 内容 |
|---|---|
| `source.law_id` / `revision_id` | flk の版ID(`bbbs`)。版ごとに異なる |
| `source.detail_url` | 人が見られる公式ページ。引用時の出典に使う |
| `source.file_url` / `retrieved_at` / `sxx` | 原文DOCXのURL、取得時刻、flk の时效性コード生値 |
| `law.status` | `in_force` 有效 / `not_yet_in_force` 尚未生效 / `amended` 已修改 / `repealed` 已废止 |
| `law.promulgation_date` / `version_effective_date` | 公布日 / 施行日 |
| `law.last_amended_by` | DOCX冒頭の題注(制定・修正・修订の経過)原文 |
| `law.other_versions` | 同名の他の版 |
| `articles[].num` | 算用数字。「第X条之一」は `"X-1"` |
| `articles[].path` | 見出し階層。`part`=编、`subpart`=分编、`chapter`=章、`section`=节 |
| `articles[].paragraphs[]` | 款(改行ごとに 1,2,3…)。`items[]` は項((一)(二)…) |

条文テキストは DOCX の原文のまま(前後の空白のみ除去)。見出しの `title` だけは「总　　则」→「总则」のように空白を詰める。

日本法との用語対応: 编≈編、章≈章、节≈節、条≈条、款≈項、项≈号、目≈(号の細分)。中国の「款」は日本の「項」に当たる点に注意。

## 確認済みの API 事実(2026-11-28 に実機で確認)

- `POST /law-search/search/list` (JSON)。`searchRange` 1=標題 2=正文(サイトのJSにある列挙値)。
  `searchType` 1 は完全一致、2 はあいまい一致として振る舞う(挙動から判断、名称は**推測**)。
  `sxx` 配列で时效性、`flfgCodeId` で分類を絞れる。結果の題名には `<em>` の強調タグが入る。
- `sxx`: 4=尚未生效、3=有效、2=已修改、1=已废止(サイトのフロントエンドJSで確認。
  第三者のAndroidアプリには 1と2 を逆に書いたものがあり、そちらは誤り)。
- `GET /law-search/search/flfgDetails?bbbs=ID` はメタデータ・関連資料(`xgzl`)・目次木(`content`、無い法令もある)を返し、**条文本文は返さない**。
- `GET /law-search/download/pc?format=docx&bbbs=ID` が `flkoss.obs-bj2.cucloud.cn` の署名付きURL(有効1時間)を返す。
- `GET /law-search/search/enumData` が分類・制定機関のコード表を返す。
- 認証・APIキー不要。ネットワークに `flk.npc.gov.cn` と `flkoss.obs-bj2.cucloud.cn` の許可が要る。
  大きいJSファイル取得時に一度だけ接続リセットがあったため、リトライを入れている。

## 推測・未確認の点

- API は非公開で予告なく変わりうる(2025年のサイト刷新で旧 `/api/` は使えなくなった)。失敗したら `enumData` とサイトのJSで仕様を再確認する。
- 同じ版ID(`bbbs`)の DOCX は差し替えられない前提でキャッシュしている(未確認)。厳密さが要るときは `--no-cache`。
- 利用規約上の自動取得の扱いは未確認。大量取得は避け、1件ずつ間隔を空けること。
- `successor` は「全文検索で《旧法名》を引用する有効な法令」を探し、その引用条文に「废止」があれば `verified: true` とする発見的手法。`verified: false` の候補は単に引用しているだけの可能性が高い。
- 中国国外からのアクセス制限は今回のクラウド環境では無かったが、環境によっては遮断される可能性がある。
- 条文の解析は「第X条」で始まる段落を条文の開始とみなす。表・図・附件(付表)は対象外で、本文中の表は失われうる。

## 由来

API の使い方は、公開リポジトリ zaxx2006/dsh-legal(`src/laws.js`、ライセンス表記なしのためコードは流用せず仕様のみ参考)と
Li2zon3/law-crawler-unified(MIT)を参考にし、実機で検証して Python で書き直した。
