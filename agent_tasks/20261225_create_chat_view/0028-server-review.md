# サーバー側のレビューと指摘対応

## レビュー(比較基準 `0d2e2bc`)

| 担当 | 結果 |
| --- | --- |
| code-reviewer | Critical 0、Important 0、Suggestion 2、Nitpick 2 |
| test-reviewer | Critical 0、Important 5、Suggestion 6 |
| document-reviewer | Critical 0、Important 4、Suggestion 5 |

## 対応(`code-implementer`)

指摘はすべて対応した(`CLAUDE.md` への「画面は未実装」の追記だけは、承認済みの文面を変えないため見送り)。指摘外で、想定外の例外が JSON でない 500 になる不具合を直した。

## 検証(メインが再実行)

`apps/chat` 290 件、`apps/mcp` 298 件、`.github/scripts` の単体テストが成功。Chat の結合テスト 18 件は `code-implementer` の実行結果。

## 未確認

LLM の出力の項目(Tool の引数以外)に NaN があると、送り返せず `internal_error` になる可能性(推測)。

## 次にやること

修正の確認レビュー、メモリ上限の回答の反映、サーバー側の PR。
