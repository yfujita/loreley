# 0002 作業プラン

- 日付: 2026-12-11
- 担当: planner(保存はメインエージェント)
- 入力: `0000-requirements-definition.md`、`0001-requirements-clarification.md`、SFE v0.1(3・4・5・9・11〜13・16・20.4 章)と v0.2(8・11・12.4・16・17 章、20.4)、A v0.9 の HO-96・HO-98・HO-101、F v0.9 の 3.2
- 承認: ユーザーの承認待ち

## 1. 目的とゴール

Search View の土台(SFE 16 章の ST-3〜ST-8)を `apps/web` に作る。タスク 2(画面の実装)にすぐ着手できる状態にする。

**完了条件(受け入れ基準)**

1. `npm run dev:search` で `http://localhost:5174/search/` に空の Search の画面が開く(`main` と `.sr-only` の `h1`「文書を検索」)。`/search/foo` は `/search/` に置き換わる。
2. `npm run build` が typecheck → Admin(`dist/`)→ Search(`dist-search/`)の順に成功する。
3. `lint`・`format:check`・`typecheck`・`gen:api:check`・`test`(Vitest)がすべて成功する。
4. ローカルの E2E(`tests/e2e/admin/`・`tests/e2e/infrastructure/`・`tests/e2e/search/`)が通る。
5. Admin の既存テスト(Vitest・E2E)が期待値を変えずに通る。`admin/api` → `shared/api` のテストの移動は許すが、移動の前後で件数と内容が変わらない。
6. `docker build apps/web` が成功する。Dockerfile の変更はビルド段の `COPY` への追加だけ。
7. 実機での確認(HO-101 の (1)(2)(3)(5)、SFE-U-1・3・5・9・11・13)の結果を作業記録と A v0.9 の HO-101 の状態欄に記録している。
8. 設計書の追従(A v0.9 の HO-96・HO-98・HO-101、F v0.9 3.2 の RF-19)が済んでいる。
9. code-reviewer・test-reviewer・document-reviewer・task-reviewer の Critical・Important が解消している。
10. PR の `ci-result` が成功している。

## 2. 確定事項・前提

### 確定事項(0001 から引き継ぐ)

- **Q1**: Dockerfile はビルド段の `COPY` に `vite.search.config.ts`(`vite.shared.ts` を作るならそれも)を足すだけ。配信段・Nginx・`.dockerignore` はタスク 4。`build` は「typecheck → Admin → Search」(SFE-P-6)。
- **Q2**: `src/search/` に作るのは `index.html`・`main.ts`、`app/App.vue`・`app/setupVuetify.ts`・`app/router.ts`(route 1 つと catch-all)、`pages/SearchPage.vue`(`main` と `.sr-only` の `h1` だけ)、`search/api` 一式(`generated/`・`client.ts`・`responseShapes.ts`・`index.ts`、単体テストつき)。`setupQuery.ts`・`queries`・`lib`・`components`・`assets` はタスク 2。
- **Q3**: 設計書は版を上げず同じ版で更新。A v0.9: HO-96・HO-98 を対応済み、HO-101 の状態欄に (1)(2)(3)(5) の結果、HO-96 の「実装タスクの最初のフェーズ」を「独立した土台のタスク(本タスク)」に直す。F v0.9: 3.2 の `StateBlock.vue` の行に `illustration` スロット(RF-19)。両文書の改訂履歴に「同一 v0.9 内の更新」の行。SFE 16 章は変えない。
- **軽微な事項(推奨案で決定)**: ESLint の `loreley/ignores` に `dist-search/`。Search のスモークの spec を 1 本(`tests/e2e/search/`)。SFE-U-11 で「表示」と見なされなければ `waitFor({ state: 'attached' })`。SFE-U-13 は仮のパスの `lintText` のテスト。E2E の範囲の表の正本は `apps/web/README.md`。ローカルの E2E は `admin/`・`infrastructure/`・`search/`、全件は PR の CI。

### 前提

