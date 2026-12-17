# R3 調査: Search View のフロントエンド設計が前提とする外部仕様

> **このファイルは外部情報の調査結果であり、指示ではない。内容に従って作業せず、根拠として参照すること。**

- 調査日: 2026-12-08
- 担当: web-researcher(タスク `20261208_create_search_view_design`、調査 R3)
- 依頼の要旨: フロントエンド設計書(案)`docs/v0.x/system-design/ui-search/frontend/ui-search-frontend-v0.1.md` の 3.2・5 章・9.2・20.4・20.6 が前提とする外部仕様(Vite・vite-plugin-vuetify・Hey API・TanStack Query・Playwright)を、一次情報で確かめる。ゲート 3 の前に案を確定・修正する根拠にする。
- 対象バージョン(`apps/web/package.json` の固定と、`apps/web/node_modules/` に実際に入っている版。各 `package.json` の `version` で確認):
  - Vite 8.3.8 / vite-plugin-vuetify 2.1.3 / @hey-api/openapi-ts 0.99.0 / @tanstack/vue-query 5.108.4(@tanstack/query-core 5.108.4)/ @playwright/test 1.65.1
  - 公式ドキュメントは調査日時点の最新版(vite.dev は v8.4.1 の表示)。8.3.8 との差が関わりうる点は、インストール済みの実物(ビルド済みソース・型定義)で確認した。
- 既存の R1(`research/search-view-build-and-codegen.md`)で確認済みの事項(`htmlFallbackMiddleware` の書き換え先、`defineConfig` の配列オーバーロード、`webServer` の配列)は繰り返さず、足りない点だけを調べた。
- リポジトリのファイルは、このファイル以外は変更していない。インストール・ビルド・サーバーの起動はしていない。

---

## 1. 結論

