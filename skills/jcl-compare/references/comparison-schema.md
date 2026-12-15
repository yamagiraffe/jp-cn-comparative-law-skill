# 比較 JSON jcl-comparison/0.2

エージェントが書き、`verify.py` が検証し、`report.py` が報告にする。実例は `examples/kihon_x_code/comparison.json`(0.1 の形。今も読める)。

0.2 では、各国の比較対象を複数の法令(法令群)にできる。一対多・多対多の比較(例: 日本の環境基本法+大気汚染防止法 × 中国の生态环境法典)のため。0.1 との違いは `laws` がリストになることと、`omission_check`・`law_map` が加わることだけで、`pairs`・`absences` の書き方は同じ(条文 id に法令ID が入っているので、どの法令の条文かは id でわかる)。0.1 のファイル(`laws.JP` が1つのオブジェクト)は、法令1つの法令群として読む。

エージェントは、この JSON を `work/parts/` に断片として分けて書き(`00_head.json`、組を2〜4個ずつ入れた `10_…json`、`90_tail.json`)、`scripts/assemble.py work/parts -o work/comparison.json` で結合する。断片は下の形の一部分を持つ JSON オブジェクトで、リストの項目は結合時につなげる。リスト以外の項目が断片どうしで食い違うとエラーになる。