- 比較基準は作業ブランチ作成時点の `main` の先端(作成時点で `fa86322`)。フェーズ 0 で SHA を記録し、すべてのレビューの基準にする。
- 専用ブランチ(例: `feature/search-view-foundation`)でフェーズごとにコミットする。別タスクの未コミットのファイル(`agent_tasks/20261209_improve_search_view_design/task_docs/`)はコミットに含めない。
- 共通の Vite 設定を `mergeConfig` で書くか `vite.shared.ts` に置くかは code-implementer が決める(SFE 3.2 で実装に委任)。方式と理由を作業記録に残す。
- 依存は追加しない(SFE 2 章)。`package-lock.json` は変わらない見込み。
- 型生成は `uv` が使えるローカルで実行する。

## 3. 影響範囲

| 区分 | ファイル |
| --- | --- |
| ST-3 | `apps/web/vite.search.config.ts`(新設)、必要なら `vite.shared.ts`(新設)、`vite.config.ts`(共通部分を読む形にする場合のみ。値は変えない)、`package.json`(`build`・`dev:search`)、`tsconfig.node.json`、`.gitignore`、`.prettierignore`、`Dockerfile`(ビルド段の `COPY` の追加だけ) |
| ST-4 | `openapi-ts.config.ts`、`scripts/gen-api.sh`、`scripts/gen-api-check.sh`、`openapi/search-v1.json`(生成物)、`src/search/api/generated/`(生成物)、`.prettierignore`、`eslint.config.js`(`GENERATED_DIR`)、`apps/api/src/loreley_api/search/openapi_export.py`(docstring だけ)、ルート `README.md` の「CI」、`apps/web/README.md`(`gen:api:check` の説明) |
| ST-5 | `src/shared/api/`(`fetchWithTimeout.ts`・`validateResponseBody`・`normalizeFetchError.ts`・`responseShape.ts` とテスト)、`src/admin/api/client.ts`、`src/admin/api/errors/toApiError.ts`、`src/admin/api/responseShapes.ts` とテスト、`src/shared/ui/statusMaps.ts`、`src/shared/theme/icons.ts`、`src/shared/ui/StateBlock.vue`(+テスト) |
| ST-6 | `eslint.config.js`(Search のゾーン、`MODULES`、SR-1〜10、R1・R3・R13・R15、`loreley/ignores` の `dist-search/`)、`tests/support/dependencyRules.test.ts`、`tests/support/dependencyMatrix.test.ts` |
| Search の入口(Q2) | `src/search/index.html`・`main.ts`・`app/App.vue`・`app/setupVuetify.ts`・`app/router.ts`・`pages/SearchPage.vue`・`api/client.ts`・`api/responseShapes.ts`・`api/index.ts` と各テスト |
| ST-7 | `playwright.config.ts`、`tests/support/shared/e2eServer.ts`、`tests/e2e/globalSetup.ts`、`tests/support/setup.ts`、`tests/e2e/search/`(スモーク 1 本)、`.claude/rules/e2e-testing.md`、`apps/web/README.md`(E2E の範囲の表、ポート 15174) |
| ST-8 | `.github/workflows/ci.yml`・`.github/scripts/ci_changes.py` は確認だけ(変えない見込み) |
| 設計書 | `docs/v0.x/system-design/api/api-base-design-v0.9.md`(改訂履歴、HO-96・98・101)、`docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-module-structure-v0.9.md`(改訂履歴、3.2 の `StateBlock.vue`) |

## 4. 調査フェーズ

**置かない。** 外部仕様は前タスクで調査済み(`agent_tasks/20261208_create_search_view_design/research/search-frontend-external-specs.md`(R3。Vite 8.3.8、vite-plugin-vuetify 2.1.3、Hey API 0.99.0、Playwright 1.65.1)・`search-view-build-and-codegen.md`(R1))。残る論点(SFE-U-1・3・5・9・11・13)は実機で確かめるもので、各実装フェーズの中で確認する。想定外の挙動で外部仕様の確認が要るときは、メインエージェントが `web-researcher` に依頼する(出力先 `research/{論点}.md`)。

## 5. 実装フェーズ

全フェーズ共通:

- 実装は `code-implementer`。依頼文でファイルの削除・コピーに `/bin/rm -f`・`/bin/cp -f` を使うよう指示する。開発サーバーを止めたら `ps` で残っていないことを確かめる。
- 各フェーズの終わりにメインエージェントが検証を再実行する(報告だけに頼らない)。
- 各フェーズの終わりに作業記録と `STATUS.md` を更新し、コミットする。
- コマンドは `apps/web` で実行する。

### フェーズ 0: 準備と基準値の測定(メインエージェント)

- ブランチを作り、基準の SHA を記録する。`npm ci`。
- 基準値: `time npm run build`(SFE-U-9 の比較元)、`time npx playwright test tests/e2e/admin/ tests/e2e/infrastructure/`(SFE-U-5 の比較元)。直近の `main` の CI の E2E 4 シャードと `web` ジョブの所要時間を `gh run view` で控える。
- ポート 5174・15173・15174 が空いていることを確かめる。
- **完了条件**: 基準の SHA と基準値を作業記録に書いている。

### フェーズ 1: ST-5 `shared/` の見直し

- **依存**: フェーズ 0
- **作業**
  - SFE 12.1 の表のとおりに `fetchWithTimeout`・`validateResponseBody`・`isAbortError`・`isTimeoutError`・共通の正規化・`findShapeProblem` 系を `src/shared/api/` へ移す。
    - `fetchWithTimeout` はタイムアウトの値を引数(メソッドから値を返す関数)で受ける。Admin は 45 秒と 90 秒を渡す。
    - Admin の `toApiError` は `InvalidPathParamError`・`URIError` を先に判定してから共通の関数を呼ぶ。
    - `RESPONSE_SHAPES`・`pathParams`・`describeError`・`errorTable` は `admin/api` に残す。
  - 移した関数のテストを `src/shared/api/*.test.ts` へ移す。Admin 固有のテストは残す。
  - `statusMaps.ts` に `document`(値は DS v0.3 4.1 と UI 仕様)。`icons.ts` に `mdiChevronUp`・`mdiMagnify`。
  - `StateBlock.vue` に名前付きスロット `illustration`(既定は今のアイコン)。`StateBlock.test.ts` に (1) スロットなしの DOM が今と同じ、(2) スロットで中身が差し替わる、のテストを足す。
- **完了条件**: `@/admin/api` の公開口と `configureApiClient` の振る舞いが不変。Admin の既存テストが期待値を変えずに通る。移したテストの件数が移動前と一致。
- **検証**: `npm run typecheck && npm run lint && npm run format:check && npm test`、`npx playwright test tests/e2e/admin/ tests/e2e/infrastructure/`(`src/shared/**` を変えるため)。

### フェーズ 2: ST-4 型生成

- **依存**: フェーズ 0(フェーズ 1 と独立だが順に進める)
- **作業**
  - `openapi-ts.config.ts` を `defineConfig([admin, search])` に(Admin は今の値のまま、Search は `infiniteQueryOptions: false`、`LORELEY_GEN_OUT` の扱いは Admin と同じ)。
  - `gen-api.sh` に Search の書き出し、`gen-api-check.sh` に `src/search/api/generated` の `diff -r`。
  - `npm run gen:api` で `openapi/search-v1.json` と `src/search/api/generated/` を作りコミット。
  - `.prettierignore` に 2 つ。`eslint.config.js` の `GENERATED_DIR` を Admin と Search の 2 つに(`sourceZone` の `ignores` と `loreley/ignores` の両方)。
  - `openapi_export.py` の docstring(HO-98)。ルート `README.md` の「CI」と `apps/web/README.md` の `gen:api:check` の説明。
- **実機での確認(SFE-U-3、HO-101 の (2))**: 生成物の実物で、SDK と Options の名前(`searchDocuments`・`fetchDocument`・`listSearchSources` と各 `*Options`)、`client.gen.ts` の `baseUrl` が `/api/search/v1`、`queryFn` が `signal` を `fetch` に渡すこと、を作業記録に書く。類推と違えばタスク 2 へ申し送る。
- **完了条件**: `gen:api:check` が通る。Admin の生成物に差分がない(`git diff --stat src/admin/api/generated openapi/admin-v1.json` が空)。
- **検証**: `npm run gen:api:check && npm run typecheck && npm run lint && npm run format:check`、`cd apps/api && uv run ruff check src/loreley_api/search/openapi_export.py`。E2E は実行しない(Admin の生成物に差分がないことで代える。差分が出たら `admin/` 全体を実行)。

