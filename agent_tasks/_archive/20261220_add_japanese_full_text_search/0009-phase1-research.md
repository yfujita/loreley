# 0009 フェーズ 1(調査 R1・R2)

## 結果ファイル(現在の判断根拠)

- R1: `research/analyzer-and-image.md`
- R2: `research/query-and-highlight.md`

## 完了条件の確認

両方とも、各論点に結論・出典・確度があり、未解決の論点は PoC の項目になっている。フェーズ 1 は完了。いずれも実機は未確認。

## PoC と設計に効く点

- `kuromoji_tokenizer` は `discard_compound_token: true` を推奨(`false` だと複合語を含むフレーズが落ちる可能性。確度: 中)。
- 2-gram(`token_chars: letter, digit`)は、1 文字の塊がトークンにならない。`C++`・`C#` は 0 トークン。
- 256 文字の `q` に 4 段を組むと、節数が 1,024 を超える見込み(推論)。上限は起動時に指定するのが向く。
- `content` を `index: false` にしてハイライト対象にすると、100 万文字超で失敗する見込み(推論)。対象を `content.kuromoji`、`matched_fields: ["content.bi"]` にすれば避けられる見込み。プランの「元のフィールドは `index: false`、`matched_fields`」はこの形なら両立しうる。
- 4 段の `should` を `filter` と同じ `bool` に置くと、ヒット条件が必須でなくなる。`must` の中に入れ子にする。

## 次にやること

フェーズ 2(PoC)。