```jsonc
{
  "schema": "jcl-comparison/0.2",
  "report_language": "ja",          // ユーザーが質問に使った言語の BCP 47 タグ(ja / en / zh-CN など。_ 区切りも許す)。未記入は ja とみなし警告(V13)
  "question": "比較の問い(一文)",
  "approach": {                     // 必須。references/approaches.md
    "primary": "functional | textual | structural | stringency | historical | contextual",
    "secondary": [],                // 補助的に使うアプローチ(任意)
    "chosen_by": "user | agent",    // ユーザーが指定したか、エージェントが判断したか
    "user_request": "ユーザーの指定の言葉(chosen_by=user のとき)",
    "purpose": "認識 | 解釈 | 立法 | 統一 | 実務",   // 比較の目的(未記入は警告)
    "emphasis": "共通点 | 相違点 | 両方",            // 重点。省略時は「両方」
    "reason": "このアプローチを選んだ理由"
  },
  "structure": {"JP": "構成の要約", "CN": "...", "comparison": "構成の違い"},   // structural のとき必須
  "context_sources": [{"claim": "背景の主張", "source": "出典(URL・文献)", "basis": "source | speculation"}],  // contextual のとき必須
  "historical": false,              // 現行でない版を意図して比べるときだけ true(approach=historical なら不要)
  "laws": {                         // 各国の法令群。1つだけでもリストにする(0.1 の {"file": ...} も読める)
    "JP": [
      {"file": "jp/405AC0000000091.json",   // この JSON からの相対パスか絶対パス
       "role": "primary",                   // primary(問いの中心)| related。任意
       "selected_by": "user",               // user(ユーザーが指定)| suggested(漏れの確認で提案し、ユーザーが加えると決めた)
       "reason": "…"},                      // suggested のときは加えた理由
      {"file": "jp/343AC0000000097.json", "role": "related", "selected_by": "suggested",
       "reason": "環境基本法の公害防止を具体化する個別法。第3条以下に排出基準"}
    ],
    "CN": [{"file": "cn/生态环境法典.json", "role": "primary", "selected_by": "user"}]
  },                                // verify.py が各法令に title, law_id, 版, 取得日時, 出典URL, content_sha256 を書き足す
  "omission_check": {               // 0.2 で必須(無いと V14 の警告)。漏れの確認の記録
    "method": "lawset.py cited(引用されている法令)と e-Gov の法令名検索「大気」",
    "candidates": [                 // ユーザーに知らせた法令と、その結果
      {"side": "JP", "title": "大気汚染防止法", "reason": "環境基本法第16条の環境基準を…", "decision": "added"},
      {"side": "JP", "title": "水質汚濁防止法", "reason": "…", "decision": "declined"}   // added | declined | out_of_scope | pending
    ]
  },
  "law_map": [                      // 法令・章の大まかな対応(bundle.py の map の groups と同じ書き方)。系統Bの法令群比較では必須(V15)
    {"jp": ["環境基本法"], "cn": ["生态环境法典:总则"]},
    {"jp": ["343AC0000000097"], "cn": ["生态环境法典:大气污染防治", "生态环境法典:法律责任"], "note": "罰則は法典では法律责任编"},
    {"jp": [], "cn": ["生态环境法典:第三编"], "note": "生態保護は問いの外"}   // 意図して外した編・章(理由が必須)
  ],
  "candidate_search": {             // 0.2 の法令群では書く(無いと V15 の警告)。対応候補の探し方。報告の留意事項に自動で載る
    "flow": "llm",                  // embedding(系統A: 埋め込みで全条文を比較)| llm(系統B: map で絞った束をモデルが判定)
    "reader": "subagent",           // llm のとき: subagent(軽量モデルのサブエージェント)| self(エージェント自身)
    "rescue": true                  // llm のとき: map の外の拾い直し(bundle.py rescue)をしたか
    // embedding のときは "model": "intfloat/multilingual-e5-large" のようにモデル名
  },
  "scope": {                        // 省略可。V9(未検討の条)の判定に使う
    "JP": {"label": "報告に出す範囲の説明", "chapter": "総則"},          // その国のすべての法令に当てる。chapter は path の title に含まれる文字列
    "CN": [{"law": "生态环境法典", "label": "...", "chapter": "基本规定", "articles": ["CN:...:art1"]}]  // リストなら法令ごと。載せた法令だけが範囲
  },
  "pairs": [
    {
      "pair_id": "P01",
      "dimension": "purpose",       // 任意。観点の短いラベル(自由記述。報告で topic がないときの見出し)
      "topic": "立法目的",            // 報告に出す見出し(報告言語で)
      "jp_articles": ["JP:405AC0000000091:art1"],
      "cn_articles": ["CN:96630961659b4d87a65b7b1c595097fa:art1"],
      "relation": "equivalent | partial | broader_jp | broader_cn | jp_only | cn_only | not_comparable",
      "alignment_confidence": 0.95,
      "summary": "組全体の要約",      // 報告言語で
      "differences": [
        {
          "diff_id": "P01-D1",
          "type": "共通 | 理念 | 主体 | 適用範囲 | 規律の強度 | 手続 | 法的効果 | 救済 | 定義 | 片方のみ | 比較不能 | 要確認",
          "direction": "jp_stricter | cn_stricter",   // 規律の強度のとき必須
          "baseline": "何を基準に比べたか",             // 規律の強度のとき必須
          "summary": "差異の説明",   // 報告言語で
          "evidence": [
            {"article": "JP:...:art1", "quote": "原文の逐語引用(省略は…)。訳さない"},
            {"article": "CN:...:art1", "quote": "原文", "translation": "報告言語での参考訳(非公式)"}
            // translation は原文の言語が報告言語と違う側に付ける。この例(ja)では中国側だけ。zh なら日本側、en なら両側
          ],
          "confidence": 0.9
        }
      ],
      "review_status": "confirmed | needs_review",  // 0.9 未満があれば verify が needs_review にする
      "equivalents_considered": "相手側で同じ働きをする仕組みを探した範囲"  // jp_only / cn_only や「片方のみ」の差異があるとき必須(V11)
    }
  ],
  "absences": [
    {
      "side": "CN",                                  // 規定が「無い」側
      "claim": "生态环境法典には「公害」の定義規定が見当たらない",
      "search_terms": ["所称公害", "公害是指"],       // 必須。全文を検索する(字体の違いは吸収)
      "related_articles": ["JP:...:art2"],
      "reviewed_hits": [],                           // ヒットを読んで無関係と判断した条文の id
      "note": "reviewed_hits の理由",
      "db_search": [                                 // 任意。lawset.py hits が書く(公式DBの全文検索で、法令群の外を確かめた結果)
        {"side": "CN", "query": "所称公害", "source": "国家法律法规数据库 全文検索(searchRange=2)", "retrieved_at": "...",
         "file_mtime": null,                         // e-Gov の応答には日付がないので、日本側は retrieved_at が null で保存ファイルの更新時刻をここに
         "total": 3, "total_unit": "law versions",   // 日本側は "sentences"(ヒットした文の数)
         "truncated": false, "exact": false, "in_set": ["中华人民共和国生态环境法典"],
         "outside_set": [{"title": "...", "law_id": "...", "law_type": "法律", "kind": "statute", "status": "in_force",
                          "matches": null, "snippet": null}], "not_current_skipped": 0}  // 古い版(已修改・已废止)にだけある法令の数
      ],
      "equivalents_considered": "代わりの仕組み(別の条・別の法律・下位法令・判例・慣行)を探した範囲。範囲外は「範囲外のため未確認」"  // 必須(V11)
    }
  ],
  "rejected_candidates": [          // 任意。候補表の上位にあったが、条文を読んで対応としなかったもの(選択の過程を検証できるように)
    {"jp": "JP:...:art3", "cn": "CN:...:art210", "reason": "大気の排出基準ではなく、水の排出基準の条文"}  // id は存在を確かめる(V3)、reason が無いと警告
  ],
  "conclusions": ["要旨(箇条)"],
  "limitations": ["比較範囲外にしたもの、前提、不確かな点"]
}
```

