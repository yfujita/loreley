# フェーズ 3R(前半): code-reviewer の指摘と対応(2026-12-13)

## レビュー結果(対象 `0174c2e..7596485`)

| 区分 | 指摘 | 対応 |
| --- | --- | --- |
| Critical | 失敗したページの再試行や、失敗表示からの移動で、前のページの結果が仮表示される(SFE 5.7 違反)。query-core の `previousQuery` は「最後にデータを持っていた Query」のため | 修正した |
| Suggestion | 再試行中に `error` が消える問題は queries 側でまとめて扱う方がよい | 修正した |
| Nitpick | 未入力の画面で `?page=5` が URL に残る | **直さない**。実害がなく(検索せず、次の操作で 1 に戻る)、SFE に規定がない |

API の直列化(検査対象の項目は常に出力される)、Admin の契約テストの等価性、URL 補正のループ、`signal`、依存ルールは指摘なし。

## 変更(`apps/web/src/search/queries/`)

- `placeholder.ts`: 「画面に結果が出ている(`data` があり `isError` でない)」ときだけ前のデータを残す
- `manualRetry.ts`(新規): `refetch()` を包み、直前のエラーを控える。`documents.ts`・`document.ts`・`sources.ts` が使う

## 画面が使う公開の形(フェーズ 5・6。0008 の「呼び出し側の責任」1 はこれで置き換える)

- `useSearchDocuments`・`useSearchSources`・`useDocumentPreview` の戻り値に `isRetrying`・`retryingError`・`refetch`
- `isLoading` より先に `isRetrying` を判定し、真の間は `retryingError` のエラー表示と「再試行しています」を出す
- 再試行は戻り値の `refetch` を呼ぶ(`state.refetch` では控えられない)
- 失敗したページから離れて戻った場合は通常の読み込みになる

## 検証

メインエージェントが再実行: `typecheck`・`lint`・`format:check` 成功、`npm test` 216 ファイル・3879 件成功。修正の担当が E2E `search/` 2 件の成功を確認した。

## 次にやること

test-reviewer の途中レビュー(変異確認あり。その間は E2E と実装を動かさない)