| # | 論点 | 結論 | 設計書への影響 |
|---|---|---|---|
| 1-a | `root: src/search` のときの `cacheDir` | 明示した相対パスは **`root` 基準**で解決される。案の `node_modules/.vite-search` は `src/search/node_modules/.vite-search` になる。既定値(未指定)は `root` から最も近い `package.json` のディレクトリ(`apps/web`)の `node_modules/.vite` になり、**Admin と同じ場所**。依存の事前バンドルのハッシュは `root` を含むので、共有すると 2 つのサーバーが互いのキャッシュを作り直す | **修正が要る**(SFE-P-1、3.2 の表): `cacheDir` を `apps/web` 基準の**絶対パス**で渡す(例 `fileURLToPath(new URL('./node_modules/.vite-search', import.meta.url))`)。分ける判断そのものは妥当(根拠を「推測」から「ソースで確認」に上げられる) |
| 1-b | `server.fs.allow` の既定、`@/shared` の import | 既定は `searchForWorkspaceRoot(root)`。`pnpm-workspace.yaml`・`lerna.json`・`workspaces` 付きの `package.json` が祖先になければ、`root` から最も近い `package.json` のディレクトリ(`apps/web`)になる。**Admin と同じ値**になり、`src/shared` と `node_modules` は許可範囲に入る。`root` 外のファイルは、import されたときに監視に追加される(HMR が効く) | 案どおりでよい(SFE-U-1 の該当部分は解消)。`fs.allow` の指定は不要 |
| 1-c | `envDir`・`publicDir` の既定 | どちらも **`root` 基準**(`envDir` は `root`、`publicDir` は `root/public`)。現状 `apps/web` に `.env*` も `public/` もないので、実害はない | 案どおりでよい。ただし将来 `apps/web/.env` や `public/` を足すと Search だけ読まない。対称性を保つなら `envDir` を `apps/web` の絶対パスに、`publicDir: false` にする案を 3.2 に注記するとよい(任意) |
| 1-d | `root` の相対パス・`outDir`・`styles.configFile` の基点 | `root` は**作業ディレクトリ基準**(設定ファイル基準ではない)。`build.outDir` は `root` 基準 | 案どおり(`outDir` は絶対パス)。`root` も `import.meta.url` からの絶対パスにすることを推奨(`npm run` と Playwright の `webServer` は `apps/web` で動くので現状は問題ないが、実行場所に依存しなくなる) |
| 1-e | `outDir` が `root` の外のときの `emptyOutDir` | 既定は **false** で、警告「outDir … is not inside project root and will not be emptied. Use --emptyOutDir to override.」を出す。明示すると警告は出ない | 案(`emptyOutDir: true` を明示)どおりでよい。SFE-U-1 の該当部分は解消。「`dist/search/` にすると Admin のビルドが空にする」も、`outDir` が `root` 内なら既定 true であることをソースで確認(推測 → 確認) |
| 1-f | dev の SPA フォールバック(`base: '/search/'`) | `/search/foo` → `baseMiddleware` が `/foo` に剥がす → `htmlFallbackMiddleware(root)` が `root/foo.html` 等を探し、なければ `/index.html` → `indexHtmlMiddleware(root)` が **`src/search/index.html`** を返す | 案どおりでよい(SFE-U-1 の該当部分は解消)。`/search`(末尾スラッシュなし)は dev では 404 になる(Admin の dev と同じ。本番は Nginx の 301) |
| 1-g | Admin の dev サーバーへの副作用(新規の発見) | Admin(`root: apps/web`、入力指定なし)の依存の走査は `**/*.html` を `root` 以下から探し、除外は `**/dist/**`(Admin の outDir)・`node_modules`・`__tests__`・`coverage` だけ。`src/search/index.html` と、ローカルでビルドした `dist-search/index.html` も走査対象になる | 影響は小さい見込み(Search の依存が Admin の事前バンドルに加わるだけ)。`dist-search/index.html` の走査で警告・失敗が出るかは**未確認**。ST-3 で「Search をビルドしてから Admin の dev を起動」を確かめる項目を SFE-U-1 に足すとよい |
| 2 | vite-plugin-vuetify 2.1.3 の `styles.configFile` | 相対パスは **`config.root` 基準**(`path.join(config.root \|\| process.cwd(), configFile)`)。絶対パスはそのまま使う | 案(`apps/web` 基点の絶対パス)どおりでよい。SFE-U-2 は解消。相対のままだと `src/search/src/shared/...` になり壊れる |
| 3-a | Hey API 0.99.0 の配列設定の独立性 | 設定の各要素は別々のジョブに展開され(`expandToJobs`)、ジョブごとに `createClient` が別の文脈で実行される。出力先ごとに `client.gen.ts` ができる | 案どおりでよい(SFE-U-3 の該当部分は解消見込み。実物の生成は ST-4) |
| 3-b | `servers` から `baseUrl` | クライアントプラグインの `baseUrl` の既定は `true` で、そのジョブの OpenAPI の `servers[0].url` を使う(末尾の `/` は除く。`{` を含むと入れない)。Search の OpenAPI は `servers=[{"url": SEARCH_API_PREFIX}]` | 案(`baseUrl` を設定しない)どおりでよい |
| 3-c | `*InfiniteOptions` の生成条件 | 「クエリ操作」で、パラメータ(または body のプロパティ)にページングのキーワード `after`・`before`・`cursor`・`offset`・`page`・`start`(boolean/integer/number/string 型)があれば生成される。SEP-01・02 は `offset` を持つので、`infiniteQueryOptions` が有効なら**生成される** | 案(`infiniteQueryOptions: false`)どおりでよい。「生成されうる(未確認)」は「生成される(ソースと公式で確認)」に上げられる |
| 4-a | `signal` を使う取得の取り消し | key の変更で観察者が前のクエリから外れ(`#updateQuery` → `removeObserver`)、**観察者が 0 になり、かつ `queryFn` が `signal` を読んでいれば**、取得を取り消して状態を取得前に戻す(`cancel({ revert: true })`)。読んでいなければ再試行だけ止め、取得は続く。生成された Options は `queryFn` で `signal` を分割代入して `fetch` に渡している | 案どおりでよい(SFE-P-14・SFE-U-4 の前半は解消)。条件「同じ key を他の部品も観察していれば取り消さない」を 5.7 に一言足すとよい |
| 4-b | `useInfiniteQuery` の再取得 | 再取得(`fetchNextPage` 以外)は、**キャッシュにあるページ数ぶん、先頭の `pageParam` から順に**取り直す(次のページの `pageParam` は新しい応答から `getNextPageParam` で計算し直す)。公式も「sequentially, starting from the first one」 | 案(`gcTime: 0` で開き直すと先頭から)どおりでよい。5.8 の「推測」は「確認」に上げられる |
| 4-c | `isFetchNextPageError` | v5 にある。`isError && fetchMeta.fetchMore.direction === 'forward'`。失敗しても読み込み済みの `data` は残る。このとき `isError` も true、`isRefetchError` は false | 案どおりでよい。**画面の分岐は `isFetchNextPageError` を `isError` より先に判定する**必要がある(`isError` で全体のエラー表示にすると、読み込み済みの本文が消える)。5.8 か 6 章に注記するとよい |
| 5-a | Playwright 1.65.1 の配列の `webServer` | 型は `TestConfigWebServer \| TestConfigWebServer[]`。`webServer` は**トップレベルだけ**の設定で、プロジェクトの絞り込み(`--project`・パス指定)に関係なく**すべて起動**する。起動は `globalSetup` より前(`createPluginSetupTasks` → `globalSetups`)。`--list` では起動しない | 案どおり構成できる(SFE-U-5 の該当部分は解消)。ただし **Admin の E2E だけを実行するときも Search の dev サーバーが起動する**(起動時間と失敗点が増える)。9.2 と ST-7 の README・規約の改訂に書くとよい |
| 5-b | プロジェクトごとの `testDir`・`testIgnore`・`use.baseURL` | `testDir` は設定ファイルのディレクトリ基準で解決。`use` はトップレベルとプロジェクトを**マージ**(プロジェクトが優先)。`testIgnore` はプロジェクトの値がトップレベルを**置き換える**。文字列の `testIgnore` は `**/` を前置して**絶対パス**に対し大文字小文字を区別せず照合する | `testIgnore: 'search/**'` は `**/search/**` になり、**チェックアウト先のパスに `search` という名前のディレクトリが含まれると Admin の spec がすべて除外される**。`'**/tests/e2e/search/**'` か正規表現、または `path.resolve` した絶対パスにすることを推奨(SFE-P-22 の細部の修正) |
| 5-c | `globalSetup` の温め | 既存の `tests/e2e/globalSetup.ts` は `config.projects[0]?.use.baseURL` を使い、`h1` を待つ | 2 サーバーを温めるなら、`projects[0]` ではなく `e2eServer.ts` の定数を使い、Search 側は Search の画面で待つ要素を決める(設計の範囲。ST-7) |

