# フェーズ 3R(後半): test-reviewer と再レビュー(2026-12-13)

## test-reviewer(対象 `0174c2e..f80014d`。変異 40 件、検出 32・生存 8)

Critical なし。`code-implementer` がテストだけを直した(実装は不変)。

| 区分 | 指摘 | 対応 |
| --- | --- | --- |
| Important | 上限を超えていないのに 50 件の案内が出る壊れ方を検出できない | 対応 |
| Important | `next_offset` をそのまま使う規則(SFE 5.8)が固定されていない | 対応 |
| Suggestion | 重複除去と 50 件切りの順序、`errorView` の条件の片側、テスト名と内容の不一致 2 件 | 対応(起きない経路のテスト 1 件は削除) |
| Nitpick | 再試行中の `isRetrying` の確認 | 対応 |
| Nitpick | `manualRetry` の `flush: 'sync'` のテスト | **対応しない**(画面では起きにくい) |

対応後: `npm test` 216 ファイル・3882 件成功(メインエージェントが再実行。`typecheck`・`lint`・`format:check` も成功)。コミット `68fefaf`。

## 再レビュー

- code-reviewer(`7596485..f80014d` の queries): **指摘なし**
- test-reviewer(`f80014d..68fefaf`): **指摘なし**

## 覚えておくこと

`queries/documents.ts` の仮表示の判定と `placeholder.ts` は、query-core 5.108.4 の内部の動き(`previousQuery` は「最後にデータを持っていた Query」、状態の更新は後から届く)に依存する。ライブラリを上げて `documents.test.ts`・`manualRetry.test.ts` が落ちたら、まずここを疑う。

## 次にやること

フェーズ 4(シェル・検索フォーム・データソースの絞り込み)