### フェーズ 3: ST-6 ESLint のゾーンと依存ルールのテスト

- **依存**: フェーズ 2(`GENERATED_DIR`)
- **作業**
  - SFE 13.3 のとおりにゾーンを足す: `search-api`・`search-lib`・`search-queries`・`search-composables`・`search-components`(`.vue` は `vuetify: 'any'`)・`search-pages`・`search-app-setup-vuetify`(`vuetify: 'setup'`)・`search-app`・`search-main`(`vuetify: 'main'`)。
  - `MODULES` に `@/search/*`。SR-1〜10(SR-1 は Admin 側と Search 側の両方、SR-6 は `tests/support/search` と `tests/support/admin` の間)。R1・R3・R13・R15 の文言(R3 に `'/api/search/v1'`)。`loreley/ignores` に `dist-search/`。
  - `dependencyRules.test.ts`・`dependencyMatrix.test.ts` に Search のゾーンの行を足す。
  - SFE-U-13: `lintText` で仮のパス `src/search/components/X.vue` から `@/search/assets/mascot/x.jpg` を import しても拒否されないことのテスト。拒否されるならゾーンの許可を足す。
- **完了条件**: 規則ごとに「違反を拒否」「許可を通す」の両方のテストがある。SFE 11 章の全ディレクトリが仮のパスのテストで `loreley/zone/unclassified` にならない。
- **検証**: `npm run lint && npm test`(E2E は不要)。

### フェーズ 4: ST-3 Search のビルドと入口、`search/api`

- **依存**: フェーズ 1・2・3
- **作業**
  - `vite.search.config.ts`(共通部分は 1 か所。値は SFE 3.2 の表。`root`・`outDir`・`cacheDir`・`styles.configFile` は設定ファイルからの絶対パス)。
  - `package.json`: `build` を `npm run typecheck && vite build && vite build --config vite.search.config.ts` に、`dev:search` を追加。
  - `tsconfig.node.json` の `include`、`.gitignore`・`.prettierignore` に `dist-search/`、Dockerfile のビルド段の `COPY`(Q1)。
  - `src/search/`(Q2 の範囲): `index.html`(SFE 3.3、ファビコンは Admin の複製)、`main.ts`(SFE 4.1 の 1・2 と `setupVuetify`・ルーター。`VueQueryPlugin` はタスク 2)、`app/setupVuetify.ts`(Admin と同じ)、`app/router.ts`(`createWebHistory(import.meta.env.BASE_URL)`、route は `search`・`/`、catch-all は `{ path: '/', query: to.query }` に置き換え)、`app/App.vue`、`pages/SearchPage.vue`(`main` と `<h1 class="sr-only">文書を検索</h1>`)。
  - `search/api`(SFE 5.3): `client.ts`(`configureSearchApiClient`。冪等、45 秒、`parseAs: 'json'`、`responseValidator`、形の検査の interceptor、`toSearchApiError`)、`responseShapes.ts`(SEP-01・02・03)、`index.ts`。
  - 単体テスト: 冪等、3 SEP の形の検査(満たす・満たさない)、Nginx の HTML・空の本文・`AbortError` の扱い(SFE 9.1)。
  - `tests/support/setup.ts` で `configureSearchApiClient()` を呼び、`baseUrl` を絶対 URL に上書き。
  - ルーターの単体テストの要否は code-implementer に任せる(catch-all はフェーズ 5 の E2E で必ず確かめる)。
