# 比較 JSON jcl-comparison/0.1

エージェントが書き、`verify.py` が検証し、`report.py` が報告にする。実例は `examples/kihon_x_code/comparison.json`。

エージェントは、この JSON を `work/parts/` に断片として分けて書き(`00_head.json`、組を2〜4個ずつ入れた `10_…json`、`90_tail.json`)、`scripts/assemble.py work/parts -o work/comparison.json` で結合する。断片は下の形の一部分を持つ JSON オブジェクトで、リストの項目は結合時につなげる。リスト以外の項目が断片どうしで食い違うとエラーになる。

```jsonc
{
  "schema": "jcl-comparison/0.1",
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
  "laws": {
    "JP": {"file": "jp.json"},      // この JSON からの相対パスか絶対パス
    "CN": {"file": "cn.json"}       // verify.py が title, 版, 取得日時, 出典URL, content_sha256 を書き足す
  },
  "scope": {                        // 省略可。V9(未検討の条)の判定に使う
    "JP": {"label": "報告に出す範囲の説明", "chapter": "総則"},          // path の title に含まれる文字列
    "CN": {"label": "...", "chapter": "基本规定", "articles": ["CN:...:art1"]}  // articles で明示してもよい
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
      "reviewed_hits": [],                           // ヒットを読んで無関係と判断した条の id
      "note": "reviewed_hits の理由",
      "equivalents_considered": "代わりの仕組み(別の条・別の法律・下位法令・判例・慣行)を探した範囲。範囲外は「範囲外のため未確認」"  // 必須(V11)
    }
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

`verify.py` が追加するフィールド: `laws.*` のメタデータ、`evidence[].verified`、`absences[].search_hits` / `verified`、`coverage`、`verification`(検査結果の一覧)。
