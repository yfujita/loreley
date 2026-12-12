# 0007 フェーズ 4: ST-3 Search のビルドと入口、`search/api`

- 日付: 2026-12-12
- 担当: `code-implementer`(実装・実機での確認)、メインエージェント(検証の再実行・Docker のビルド・記録)
- プラン: `0002-work-plan.md` のフェーズ 4

## 実施した作業

Search の Vite 設定・スクリプト・入口(Q2 の範囲)と `search/api` を作った。Dockerfile はビルド段の `COPY` への追加だけ(Q1)。

## 変更したファイル(`apps/web/`)

- 新規: `vite.shared.ts`(共通部分: `sharedPlugins()`・`sharedAlias`・`devApiProxy`・`fromWebDir()`)、`vite.search.config.ts`(SFE 3.2 の表の値)
- 変更: `vite.config.ts`(共通部分を `vite.shared.ts` から読む。`base`・`test` は元の値)、`package.json`(`dev:search`、`build` = `npm run typecheck && vite build && vite build --config vite.search.config.ts`)、`tsconfig.node.json`(`include` に 2 ファイル、`allowImportingTsExtensions: true`)、`.gitignore`(`dist-search/`・`vite.search.config.ts.timestamp-*`)、`.prettierignore`(`dist-search/`)、`Dockerfile`(ビルド段の `COPY` に `vite.search.config.ts`・`vite.shared.ts`、`npm run build` の説明コメント 2 行。配信段・Nginx・`.dockerignore` は不変)、`tests/support/setup.ts`(`configureSearchApiClient()` と `baseUrl` の `http://localhost/api/search/v1` への上書き)、`README.md`(コマンド一覧・Search の設定・ディレクトリ一覧・ビルドの出力・設定ファイル・Docker の節、`src/shared/api` の説明。E2E の範囲の表は未変更)
- `src/search/`: `index.html`、`main.ts`、`app/setupVuetify.ts`(Admin と同じ内容)・`app/router.ts`(`createSearchRouter(history?)`)・`app/App.vue`・`app/router.test.ts`、`pages/SearchPage.vue`(`<main><h1 class="sr-only">文書を検索</h1></main>`)、`api/client.ts`・`api/responseShapes.ts`・`api/index.ts`・`api/client.test.ts`・`api/responseShapes.test.ts`

## 判断・設計上の理由

1. **共通部分は `vite.shared.ts`**(`mergeConfig` は使わない)。Admin の設定に `mergeConfig` を重ねると `plugins` が連結されて二重になり、Admin の相対パスの `configFile` と Vitest 用の `test` も引き継ぐため。プラグインのインスタンスは設定ごとに作るので関数。Admin の `configFile` の文字列は相対 → 絶対パスになったが、Admin の root は `apps/web` なので解決先は同じ。
2. import は拡張子つき(`'./vite.shared.ts'`)。拡張子なしだと Vite が毎回「将来の既定の `configLoader: 'native'` では未対応」と警告するため。そのため `tsconfig.node.json` に `allowImportingTsExtensions`(`noEmit` なので可)。
3. `main.ts` の順序は `vuetify/styles` → `global.css` → `configureSearchApiClient()` → `setupVuetify` → ルーター → マウント(SFE 4.1。Vue Query はタスク 2)。
4. `client.ts` は Admin と同じ作り(45 秒の `createFetchWithTimeout`、`parseAs: 'json'`、`responseValidator`、形の検査の response interceptor、`toSearchApiError`)。`toSearchApiError` は `normalizeFetchError` を呼ぶだけだが、冪等の判定(`error.exists(toSearchApiError)`)のため別関数。204・205 は Admin と同じく `invalid_response`(設計書 5.3 に明記はないが「同じ仕組み」と解釈。生成クライアントは 204 に `{}` を成功として返すため)。
5. 公開口 `index.ts` は生成の Options 3 つ、スキーマ名の型 11、`configureSearchApiClient`、`isApiError`・`ApiError`。SDK 関数と `client` は出さない。SEP-02 の手書きの `infiniteQueryOptions` で `fetchDocument` が要るかはタスク 2 で判断。
6. ルーターの単体テスト 4 件を足した(catch-all のクエリ保持と `redirectedFrom` を固定)。
7. テストの補助は作らず、`client.test.ts` の中に小さな fetch の差し替えを置いた(`tests/support/search/` はタスク 2 の範囲。Admin の `fetchStub` を使うのは SR-1・SR-6 の考え方に反する)。