## 報告言語

`report_language` は、ユーザーが質問に使った言語。`question`・`approach.reason`・`topic`・`summary`・`translation`・`absences[].claim`・`conclusions`・`limitations` などの地の文はこの言語で書く。`report.py` は見出し・表の列名・定型文をこの言語で出す(`references/report_labels.json` にある ja / en / zh。それ以外の言語は英語で出すので、エージェントが見出しと定型文だけを訳す)。

- `quote` は原文の逐語のまま。訳さない(`verify.py` が原文と照合するため)。
- 原文の言語(日本 = ja、中国 = zh)が報告言語と違う側の引用には、`translation` に報告言語の参考訳を付ける。日本語の報告なら中国側、中国語の報告なら日本側、英語など第三の言語なら両側。無いと V4 の警告。
- `type`・`relation`・`direction`・`approach.purpose`・`approach.emphasis` の値は言語によらず上の決まった値を使う(報告では report.py が訳して出す)。
- 以前の名前 `topic_ja`・`summary_ja`・`translation_ja` は、報告言語が ja のときだけ読む(新しい名前があればそちらを優先)。ほかの言語でこれらがあると V13 の警告。
- report.py の固定文言は ja / en / zh(簡体字)。繁体字(zh-Hant / zh-TW / zh-HK / zh-MO)やほかの言語は英語で出る。

## 法令群(0.2)

- **法令は、ユーザーが指定したものを基本にする。** エージェントは漏れを確かめて(`scripts/lawset.py cited` と法令一覧の検索)ユーザーに知らせ、ユーザーが加えると決めたものだけを `selected_by: "suggested"` で加える。エージェントの判断だけで加えない。確かめた方法と結果を `omission_check` に書く(`lawset.py cited` の出力の `omission_check` が下書きになる)。
- 1つの法令は1回だけ入れる(版違いも不可。V1)。下位法令(政令・省令・行政法規など)は現時点では入れない(V14 の警告)。
- `law_map` は報告に出る法令・章の対応。系統A(埋め込み)では `align.py` の `law_map_draft` を直して書き、候補の絞り込みには使っていない。系統B(モデルの判定)では候補を絞った `map.json` の groups をそのまま書く。系統Bで `law_map` のどの組にもない中国の編・章(対象範囲の中)は、`{"jp": [], "cn": [...], "note": ...}` で外した理由を書かないと V15 の警告になる。
- `law_map` の項目、`map.json` の項目、`scope` の `law` は、法令ID か題名(「中华人民共和国」は省略可)で法令を指す。「題名:章など」と書くとその法令の中だけ(「大気汚染防止法:第二章」「生态环境法典:10-20」)。法令を付けない項目は、その国のすべての法令に当たる。
- `absences` の `search_terms` は、その国の法令群のすべての法令で検索する。主張は「比較対象の法令群に見当たらない」の意味で書く(`claim`)。`verify.py` が検索した法令を `searched_laws` に書き、報告にも出る。
- 法令群の外は `absences[].db_search`(`lawset.py hits` の出力)で示す。外の現行の法律に語があると V7 の警告(`omission_check` に決定があれば出ない)。`db_search` がないと情報だけ。`exact: false`(flk)は語の一部でも当たる検索なので、ヒットは読んで確かめる手がかり。
- 法令群の報告では、条名の前に法令名が付く(「大気汚染防止法 第三条」)。

`verify.py` が追加するフィールド: `laws.*` のメタデータ、`evidence[].verified`、`absences[].search_hits` / `searched_laws` / `verified`、`coverage`(法令群なら法令ごとの `by_law` も)、`verification`(検査結果の一覧)。
