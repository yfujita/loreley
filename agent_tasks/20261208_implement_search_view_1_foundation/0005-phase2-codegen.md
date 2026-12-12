# 0005 フェーズ 2: ST-4 Search API の型生成

- 日付: 2026-12-12
- 担当: `code-implementer`(実装)、メインエージェント(検証の再実行・記録)
- プラン: `0002-work-plan.md` のフェーズ 2

## 実施した作業

Search API の OpenAPI の書き出しと型生成を `gen:api`・`gen:api:check` に載せ、生成物をコミットした(SFE v0.1 5.2・SFE-P-7)。

## 変更したファイル

- `apps/web/openapi-ts.config.ts`: `defineConfig([admin, search])`。プラグインは共通の定数で両方に渡す(値は Admin のまま)。Search は `infiniteQueryOptions: false`。`LORELEY_GEN_OUT` の扱いは Admin と同じ
- `apps/web/scripts/gen-api.sh`: Search の書き出しの行とコメント
- `apps/web/scripts/gen-api-check.sh`: `src/search/api/generated` の `diff -r` とコメント
- `apps/web/.prettierignore`: `src/search/api/generated/`・`openapi/search-v1.json`
- `apps/web/eslint.config.js`: `GENERATED_DIR` を `GENERATED_DIRS`(Admin と Search)と `GENERATED_FILES` に。`sourceZone` の `ignores`・`unclassifiedZone` の `ignores`・`loreley/ignores` の 3 か所。ゾーンは追加していない
- `apps/api/src/loreley_api/search/openapi_export.py`: docstring だけ(「コミットしない」→ `apps/web/openapi/search-v1.json` としてコミットし型生成の入力にする。HO-98・I-173)
- ルート `README.md`: 「CI」のジョブ表の `openapi` の行に Admin と Search の検査を追記
- `apps/web/README.md`: 「API クライアントの生成」の節と、ディレクトリ一覧の `openapi/` の行に Search を追記
- 新規(生成物): `apps/web/openapi/search-v1.json`、`apps/web/src/search/api/generated/`(17 ファイル)

## 実機での確認(SFE-U-3、HO-101 の (2))

3 点とも設計の類推どおり。

1. **SDK と Options の名前**: SDK は `searchDocuments`(`/documents`)・`fetchDocument`(`/documents/{document_id}`)・`listSearchSources`(`/sources`)。Options は `searchDocumentsOptions`・`fetchDocumentOptions`・`listSearchSourcesOptions`、QueryKey は `*QueryKey`。`fetchDocument`・`fetchDocumentOptions` は `options` 必須、ほかは任意。`*InfiniteOptions` は生成されない。
2. **`client.gen.ts` の `baseUrl`**: `createConfig<ClientOptions2>({ baseUrl: '/api/search/v1' })`(OpenAPI の `servers` と一致)。
3. **`queryFn` の `signal`**: `queryFn: async ({ queryKey, signal }) => … searchDocuments({ ...options, ...queryKey[0], signal, throwOnError: true })` で SDK に渡り、`client/client.gen.ts` で `new Request(url, requestInit)` の `request.signal` として `_fetch(request)` に 1 引数で渡る。
   - **タスク 2 への申し送り**: `fetch` を差し替えるテストや interceptor では、第 2 引数ではなく `request.signal` を見る。
   - `client/`・`core/` は Admin の生成物と同一(`diff -r` で差分なし)。

## 判断・設計上の理由

- `unclassifiedZone` の `ignores` にも Search の生成物を入れ、Admin と扱いをそろえた。
- `apps/web/README.md` のディレクトリ一覧の `openapi/` の行は、事実と違う記述になるため直した。`src/search/` の行はフェーズ 4 以降。
- ルート `README.md` はこの変更の前から `prettier --check` で警告が出る(`apps/web` の `format:check` の対象外)。今回は 1 行の変更だけで整形はしていない。

## 検証(メインエージェントが再実行)

- `apps/web`: `gen:api:check`・`typecheck`・`lint`・`format:check` 成功、Vitest 3196 件成功
- `git diff --stat src/admin/api/generated openapi/admin-v1.json`: 空(Admin の生成物に差分なし)
- `code-implementer` の報告: 生成物に 1 行足すと `gen:api:check` が exit 1 になる(検査が効く)。`apps/api` の `ruff check`・`ruff format --check` 成功
- E2E はプランどおり実行していない(Admin の生成物に差分がないため)

## 未対応事項・次にやること

- フェーズ 3(ST-6 ESLint のゾーンと依存規則のテスト)