## 実機での確認

- **SFE-U-1 (a)**(HO-101 の (1)): `npm run dev:search` は 5174 で起動。`/search/` は 200(タイトル「文書を検索 - Loreley」)、`./main.ts` は `/search/main.ts` に書き換えられ 200。`/search/foo?x=1` も 200 で Search の HTML。`/search` は 404、`/` は 302。一時的な Playwright のスクリプトで、`/search/` に `main > h1.sr-only` と `.v-application` が 1 つずつ・コンソールエラー 0、`/search/foo?x=1&source=a&source=b` → `/search/?x=1&source=a&source=b` への置き換えを確認。`npm run build` で `dist/` と `dist-search/`(`index.html`・`assets/`)が出て `dist/` は消えない。`dist-search/index.html` のアセットは `/search/assets/index-*.js`・`.css`。ビルドの警告は以前からある Admin のチャンクサイズの警告だけ。→ **(c') に替える必要はない**
- **SFE-U-1 (b)**: Search のビルド後に Admin を `npx vite --force` で起動し依存の走査をやり直したが、警告・失敗なし(「Forced re-optimization」「dependencies optimized」だけ)。`/admin/` は描画され pageerror 0。**`optimizeDeps.entries` は変えていない**
- **キャッシュの分離**: 5173 と 5174 を同時に起動し両方を開いても、`node_modules/.vite/deps/_metadata.json`・`node_modules/.vite-search/deps/_metadata.json` の md5 は前後で不変。Admin の `--force` の後に Search を再起動しても `.vite-search` は作り直されない
- **SFE-U-9**(HO-101 の (5)、ローカル): `time npm run build` 48.5 秒(基準 41.5 秒から +7.0 秒。Admin の vite build 13.2 秒、Search の vite build 3.4 秒)
- **SFE-U-11 の参考**: `.sr-only` の h1 を Playwright の `isVisible()` は true と判定(フェーズ 5 で正式に確かめる)
- 開発サーバーは停止済み(`ps aux | grep vite` で該当なし、5173・5174 とも LISTEN なし)

## 検証(メインエージェントが再実行)

- `npm run build`(`dist/`・`dist-search/` を出力)・`lint`・`format:check` 成功
- Vitest 3432 件成功(3369 → +63。`client.test.ts` 30、`responseShapes.test.ts` 29、`router.test.ts` 4)
- `code-implementer` の変異確認: response interceptor を外す・90 秒にする・`parseAs: 'auto'`・冪等の判定を外す・`digest` を `object` に、のいずれもテストが失敗。`document_id` を `string|null` にする変異が残ったため null のケースを足して検出を確認
- `docker build -t loreley-web-foundation-check apps/web`: 成功(2 分 13 秒)。配信先 `/usr/share/nginx/html` は `50x.html`・`admin`・`index.html` で、Search はまだ配信されない(Q1 のとおり)。確認後にイメージを `docker rmi` で削除

## 採らなかった提案(test-reviewer の判断に委ねる)

- `search/main.ts` の起動順序のテスト(Admin の `src/main.test.ts` 相当)、`search/app/setupVuetify.test.ts`、公開口 `@/search/api` の export を固定するテスト、Search の応答の形の表と `openapi/search-v1.json` の契約テスト(Admin の `responseShapes.contract.test.ts` 相当)

## 次にやること

- フェーズ 5(ST-7 E2E の 2 つ目のプロジェクト)
