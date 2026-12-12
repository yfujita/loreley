# フェーズ 2: api の補強と起動の組み立て(2026-12-13)

## 変更したファイル(`apps/web/`)

- 追加: `tests/support/shared/openApiContract.ts`、`src/search/api/responseShapes.contract.test.ts`、`src/search/queries/queryClient{,.test}.ts`、`src/search/app/setupQuery{,.test}.ts`、`src/search/main.test.ts`、`tests/support/search/fixtures/{searchResults,documentContent,sources,fixtures.test}.ts`
- 変更: `src/admin/api/responseShapes.contract.test.ts`(ヘルパーを使う形。件数 17・期待値は不変)、`src/shared/api/responseShape.ts`(`FieldKind` に `'string[]'` を追加)、`src/search/api/{responseShapes,index}.ts` と各テスト・`client.test.ts`、`src/search/main.ts`、`README.md`(2 行)

## 公開する形(後続フェーズが使う)

- `@/search/api` に `fetchDocument` を追加
- `@/search/queries/queryClient`: `createSearchQueryClient()`・`shouldRetrySearchRead()`、`@/search/app/setupQuery`: `setupQuery(app)`
- フィクスチャ(呼ぶたびに新しいオブジェクト): `searchResults.mixed()`(4 件。リンクになるのは先頭だけ)・`noMatches()`、`documentContent.firstPage()`・`lastPage()`・`noContent()`、`sources.list()`・`none()`。複数ページの結果は未作成

## 判断

- `src/shared/api/responseShape.ts` の追加は、プラン 2 章の「対象範囲の外に出る変更」の列挙にない。配列の要素の型を表せないためで、追加だけなので Admin の振る舞いは変わらない
- 応答の形の検査は SFE 5.3 の表より多い(UI で表示・分岐に使う項目。null を許す項目も欠落を検査する)。0000 の申し送り(「描画が前提とする項目・型を必要な分だけ足す」)の範囲。**フェーズ 9 で SFE 5.3 の表への追記を検討する。3R のレビューで、API が検査対象の項目を常に直列化するかを確かめる**
- `api` の JSON のエラーは `retryable` でも再試行しない(SFE 5.4)

## 検証

- `code-implementer`: `tests/e2e/admin/`+`infrastructure/` 729 件成功(`src/shared` を変えたため)、`search/` 2 件成功
- メインエージェントが再実行: `gen:api:check`・`typecheck`・`lint`・`format:check` 成功、`npm test` 207 ファイル・3766 件成功(+68)、E2E `search/` 2 件成功。Admin の E2E は再実行していない(フェーズ 7 と CI で確認する)

## 次にやること

フェーズ 3(queries と composables)
