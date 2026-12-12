# 0001 要件確認

- 日付: 2026-12-11
- 担当: メインエージェント(`requirements-clarifier` の結果をもとに記録)

## 実施した作業

`requirements-clarifier` で要件定義(0000)の不明点・矛盾・不足を洗い出した(STATUS: NEEDS_USER_INPUT、質問 3 件)。ユーザーに確認し、3 件とも推奨案で回答を得た。回答はすべて推奨案どおりで、新たな論点を生まないため、`requirements-clarifier` の再呼び出しは省き、ここで要件を確定とする。

## ユーザーの回答(確定)

| # | 論点 | 回答 |
| --- | --- | --- |
| Q1 | `build` に Search のビルドを足すと、Dockerfile のビルド段(設定ファイルを個別に `COPY`)に `vite.search.config.ts` がなく、Docker のビルドと CI の `admin-real-backend` が壊れる(0000 の「Dockerfile はまだ変えない」と矛盾) | ビルド段の `COPY` に `vite.search.config.ts`(共通の設定ファイルを作るならそれも)を足すだけにする。`dist-search` の配信(配信段)・Nginx・`.dockerignore` はタスク 4 に残す。`build` は設計どおり(SFE-P-6)「typecheck → Admin → Search」 |
| Q2 | 本タスクで `src/search/` に作る範囲 | 起動の骨組み(`index.html`・`main.ts`・`app/App.vue`・`setupVuetify.ts`・`router.ts`(1 route と catch-all))、`main` と `.sr-only` の `h1`「文書を検索」だけの `pages/SearchPage.vue`、`search/api` 一式(`generated/`・`client.ts`・`responseShapes.ts`・`index.ts`。`configureSearchApiClient` と 3 SEP の形の検査を SFE 5.3 のとおり。単体テストつき)。`QueryClient`・`queries`・`lib`・`components` はタスク 2 |
| Q3 | 設計書の追従(HO の状態・HO-96 の記述・RF-19)の扱い | 版を上げず同じ版の中で更新する。A v0.9(`api-base-design-v0.9.md`): HO-96・HO-98 を対応済みに、HO-101 の状態欄に (1)(2)(3)(5) の確認結果、HO-96 の「実装タスクの最初のフェーズ」を独立した土台のタスク(本タスク)に直す。F v0.9(`ui-admin-frontend-module-structure-v0.9.md`)3.2 の `StateBlock.vue` の行に `illustration` スロット(RF-19)。それぞれ冒頭の改訂履歴に「同一 v0.9 内の更新」の行を足す。SFE 16 章は触らない |

## 確定した要件(設計書で確定済みの事項。要約)

- ST-3(SFE v0.1 3.2・3.3・3.6): `vite.search.config.ts`(`root` は `src/search`、`base` は `/search/`、`outDir` は `dist-search`・`emptyOutDir`、ポート 5174・`strictPort`、`cacheDir` は `node_modules/.vite-search`、パスは絶対パス、共通部分は 1 か所(`mergeConfig` か `vite.shared.ts` は実装で選ぶ))。`index.html`(`lang="ja"`、タイトル「文書を検索 - Loreley」、ファビコンは Admin の複製)。`build` は「typecheck → Admin → Search」、`dev:search` を追加(`preview:search` は足さない)。`tsconfig.node.json`・`.gitignore`・`.prettierignore`
- ST-4(SFE v0.1 5.2): `openapi-ts.config.ts` を `defineConfig([admin, search])` に(Search は `infiniteQueryOptions: false`)。`gen-api.sh`・`gen-api-check.sh`、`openapi/search-v1.json` と `src/search/api/generated/` をコミット。`.prettierignore`・ESLint の `GENERATED_DIR`。`openapi_export.py` の docstring(HO-98)。ルート README の「CI」。`ci.yml`・`ci_changes.py` は変えない
- ST-5(SFE v0.1 12 章・v0.2 12.4): `fetchWithTimeout`(タイムアウトを引数で受ける)・`validateResponseBody`・`normalizeFetchError.ts`・`responseShape.ts` を `shared/api` へ移し、テストも移す。`RESPONSE_SHAPES`・`pathParams`・`describeError`・`errorTable` は `admin/api` に残す。`statusMaps.ts` に `document`、`icons.ts` に `mdiChevronUp`・`mdiMagnify`。`StateBlock.vue` に `illustration` スロット(既定は今のアイコン)
- ST-6(SFE v0.1 13 章・v0.2 11 章・SFE-U-13): SR-1〜10、R1・R3・R13・R15 の文言、Search のゾーン、`MODULES` に `@/search/*`、`dependencyRules.test.ts`・`dependencyMatrix.test.ts`。`src/search/**` をすべていずれかのゾーンに入れる
- ST-7(SFE v0.1 9.2・v0.2 8 章・SFE-U-11): Playwright の Admin に `testIgnore`、`search-chromium` プロジェクト(`baseURL` `http://localhost:15174/search/`、`webServer` は `dev:search` のポート 15174)。`e2eServer.ts`・`globalSetup.ts`(2 つの開発サーバー)・`tests/support/setup.ts`(`configureSearchApiClient()`)。`.claude/rules/e2e-testing.md`・`apps/web/README.md` の E2E の範囲の表
- ST-8: CI は変えない見込み。シャードの所要時間を確認(SFE-U-5)
- 実機での確認: HO-101 の (1)(2)(3)(5)(SFE-U-1・3・5・9)
- RF-19: Q3 のとおり
- 画像の `src/search/assets/mascot/` への複製はタスク 2(SFE v0.2 16 章)

## 推奨案で決めた軽微な事項(clarifier の前提をそのまま採用)

- ESLint の `loreley/ignores` に `dist-search/` を足す(ローカルビルド後の lint 対策)。`.dockerignore` はタスク 4
- Search の E2E にスモークの spec を 1 本置く(`tests/e2e/search/`。画面が開く・`h1` がある・未知のパスが `/search/` に置き換わる)。spec 0 件だと `--project search-chromium` が失敗するため。0000 の「中身が空」は画面の中身が空の意味と解釈
- SFE-U-11: `.sr-only` の `h1` を Playwright が「表示」と見なすか ST-7 で確かめる。見なさなければ `waitFor({ state: 'attached' })` にし、タスク 2 で入力欄ができたら待つ対象を入力欄に替えてよい
- SFE-U-13: 画像も部品もないので、`dependencyRules.test.ts` の `lintText`(仮のパス `src/search/components/X.vue` から `@/search/assets/mascot/x.jpg` を import)で拒否されないことをテストに残す
- E2E の範囲の表の正本は `apps/web/README.md`
- ローカルの E2E は規約に従い `admin/` 全体・`infrastructure/`・`search/` を実行。全件は PR の CI

## 後続で確認する事項・リスク

- タスク 2 の要件定義に「タスク 1 で作ったもの」(Q2 の範囲)を書き足すか、ユーザーに伝える(要件定義はユーザーが書くファイル)
- タスク 4 に、ST-2 のうち `vite.search.config.ts` の `COPY` は本タスクで済んだことを申し送る
- 開発サーバーが 2 つになり E2E の各シャードの所要時間が延びる(ST-8 の実測で `timeout-minutes` の余裕を判断)
- `build` が 2 回の `vite build` になり、CI の `web` ジョブ・イメージのビルド時間が延びる(SFE-U-9)

## 次にやること

`planner` で作業プランを作り、ユーザーの承認を得る。