止めた理由: 全論点について一次情報(インストール済みの実物のソース・型定義、公式ドキュメント)で根拠が得られた。後ろ・前へのたどり(Vite の `getConfigHash` → キャッシュ共有の事例、Hey API のプラグイン → パーサーのページング設定、Playwright の型 → ランナーのタスク順)を行った。未確認は 1-g の 1 点と、実機での動作確認(ST-3・ST-4・ST-7 の範囲)だけ。

---

## 2. 論点ごとの根拠

### 2.1 Vite 8.3.8(論点 1)

| 論点 | 答え | 根拠(場所・短い引用) | 確度 |
|---|---|---|---|
| `root` の相対パスの基準 | 作業ディレクトリ | 実物 `node_modules/vite/dist/node/chunks/node.js:37626` `config.root ? path.resolve(config.root) : process.cwd()`。公式 shared options「Can be an absolute path, or a path relative to the current working directory.」 | 高(実物+公式) |
| `cacheDir` の既定と相対パス | 明示時は `path.resolve(resolvedRoot, config.cacheDir)`。未指定は `findNearestPackageData(resolvedRoot)` の `node_modules/.vite` | 実物 `node.js:37713-37721`。公式「The value can be either an absolute file system path or a path relative to project root.」・既定 `"node_modules/.vite"` | 高 |
| 2 サーバーでキャッシュを共有したとき | 事前バンドルのハッシュ(`getConfigHash`)に `root` が入るので、Admin(`apps/web`)と Search(`src/search`)は別のハッシュになり、同じ `cacheDir/deps` を互いに作り直す | 実物 `node.js:29047-29053` `root: config.root,`。`getDepsCacheDir` は `path.resolve(cacheDir, "deps")`(`:28838-28840`)。共有で `ENOTEMPTY: directory not empty, rename '…/deps_temp…'` が出て、別の `cacheDir` で解消した事例(記事 2023-05)、Vitest のメンテナーが Vite と同じ `.vite/deps` の共有を「I don't think it's safe」とした議論(Issue #5229) | 中〜高(ハッシュの差は実物で確認。実行中のサーバーが壊れる具体の症状は事例からの推測) |
| `server.fs.allow` の既定 | `raw?.fs?.allow ?? [searchForWorkspaceRoot(root)]`。祖先に `pnpm-workspace.yaml`・`lerna.json`・`workspaces` 付き `package.json`(・`deno.json` の workspace)がなければ、`searchForPackageRoot(root)`(最も近い `package.json` のディレクトリ)に落ちる | 実物 `node.js:25153-25158`、`:20849`(`ROOT_FILES = ["pnpm-workspace.yaml", "lerna.json"]`)、`:20879-20895`。公式 server options「Vite will search for the root of the potential workspace and use it as default.」「When `server.fs.allow` is specified, the auto workspace root detection will be disabled.」 | 高 |
| このリポジトリでの値 | `apps/web`(リポジトリのルートに `package.json`・`pnpm-workspace.yaml`・`lerna.json` はなく、`apps/web/package.json` に `workspaces` はない)。`src/search` から上へたどる経路は Admin(`apps/web` から)と同じなので、**Admin と同じ値** | Glob で確認(ルート直下に該当ファイルなし)、`apps/web/package.json` | 高(リポジトリ外の祖先ディレクトリは未確認だが、Admin と同じ結果になる) |
| 公式と実物の差 | 公式は「otherwise will fall back to the project root」と書くが、8.3.8 の実物は最も近い `package.json` のディレクトリに落ちる | 上の 2 か所 | 実物を正とした |
| `root` 外のファイルの監視 | 監視の起点は `root`・設定ファイルの依存・env ファイル・`publicDir`。`root` 外のファイルは import されたときに `ensureWatchedFile` で追加 | 実物 `node.js:24775-24780`、`:2498-2499` | 高 |
| `envDir` | 明示時は `root` 基準、未指定は `resolvedRoot` | 実物 `node.js:37703-37704`。公式「Default: `root`」 | 高 |
| `publicDir` | `root` 基準。既定 `"public"` | 実物 `node.js:37724`。公式「a path relative to project root」 | 高 |
| `build.outDir` の基準 | `root` 基準(`path.resolve(root, outDir)`) | 実物 `node.js:16774`(`getResolvedOutDirs`)。公式「Specify the output directory」(relative to the project root) | 高 |
| `emptyOutDir` の既定 | 明示されていればその値。未指定で `outDir` が `root` の外なら警告を出して false、中なら true | 実物 `node.js:16778-16785`、警告文「outDir … is not inside project root and will not be emptied.\nUse --emptyOutDir to override.」。公式「`true` if `outDir` is inside `root`」 | 高 |
| dev の SPA フォールバック | ミドルウェアの順: proxy → `baseMiddleware`(`base` を剥がす)→ 変換・静的配信 → `htmlFallbackMiddleware(root, spa)` → `indexHtmlMiddleware(root)`。フォールバック先は `req.url = "/index.html"`(= `root/index.html`) | 実物 `node.js:25020-25044`、`:16872-16897`、`:17000-17039` | 高 |
| `/search`(末尾スラッシュなし)の dev | `baseMiddleware` は `pathname === base` か `base/` で始まるときだけ通し、`/` と `/index.html` は 302、それ以外の HTML 要求は 404(「did you mean to visit …」) | 実物 `node.js:16877-16891` | 高 |
| 依存の走査の入口(1-g) | `optimizeDeps.entries` も `input` もなければ `globEntries("**/*.html")`(`cwd: root`、除外は `**/${build.outDir}/**`・`**/node_modules/**`・`**/__tests__/**`・`**/coverage/**`) | 実物 `node.js:28141-28161`、`:28188-28201` | 高(走査対象になることは確認。`dist-search/index.html` を走査したときの結果は未確認) |

### 2.2 vite-plugin-vuetify 2.1.3(論点 2)

| 論点 | 答え | 根拠 | 確度 |
|---|---|---|---|
| `styles.configFile` の相対パスの基点 | `config.root`(Vite の解決済み `root`)。`root` がなければ `process.cwd()`。絶対パスならそのまま | 実物 `node_modules/vite-plugin-vuetify/dist/index.mjs:76-81` `configFile = path.join(config.root \|\| process.cwd(), options.styles.configFile);`(`configResolved` フック内。`index.cjs:84-89` も同じ) | 高 |

### 2.3 @hey-api/openapi-ts 0.99.0(論点 3)

| 論点 | 答え | 根拠 | 確度 |
|---|---|---|---|
| 配列設定の展開 | 各設定オブジェクトを、`output` が 1 つならそのままのジョブに(`input` と `output` が同じ長さの配列なら対にして)展開 | 実物 `node_modules/@hey-api/openapi-ts/dist/init-D6Y8JFUS.mjs:11-47`(`expandToJobs`)、`:19555-19583`(`resolveJobs`)。公式 configuration「you can easily run multiple jobs by providing an array of configuration objects.」 | 高 |
| ジョブの独立 | ジョブごとに `createClient$1({ config: job.config, … jobIndex })` を `Promise.all` で実行 | 実物 `dist/src-CI9riJdm.mjs:211-216` | 高 |
| `baseUrl` | クライアントの既定 `baseUrl: true` → `resolveBaseUrl` が `(ir.servers ?? [])[0]?.url` → `getBaseUrl` が末尾 `/` を除く(`{` を含むと入れない) | 実物 `init-D6Y8JFUS.mjs:7022-7026`(`clientDefaultConfig`)、`:7194-7195`、`node_modules/@hey-api/shared/dist/index.mjs:5366-5382`。Admin の実物 `src/admin/api/generated/client.gen.ts:16` `baseUrl: '/api/admin/v1'` | 高 |
| Search の `servers` | `servers=[{"url": SEARCH_API_PREFIX}]`・`root_path_in_servers=False` | `apps/api/src/loreley_api/search/app.py:144-145` | 高 |
| `*InfiniteOptions` の条件 | `isQuery(operation)` かつ `infiniteQueryOptions.enabled` のとき `createInfiniteQueryOptions` を呼び、`operationPagination` がページングの項目を見つけなければ何も出さない。既定のキーワードは `after`・`before`・`cursor`・`offset`・`page`・`start`、型は boolean/integer/number/string | 実物 `init-D6Y8JFUS.mjs:10550-10560`、`:10147-10152`、`shared/dist/index.mjs:883-890`(`defaultPaginationKeywords`)、`:1139-1162`、`:7815-7816`。公式 TanStack Query プラグイン「Infinite queries are generated from query operations if we detect a pagination parameter.」、公式 parser「`after`, `before`, `cursor`, `offset`, `page`, and `start`.」 | 高 |
| SEP-01・02 の該当 | SEP-01 のクエリ `q`・`source_ids`・`limit`・`offset`、SEP-02 の `offset`・`max_length`。どちらも `offset` を持つ | `apps/api/src/loreley_api/search/routers/request_input.py:28-29` | 高(OpenAPI 上の型は `app.py` が直すとのこと。どの型でも条件を満たす) |
| SDK・Options の名前 | operationId の snake_case → camelCase(+`Options`)。Admin の実物 `get_dashboard` → `getDashboardOptions`、`list_jobs` → `listJobsOptions` | `apps/web/openapi/admin-v1.json:3111,3142`、`src/admin/api/generated/@tanstack/vue-query.gen.ts:47,65` | 高(類推。Search の実物は ST-4 で生成して確認) |

### 2.4 TanStack Query v5(Vue。論点 4)

| 論点 | 答え | 根拠 | 確度 |
|---|---|---|---|
| key の変更で観察者が外れる | `QueryObserver.#updateQuery` が新しいクエリに切り替え、`prevQuery?.removeObserver(this)` | 実物 `node_modules/@tanstack/query-core/build/modern/queryObserver.js:443-453` | 高 |
| 観察者 0 で取り消すか | `if (this.#abortSignalConsumed \|\| (fetchStatus === "paused" && status === "pending")) this.#retryer.cancel({ revert: true }); else this.#retryer.cancelRetry();` | 実物 `query.js:293-310`。`signal` の getter が `#abortSignalConsumed = true` にする(`:376-381`) | 高 |
| 公式の記述 | 「When a query becomes out-of-date or inactive, this `signal` will become aborted.」「Cancelling the query will result in its state being _reverted_ to its previous state.」。既定では signal を読まなければ取り消さない | 公式 Vue ガイド Query Cancellation | 高 |
| 生成物が `signal` を読むか | `queryFn: async ({ queryKey, signal }) => { … signal, … }` | Admin の生成物 `src/admin/api/generated/@tanstack/vue-query.gen.ts:48,52` | 高(Search も同じ生成器・同じプラグインなので同じ形の見込み) |
| 無限の取得の再取得 | `direction` がなければ `remainingPages = pages ?? oldPages.length` ぶん、最初は `oldPageParams[0]`(なければ `initialPageParam`)、以降は新しい結果から `getNextPageParam` で順に取得。`null` が返れば途中で止まる | 実物 `infiniteQueryBehavior.js:51-67` | 高 |
| 公式の記述 | 「each group is fetched `sequentially`, starting from the first one.」 | 公式 Vue ガイド Infinite Queries(Refetching) | 高 |
| `isFetchNextPageError` | `isError && fetchDirection === "forward"`。`isRefetchError` は次ページの失敗を除く | 実物 `infiniteQueryObserver.js:108-127`。公式(React リファレンス。Vue のリファレンスは React を参照)「Will be `true` if the query failed while fetching the next page.」 | 高 |

### 2.5 Playwright 1.65.1(論点 5)

| 論点 | 答え | 根拠 | 確度 |
|---|---|---|---|
| `webServer` の配列 | `webServer?: TestConfigWebServer \| TestConfigWebServer[];`(トップレベルの `TestConfig` のみ) | 実物 `node_modules/playwright/types/test.d.ts:1094`、例 `:1046-1061`。公式 test-webserver「providing an array of `webServer` configurations.」 | 高 |
| 配列のときの `baseURL` | 「If `webServer` is specified as an array, you must explicitly configure the `baseURL`」。`port` 指定のときだけ `PLAYWRIGHT_TEST_BASE_URL` を設定 | 実物 `test.d.ts:1001-1004`、`lib/runner/index.js:1071-1086` | 高 |
| 起動の対象と順序 | 設定にあるすべての `webServer` をプラグインとして登録し、グローバルセットアップのタスクで `createPluginSetupTasks` → `globalSetups` の順に実行。`--list` のときはこのタスクを含まない | 実物 `lib/runner/index.js:7225-7246`、`:6603-6610`、`:7196` | 高 |
| `webServer.cwd` の既定 | 設定ファイルのディレクトリ | 公式 test-webserver「defaults to the directory of the configuration file.」 | 高 |
| プロジェクトの `testDir` | `pathResolve(configDir, projectConfig.testDir)` を優先、なければトップレベル、なければ `configDir` | 実物 `lib/common/index.js:601` | 高 |
| プロジェクトの `use`・`testIgnore` | `use` は `mergeObjects(config.use, projectConfig.use, CLI)`。`testIgnore` は `takeFirst(projectConfig.testIgnore, config.testIgnore, [])`(置き換え) | 実物 `lib/common/index.js:603`、`:619` | 高 |
| 文字列の `testIgnore` の照合 | `**/` で始まらなければ前置し、`minimatch(filePath, pattern, { nocase: true, dot: true })`。型の説明「Matching is performed against the absolute file path.」 | 実物 `lib/util.js:97-127`、`test.d.ts:726-735` | 高 |
| `globalSetup` | `string \| Array<string>`。現状のファイルは `config.projects[0]?.use.baseURL` を温める | 実物 `test.d.ts:1389`、`apps/web/tests/e2e/globalSetup.ts:8` | 高 |

---

## 3. 補足(依頼の範囲外だが設計に関わる点)

- **`cacheDir` の扱いは Vitest にも関係する**: Vitest は `vite.config.ts`(Admin の設定)を使うので、Search の `cacheDir` を分けても Vitest の挙動は変わらない(導出)。
- **`--port 15174` の上書き**: Playwright の `webServer` の `npm run dev:search -- --port 15174 --strictPort` は、Vite の CLI の `--port` が設定ファイルの `server.port`(5174)を上書きする形になる(Admin の現行の `npm run dev -- --port …` と同じ書き方。CLI の上書きそのものは今回は原文を確認していない)。
- **`webServer.url`**: Search の `url` を `http://localhost:15174/search/` にすれば、`baseMiddleware` を通って `index.html` の 200 が返る(2.1 の dev の順序から導出)。`/` や `/search`(スラッシュなし)を `url` にすると 302・404 になる。
- **プレビューの閉じ方(5.8)**: 部品のアンマウントで観察者が外れ、`queryFn` が `signal` を読んでいれば取得は取り消される(2.4)。`gcTime: 0` なのでクエリも捨てられる(導出)。手書きの `infiniteQueryOptions` でも、生成 SDK に `signal` を渡すこと(渡さないと取り消されず、`cancelRetry()` だけになる)。

---

## 4. 出典

| 情報 | URL / 場所 | 公開/更新日 | 種別 | 状態 |
|---|---|---|---|---|
| Vite の `root`・`publicDir`・`cacheDir`・`envDir`・`appType` | https://vite.dev/config/shared-options | 調査日に閲覧(v8.4.1 表示) | 公式 | 開いて確認 |
| Vite の `server.fs.allow`・`server.fs.strict` | https://vite.dev/config/server-options | 同上 | 公式 | 開いて確認 |
| Vite の `build.outDir`・`build.emptyOutDir` | https://vite.dev/config/build-options | 同上 | 公式 | 開いて確認 |
| Vite 8.3.8 の設定解決・ミドルウェア・`emptyOutDir`・依存の走査・ハッシュ | `apps/web/node_modules/vite/dist/node/chunks/node.js`(行は本文) | 8.3.8 | 公式(実物) | 開いて確認 |
| vite-plugin-vuetify 2.1.3 の `configFile` の解決 | `apps/web/node_modules/vite-plugin-vuetify/dist/index.mjs:76-81` | 2.1.3 | 公式(実物) | 開いて確認 |
| Hey API の複数ジョブ | https://heyapi.dev/openapi-ts/configuration | 調査日に閲覧(版の記載なし) | 公式 | 開いて確認 |
| Hey API の TanStack Query プラグイン(無限の取得の条件) | https://heyapi.dev/openapi-ts/plugins/tanstack-query | 同上 | 公式 | 開いて確認 |
| Hey API のページングのキーワード | https://heyapi.dev/openapi-ts/configuration/parser | 同上 | 公式 | 開いて確認 |
| Hey API 0.99.0 のジョブ展開・`baseUrl`・無限の取得の生成 | `apps/web/node_modules/@hey-api/openapi-ts/dist/init-D6Y8JFUS.mjs`・`src-CI9riJdm.mjs`、`@hey-api/shared/dist/index.mjs` | 0.99.0 | 公式(実物) | 開いて確認 |
| TanStack Query のクエリの取り消し | https://tanstack.com/query/v5/docs/framework/vue/guides/query-cancellation | 調査日に閲覧 | 公式 | 開いて確認 |
| TanStack Query の無限の取得(再取得) | https://tanstack.com/query/v5/docs/framework/vue/guides/infinite-queries | 同上 | 公式 | 開いて確認 |
| `useInfiniteQuery` の返り値(`isFetchNextPageError` など) | https://tanstack.com/query/v5/docs/framework/react/reference/useInfiniteQuery(Vue のリファレンス https://tanstack.com/query/v5/docs/framework/vue/reference/useInfiniteQuery は項目名のみ) | 同上 | 公式 | 開いて確認 |
| query-core 5.108.4 の `removeObserver`・`signal`・無限の取得 | `apps/web/node_modules/@tanstack/query-core/build/modern/{query,queryObserver,infiniteQueryBehavior,infiniteQueryObserver,utils}.js` | 5.108.4 | 公式(実物) | 開いて確認 |
| Playwright の `webServer`(配列・`cwd`) | https://playwright.dev/docs/test-webserver | 調査日に閲覧 | 公式 | 開いて確認 |
| Playwright のグローバルセットアップ | https://playwright.dev/docs/test-global-setup-teardown | 同上 | 公式 | 開いて確認(`webServer` との順序の記述はなかった) |
| Playwright 1.65.1 の型・ランナー・照合 | `apps/web/node_modules/playwright/types/test.d.ts`、`lib/runner/index.js`、`lib/common/index.js`、`lib/util.js` | 1.65.1 | 公式(実物) | 開いて確認 |
| Vite のキャッシュを共有したときの `ENOTEMPTY` と、別の `cacheDir` での解消 | https://dev.to/scottnath/bugfix-multiple-vite-storybooks-from-same-nodemodules-4mg1 | 2023-05-12 | 記事 | 開いて確認 |
| Vite と Vitest の `.vite/deps` の共有は安全でないというメンテナーの見解 | https://github.com/vitest-dev/vitest/issues/5229 | 2024(Vitest 1.3 期) | 一次 | 開いて確認 |
| Nx がキャッシュ先をプロジェクトごとに分けた PR | https://github.com/nrwl/nx/pull/23330 | — | 一次 | 未確認(検索結果の要約のみ) |

---

## 5. 見つからなかったもの・取れなかったもの

- **1-g の実際の結果**: Admin の dev サーバーが `dist-search/index.html`(ビルド済みの HTML。`/search/assets/…` を参照)を依存の走査に含めたとき、警告・失敗が出るか。ソースの走査対象になることまでは確認したが、走査プラグインが解決できない `src` をどう扱うかは読み切っていない。実機(ST-3)で確かめるのが早い。既存の `apps/web/playwright-report/real-backend/index.html` も同じく走査対象になっているが、問題は報告されていない(問題がない傍証にとどまる)。
- **Vite の公式文書での「複数の dev サーバーで `cacheDir` を共有しない」旨の記述**: 探した範囲(公式の設定・依存の事前バンドル・トラブルシューティングの検索結果)では見つからなかった。根拠はソース(ハッシュに `root` が入る)と第三者の事例・Vitest の議論。
- **Playwright 公式文書での `webServer` と `globalSetup` の順序**: 公式の 2 ページには記述がなかった。実物のランナーで確認した(既存の `playwright.config.ts:11` の注記「webServer の起動後に実行される」と一致)。
- **E2E のシャードでの所要時間(SFE-U-5 の後半)・ビルド時間(SFE-U-9)**: 外部仕様ではなく実測の対象。調べていない。
- **リポジトリより上の祖先ディレクトリの `package.json`(`workspaces`)など**: 調べていない。あれば `fs.allow` の既定が変わるが、Admin と Search で同じ結果になる(2.1)ので、案の可否には影響しない。

---

## 6. 確度と不確かな点

**確認済み(実物と公式の両方、または実物で確定)**

- Vite 8.3.8: `root` は作業ディレクトリ基準、`cacheDir`・`envDir`・`publicDir`・`build.outDir` は `root` 基準。`cacheDir` の既定は最も近い `package.json` のディレクトリの `node_modules/.vite`。`fs.allow` の既定は workspace の探索(なければ最も近い `package.json` のディレクトリ)。`outDir` が `root` の外なら `emptyOutDir` は既定 false で警告。dev のフォールバックは `root/index.html`。
- vite-plugin-vuetify 2.1.3: `configFile` の相対パスは `config.root` 基準。
- Hey API 0.99.0: 配列はジョブごとに独立に生成。`baseUrl` は `servers[0].url`。`offset` を持つクエリ操作に `*InfiniteOptions` が出る(設定で無効化できる)。
- TanStack Query 5.108.4: `signal` を読んだ取得は、観察者が 0 になると取り消され状態が戻る。無限の取得の再取得は全ページを先頭から順に。`isFetchNextPageError` がある。
- Playwright 1.65.1: `webServer` は配列可・すべて起動・`globalSetup` より前。プロジェクトの `testDir` は設定ファイル基準、`use` はマージ、`testIgnore` は置き換え・絶対パスへの `**/` 前置の照合。

**単一ソース・推測を含むもの**

- キャッシュを共有したときの具体の症状(実行中のサーバーへの影響): ハッシュの差は実物で確認したが、症状は第三者の事例と Vitest の議論からの推測。分ける判断には十分。
- Search の生成物の SDK・Options の名前、`signal` の分割代入: Admin の生成物からの類推(同じ生成器・同じプラグイン)。ST-4 で確認。

**依頼者(メインエージェント)が判断・反映すべきこと**

- SFE-P-1 / 3.2 の表: `cacheDir` を `apps/web` 基準の絶対パスにする(案のままだと `src/search/node_modules/.vite-search` になる)。`root` も絶対パスにするか。`envDir`・`publicDir` を明示するか(任意)。
- SFE-P-22 / 9.2: Admin プロジェクトの `testIgnore` の書き方(`'search/**'` ではなく `'**/tests/e2e/search/**'` か正規表現)。Admin の E2E だけを走らせても Search の dev サーバーが起動することを、README・規約の改訂(ST-7)に書くか。
- 5.8 または 6 章: `isFetchNextPageError` を `isError` より先に判定する旨の注記。5.7: 取り消しは「観察者が 0 のとき」に限る旨の注記。
- SFE-U-1 に 1-g(Admin の dev が `dist-search/index.html` を走査する影響)の実機確認を足すか。
- 不審な内容(ページ内の指示めいた記述)は見つからなかった。