- **実機での確認**
  - SFE-U-1 (a): `dev:search` で `/search/` が開く、`/search/foo?x=1` が `/search/?x=1` に置き換わる、`npm run build` で `dist-search/index.html`・`dist-search/assets/` が出て `dist/` が消えない。
  - SFE-U-1 (b): Search のビルド後に Admin の `npm run dev` で `/admin/` を開き、依存の走査の警告・失敗がないか。出たら Admin の `optimizeDeps.entries` を `index.html` に限るなどで対処し、Admin の設定の変更として作業記録に明記する。
  - 開発サーバーを 2 つ(5173・5174)同時に起動しても互いのキャッシュを作り直さない。
  - SFE-U-9(HO-101 の (5)): `time npm run build` をフェーズ 0 と比べる。
  - (a) で問題が出て SFE 3.2 の (c') に替える必要があれば設計の変更になるので、実装を止めてユーザーに確認する。
- **完了条件**: 受け入れ基準 1・2・6。
- **検証**: `npm run build && npm run lint && npm run format:check && npm test`、`docker build -t loreley-web-foundation-check apps/web`(確認後 `docker rmi`)。

### フェーズ 5: ST-7 E2E の 2 つ目のプロジェクト

- **依存**: フェーズ 4
- **作業**
  - `e2eServer.ts` に `E2E_SEARCH_PORT`(15174)・`E2E_SEARCH_BASE_URL`(`http://localhost:15174/search/`)。
  - `playwright.config.ts`: Admin の `chromium` に `testIgnore: '**/tests/e2e/search/**'`(名前・その他は不変)。`search-chromium`(`testDir` は `tests/e2e/search`、`baseURL` 明示)。`webServer` を配列にして Search の要素(`dev:search -- --port 15174 --strictPort`、`reuseExistingServer: false`、`LORELEY_DEV_API_TARGET=http://127.0.0.1:1`)。トップレベルの `use.baseURL` は Admin の値を保つ。
  - `globalSetup.ts` を、`config.projects[0]` 前提から、2 つの定数(Admin と Search)のサーバーを温める形に。
  - `tests/e2e/search/` にスモーク 1 本(画面が開く、`h1`「文書を検索」が DOM にある、`/search/foo` が `/search/` に `replace`)。`tests/support/shared/` の共通部品を使ってよい。
  - SFE-U-11: `.sr-only` の `h1` を `toBeVisible()`・`waitFor({ state: 'visible' })` で試し、「表示」と見なされなければ `globalSetup` と spec を `state: 'attached'` に。結果を作業記録に書く。
  - `.claude/rules/e2e-testing.md`: 題名の「(Admin View)」をやめる、構成に `tests/e2e/search/`・`tests/support/search/`、「Admin の E2E だけでも Search の開発サーバー(15174)が起動する」、ポートを 15173・15174 に、抜粋に Search の行。
  - `apps/web/README.md`(正本)の E2E の範囲の表: `src/search/**`・`tests/e2e/search/`・`tests/support/search/`・`vite.search.config.ts` の行と「全件」の行への追記。前提(ポート 15174)と Search の開発サーバーの説明。
- **実機での確認(SFE-U-5 のローカル分)**: `time npx playwright test tests/e2e/admin/ tests/e2e/infrastructure/ tests/e2e/search/` をフェーズ 0 と比べる。
- **完了条件**: `--list` で Admin の件数がフェーズ 0 と同じ・Search が 1 件以上。Admin の spec が `search-chromium` に、Search の spec が `chromium` に入らない。
- **検証**: `npx playwright test --list`、`npx playwright test tests/e2e/admin/ tests/e2e/infrastructure/ tests/e2e/search/`、`npm run lint && npm run format:check && npm test`。

### フェーズ 6: ST-8 の確認とローカルでの総合検証(メインエージェント)

- **依存**: フェーズ 5
- **作業**
  - `ci.yml`・`ci_changes.py` を読み、変更が要らないことを確かめる(`apps/web/**` の変更で `web`・`openapi`・`e2e`・`it (api)`・`admin-real-backend` が動く、`web` ジョブの `npm run build` が Search も作る、E2E の各シャードが 2 つの開発サーバーを起動する、`timeout-minutes`(e2e 30 分・web 20 分)の余裕はフェーズ 9 の実測で判断)。
  - 品質ゲートを通しで実行: `npm run gen:api:check && npm run typecheck && npm run lint && npm run format:check && npm test && npm run build`、最後にフェーズ 5 と同じ範囲の E2E。
- **完了条件**: 受け入れ基準 1〜6。ST-8 の確認結果と検証のコマンド・件数・結果を作業記録に書く。

## 6. レビューフェーズ

### フェーズ 7: コードとテストのレビュー(`code-reviewer` と `test-reviewer` を並列)

- **依存**: フェーズ 6
- **対象**: 基準の SHA から HEAD までの `apps/web/**` と `openapi_export.py` の差分(変更ファイルの一覧を依頼文に明記)。生成物(`src/search/api/generated/`・`openapi/search-v1.json`)は中身をレビューせず `gen:api:check` で代える。
- **渡す文脈**: `0000`・`0001`・本プラン・各フェーズの作業記録・SFE v0.1 と v0.2 の該当章。
- **観点**
  - code-reviewer: Admin の振る舞いの不変(移動の等価性、タイムアウトの値の受け渡し、`toApiError` の判定の順)、Vite の設定の絶対パス、ESLint のゾーンの漏れ、`globalSetup` と `testIgnore`、Dockerfile の変更が `COPY` だけ。
  - test-reviewer: 移したテストの件数と内容の等価性、依存ルールのテストの拒否と許可の両方、`search/api` の形の検査の網羅、スモークの E2E の妥当性。
- **注意**: test-reviewer の変異確認の間は E2E・結合テストを実行しない。依頼文で `/bin/rm -f`・`/bin/cp -f` を指示する。
- **web-ui-reviewer は省略する。** 理由: (1) Search の画面は視覚的に隠した `h1` と空の `main` だけで、見た目の確認対象がない(デザインの実装と web-ui-reviewer はタスク 2)。(2) Admin への見た目の変更は `StateBlock` の既定のスロットだけで DOM は変わらない前提。`StateBlock.test.ts` と Admin の E2E(`admin/` 全体)で確かめる。(3) `icons.ts`・`statusMaps.ts` は行の追加だけ。
- **完了条件**: 両方が「指摘なし」、または Critical・Important が解消。

### フェーズ 8: 設計書・規約の追従と文書のレビュー

- **依存**: フェーズ 7
- **担当**: メインエージェントが直接書く(表の状態欄と 1 行の追記が中心で、新しい設計判断を含まない)。
- **作業**
  - A v0.9: HO-96・HO-98 を「対応済み(本タスク。PR 番号)」に。HO-96 の「Search View の実装タスクの最初のフェーズ」を「独立した土台のタスク `20261208_implement_search_view_1_foundation`(ユーザー判断。2026-12-08)」に。HO-101 の状態欄に (1)(2)(3)(5) の結果((3) の CI のシャードの時間は「CI の実測は PR で」と仮置きし、フェーズ 9 で埋める。(4)(6) は未対応のまま「タスク 2」)。改訂履歴に「同一 v0.9 内の更新」の行。
  - F v0.9: 3.2 の `StateBlock.vue` の行に `illustration` スロット(既定は今のアイコン、Search が顔を入れる、SFE v0.2 12.4、RF-19)。改訂履歴に行。
- **document-reviewer**: 対象は A v0.9 と F v0.9 の差分、`.claude/rules/e2e-testing.md`・`apps/web/README.md`(フェーズ 5)、ルート `README.md` の「CI」。観点は規約と README の正本の食い違い、HO の記述と SFE・実際の結果の整合。エージェントが従う規約(E2E の範囲)の変更を含むため省略しない。
- **完了条件**: 「指摘なし」、または Critical・Important が解消。

### フェーズ 9: PR と CI(メインエージェント)

- **依存**: フェーズ 8
- **作業**
  - PR を作る(マージはユーザー)。`ci-result` の成功を確かめる。
  - SFE-U-5(HO-101 の (3)): E2E 4 シャードと `web` ジョブ(SFE-U-9 の CI 分)の所要時間を `gh run view` で取り、フェーズ 0 と比べて `timeout-minutes` の余裕を評価する。余裕が少ない(目安: 最長のシャードが 30 分の 7 割超)なら `ci.yml` の変更が要るかをユーザーに確認する。
  - 結果で A v0.9 の HO-101 (3) を埋め、作業記録に書いて追加のコミットを push し、CI の再成功を確かめる。
  - 失敗時は README の「CI」の手順でログと成果物を調べ、該当フェーズに戻って直す。
- **完了条件**: 受け入れ基準 7・10。

## 7. レビュー指摘への対応

- **Critical / Important**: code-implementer が直す(文書はメインエージェント)。同じ観点で再レビュー。直した範囲に対応する検証(Vitest・lint・E2E の該当範囲)をやり直す。
- **Suggestion / Nitpick**: 対応するかを判断し、判断と理由を作業記録に書く。設計の変更を伴うものはユーザーに確認する。
- 「指摘なし」か Critical・Important が解消するまでレビューフェーズを完了にしない。

## 8. タスクレビューフェーズ

### フェーズ 10: `task-reviewer` による工程全体のレビュー

- **含める理由**: 実装フェーズが複数あり、Admin の共有コードの移動・CI・Dockerfile・規約にまたがるため。
- **順序**: フェーズ 7〜9 のレビューが完了し、作業記録をすべて書いてから。
- **渡す文脈**: タスクディレクトリ全体、基準の SHA、PR 番号。
- **観点**: 要件(0000・0001)・プラン・作業記録・実際の差分の整合、受け入れ基準 1〜10、実機での確認の記録の十分さ、申し送りの漏れ(タスク 2・タスク 4)。
- **対応**: Critical・Important は該当フェーズに戻して直し再レビュー。Suggestion・Nitpick は判断を作業記録に。解消するまで完了にしない。

## 9. テスト方針

| 対象 | 方法 |
| --- | --- |
| `shared/api` への移動 | 移したテストの件数が同じ。Admin の `client`・`toApiError` のテストが期待値を変えずに通る。`admin/` 全体と `infrastructure/` の E2E |
| `StateBlock` のスロット | スロットなしの DOM が今と同じ。スロットで中身が差し替わる(Vitest) |
| `search/api` | 冪等。3 SEP の形の検査の満たす・満たさない。HTML・空の本文・`AbortError`(Vitest、`fetch` を差し替え) |
| 依存ルール | `dependencyRules`・`dependencyMatrix` に Search のゾーン。SR-1〜10、R1・R3・R13・R15、SFE-U-13 の `lintText` |
| 型生成 | `gen:api:check`(ローカルと CI)。Admin の生成物に差分がない |
| ビルドと開発サーバー | `npm run build`(`dist/`・`dist-search/`)、`docker build`、SFE-U-1 (a)(b)(手動) |
| E2E | ローカルは `admin/`・`infrastructure/`・`search/`。全件(4 シャード)は PR の CI |
| 実バックエンドのスモーク | ローカルでは原則実行しない。CI の `admin-real-backend` で確かめる(Dockerfile の `COPY` の変更が効く)。ローカルで実行する場合はポート(9200 など)の空きを確かめる |

### 実機での確認の記録先

| 項目 | フェーズ | 記録先 |
| --- | --- | --- |
| HO-101 (1) / SFE-U-1 (a)(b) | 4 | フェーズ 4 の作業記録 → A v0.9 の HO-101 |
| HO-101 (2) / SFE-U-3 | 2 | フェーズ 2 の作業記録 → HO-101 |
| HO-101 (3) / SFE-U-5 | 5(ローカル)・9(CI) | 各作業記録 → HO-101(フェーズ 9 で埋める) |
| HO-101 (5) / SFE-U-9 | 4(ローカル)・9(CI の `web`) | 同上 |
| SFE-U-11 | 5 | フェーズ 5 の作業記録(タスク 2 への申し送りを含む) |
| SFE-U-13 | 3 | フェーズ 3 の作業記録と `dependencyRules.test.ts` |

## 10. リスクと対策

| リスク | 対策 |
| --- | --- |
| ポートの衝突(E2E は 15173・15174、開発サーバーは 5174。`strictPort`・再利用なしで固定) | 実行前に `lsof -i :<port>` で確かめる。使用中なら止めずに使用元をユーザーに報告。E2E は同時に 1 本だけ |
| 結合テストと実バックエンドのスモークは 9200・8000・8001 で固定。別プロジェクトの Fess が 9200 を使うことがある | 本タスクではローカルで原則実行せず CI に任せる。実行する場合も他のコンテナを止めない |
| Admin の E2E だけでも Search の開発サーバーが起動する(配列の `webServer`) | 規約と README に書く。フェーズ 5 で `admin/` 単独の実行も試す |
| `testIgnore` の照合がチェックアウト先の絶対パスの `search` を拾う | `'**/tests/e2e/search/**'` を使う(SFE 9.2)。`--list` で Admin の件数がフェーズ 0 と同じことを確かめる |
| `shared/api` への移動で Admin の振る舞いが微妙に変わる(タイムアウトの値、中断の伝搬) | テストの期待値を変えずに移す。code-reviewer で等価性を重点的に見る。`admin/` 全体の E2E |
| Admin の開発サーバーが `dist-search/index.html` を走査する(SFE-U-1 (b)) | フェーズ 4 で確かめる。問題が出たら `optimizeDeps.entries` で対処し記録 |
| `build` が 2 回になり、E2E の開発サーバーも増えて CI の時間が延びる | フェーズ 0・4・5・9 で実測。余裕が少なければユーザーに確認 |
| Dockerfile の `COPY` の漏れで `admin-real-backend` と Docker のビルドが壊れる | フェーズ 4 で `docker build` を実行 |
| サブエージェントの対話用エイリアス(`rm -i`・`cp -i`)で止まる | 依頼文で `/bin/rm -f`・`/bin/cp -f` を指示。停止後に `ps` で開発サーバーが残っていないか確かめる |
| test-reviewer の変異確認と E2E の並行実行 | 変異確認の間は E2E・結合テストを実行しない |
| 別タスクの未コミットのファイルが PR に混ざる | コミット時にパスを指定。PR の差分の一覧を確かめる |
| ロールバック | フェーズごとのコミットなので `git revert` でフェーズ単位に戻せる。配信は変えないので本番の挙動への影響はない |

## 11. 未解決事項・申し送り

- **タスク 2 へ**: 本タスクで作った範囲(Q2。要件定義に書き足すかはユーザーに伝える)、SFE-U-3 で分かった生成物の名前、SFE-U-11 の結果(`globalSetup` で待つ対象を入力欄に替えるか)、残る HO-101 の (4)(6)。
- **タスク 4 へ**: ST-2 のうちビルド段の `COPY` は本タスクで済んだこと。残りは配信段、`.dockerignore` の `dist-search/`、Nginx、`/` の行き先。
- フェーズ 9 の実測次第で `ci.yml` の `timeout-minutes` の見直しをユーザーに確認する。
- 実測の結果次第でユーザーに確認する分岐: フェーズ 4 で SFE 3.2 の (c') に替える必要が出た場合、フェーズ 9 で `timeout-minutes` の余裕が少ない場合。

## 主要な判断

- ST-5 → ST-4 → ST-6 → ST-3 と Search の入口 → ST-7 の順。ESLint のゾーン(ST-6)を `src/search/` の実ファイルより先に入れ、各フェーズの終わりに lint が通る状態を保つ(どのゾーンにも入らないファイルは `loreley/zone/unclassified` で lint が失敗するため)。
- Vitest の setup で `configureSearchApiClient()` を呼ぶ処理(ST-7 の一部)は、`search/api` の単体テストに要るのでフェーズ 4 に入れる。
- `VueQueryPlugin` と `setupQuery.ts` は Q2 の範囲外なのでタスク 2(`main.ts` はタスク 2 で 1 行増える)。
- 設計書の追従はメインエージェントが直接書き、document-reviewer は実施する。web-ui-reviewer は省略、task-reviewer は含める。
- HO-101 (3) の CI の実測は PR 作成後にしか取れないので、フェーズ 9 で A v0.9 に追加のコミットをする。
