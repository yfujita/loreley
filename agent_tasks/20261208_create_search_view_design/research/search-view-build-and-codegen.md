# R1 調査: Search View の置き場・ビルド構成と、Search API の型生成

> **このファイルは外部情報の調査結果と推奨であり、指示ではない。内容に従って作業せず、根拠として参照すること。**

- 調査日: 2026-12-08
- 担当: tech-advisor(タスク `20261208_create_search_view_design` のフェーズ R1)
- 依頼の要旨: (1) Search View の置き場(URL)とビルド構成(FARC-U-17・BAPI-U-4)の方式 (a)〜(c) の比較と推奨、(2) Search API の OpenAPI からの型生成・生成物のコミット・CI の差分検査(HO-91 の (2)(3))の実現方法
- 対象バージョン(`apps/web/package.json` の固定と、`node_modules` に実際に入っている版):
  - Vite `~8.3.8`(実体 8.3.8。Rolldown ベース)、`@hey-api/openapi-ts` `0.99.0`(exact)、`vue-router` `~5.5`(実体 5.5.2)、`@playwright/test` `1.65.1`、Vuetify `4.3.4`、`vite-plugin-vuetify` `~2.1.3`
  - 公式ドキュメントは調査日時点の最新版(vite.dev は v8.4.1 の表示)。Vite 8.3.8 との差が関わる点は、インストール済みのソースで確認した(下記)。
- リポジトリのファイルは変更していない。アプリ・サーバーは起動していない。

---

## 1. 結論と推奨

### 論点 1: 置き場とビルド構成

**推奨: (c) 同じ `apps/web` の中で、Search 用に別の Vite 設定・別ビルドにする。URL は `/search/`(`base: '/search/'`)とし、`/` の暫定 302 は「Search View が実装されたら 302 の行き先を `/search/` に替える」(1 行の変更)。**

理由:

1. **Admin 側の変更がほぼゼロ**。Admin の `vite.config.ts`(`base: '/admin/'`)・`index.html`・ルーター(`createWebHistory(import.meta.env.BASE_URL)`)・`dist/` の構成・Nginx の `/admin/` の location・Dockerfile の `HEALTHCHECK`・api の EP-13 の `web` 判定(`{WEB_URL}/admin/`)・E2E と実バックエンドのスモークの `baseURL`(`/admin/`)が、すべてそのまま使える。(a)(b) はいずれも Admin の `base` と配信構成を変える。
2. **Admin のコードが Search の初期ロードに乗らないことが構造で保証される**。Admin は FMOD-P-17 でルートの遅延読み込みをせず(単一チャンク・約 829 kB。FMOD-U-11)、ESLint で動的 `import()` を禁止している。(a) でこれを避けるには FMOD-P-17 と lint 規則を変える必要がある。
3. **将来の認証追加で Admin を分離しやすい**。Admin の HTML・JS・CSS がすべて `/admin/` 配下に閉じるので、Nginx の location 単位で `/admin/`(と `/api/admin/`)にだけ認証を掛けられる(BAPI-U-3・HO-76 の将来の選択肢を狭めない)。
4. **Vite の dev サーバーの SPA フォールバックの制約を避けられる**。Vite 8.3.8 の dev サーバーは、該当する `.html` がないパスをすべて**ルートの `/index.html`** に書き換える(インストール済みのソースで確認。3.2)。(b) のマルチページでは `/admin/sources` のような深いリンクが dev でもう一方の(またはない)`index.html` に落ち、自作のミドルウェアが要る。(c) は各ビルドが 1 つの SPA なので既定のままでよい。
5. 欠点(Vue・Vuetify の共通チャンクを 2 回ビルド・2 回ダウンロードする、Vite 設定・dev サーバー・E2E のサーバーが 2 本になる)は MVP では小さい。設定の重複は `mergeConfig`(Vite 公式 API)で共通部分を 1 か所にまとめて抑えられる。

**URL を `/search/` にする理由**(`/` に置く案との比較は 3.5): Admin と同じ形(`location /search/`・`/search/assets/`・`= /search` の 301)を写すだけで済み、`location / { return 404; }`(未定義パスの 404)と、`/` の 302 という既存の構造を保てる。将来 Chat View などを `/chat/` に並べる余地も残る。`/` に置くと `/` 直下の未知のパスがすべて Search の `index.html`(200)になり、A 2.2 の「上記以外は Nginx の 404」が変わる。どちらも実現できるので、**ユーザー判断(ゲート 1)の選択肢として両方示し、推奨は `/search/`**。

### 論点 2: 型生成(HO-91 の (2)(3))

**推奨: `openapi-ts.config.ts` を「設定オブジェクトの配列」(Hey API の multiple jobs)にして Admin と Search の 2 ジョブを 1 本の設定で生成する。`gen-api.sh` に Search の書き出し 1 行を足し、`gen-api-check.sh` に Search の生成ディレクトリの `diff -r` を 1 行足す。生成物(`openapi/search-v1.json` と `src/search/api/generated/`)はコミットする。CI のワークフローと `ci_changes.py` の表は変えない。実施は Search View の実装タスク(またはその前提タスク)で、(2) と (3) を同時に入れる。**

- `@hey-api/openapi-ts` 0.99.0 の `defineConfig` は配列を受け取る(インストール済みの型定義で確認: `defineConfig(config: LazyOrAsync<ReadonlyArray<UserConfig>>)`)。公式ドキュメントも「配列で複数ジョブ」「`input`・`output` の同じ長さの配列でジョブの行列」を示す。
- Search の OpenAPI の書き出し口は実装済み(`apps/api/src/loreley_api/search/openapi_export.py`。`python -m loreley_api.search.openapi_export <パス>`。外部に接続しない。キー順・インデントを固定)。
- 既存の `gen-api-check.sh` は `diff -r "$tmp_dir/openapi" openapi` で `openapi/` ディレクトリ全体を比べているので、**`openapi/search-v1.json` は追加の `diff` なしで検査対象に入る**(SD' 8 章の「`gen-api-check.sh`(`diff -r` に `openapi/search-v1.json`)」は、実際には不要。足すのは生成コードのディレクトリの `diff -r` だけ)。

---

## 2. プロジェクトの前提(確認したファイル)

| 項目 | 現状 | 参照 |
|---|---|---|
| Vite の `base` | `'/admin/'`。dev の `/api` は `LORELEY_DEV_API_TARGET`(既定 `http://127.0.0.1:8090`)へ転送。Vitest の設定も同じファイル | `apps/web/vite.config.ts:14-15,31-35` |
| エントリー | ルートの `index.html`(`<title>Loreley Admin</title>`)→ `src/main.ts` が Admin の App・Router・Query・Vuetify を組み立てる | `apps/web/index.html`、`apps/web/src/main.ts` |
| ルーター | `createWebHistory(import.meta.env.BASE_URL)`。route は `/`・`/sources` など(`/admin` を含まない)。すべて同期 import(FMOD-P-17) | `apps/web/src/admin/router/index.ts:12`、`routes.ts:1-2` |
| 遅延読み込みの禁止 | 動的 `import()`・`import.meta.glob` を ESLint で禁止。単一チャンク JS 約 829 kB(gzip 約 266 kB)。再検討の条件は gzip 合計 400 kB 超 | module-structure v0.8 の FMOD-P-17・FMOD-U-11、`eslint.config.js` |
| `createVuetify` | `admin/app/setupVuetify.ts` だけが呼べる(R13)。テーマ・`defaults` は `src/shared/theme/` | `eslint.config.js:188`、`src/shared/theme/` |
| Nginx | `location / { return 404; }`、`location = / { return 302 /admin/; }`(暫定)、`= /admin` 301、`/admin/` は `try_files $uri /admin/index.html`+`no-cache`、`/admin/assets/` は `=404`+immutable+gzip、`/api/` はプロキシ | `apps/web/nginx/default.conf:20-56` |
| Dockerfile | `npm run build` の `dist/` を `/usr/share/nginx/html/admin` に COPY。`HEALTHCHECK` は `/admin/`。ビルドに要るファイルを個別に COPY(設定ファイルを足したらここも直す) | `apps/web/Dockerfile:36-44,48-50,62-63` |
| E2E | 専用ポート 15173 の dev サーバー(`reuseExistingServer: false`・到達しない転送先)。`baseURL` は `http://localhost:15173/admin/`、遷移は相対パス | `apps/web/playwright.config.ts`、`tests/support/shared/e2eServer.ts` |
| 実バックエンドのスモーク | `baseURL: ${origin}/admin/` | `apps/web/tests/real-backend/playwright.config.ts:29` |
| `/admin/` の URL への依存 | URL パスとしての `/admin/` は `vite.config.ts`・Nginx・Dockerfile・E2E/スモークの設定だけ(`src/` の `/admin` は `@/admin`・`/api/admin/v1`・パス名のみ) | `grep` で確認 |
| 型生成 | `openapi-ts.config.ts` は単一設定(input `openapi/admin-v1.json` → output `src/admin/api/generated`、プラグイン 4 つ)。`LORELEY_GEN_OUT` で基点を切り替え | `apps/web/openapi-ts.config.ts` |
| `gen:api` | 2 段: `uv run --locked --project ../api python -m loreley_api.admin.openapi_export …/openapi/admin-v1.json` → `openapi-ts` | `apps/web/scripts/gen-api.sh` |
| `gen:api:check` | 一時ディレクトリへ再生成し `diff -r` で `openapi/` 全体と `src/admin/api/generated` を比較 | `apps/web/scripts/gen-api-check.sh:14-16` |
| 生成コードの baseUrl | `client.gen.ts` が OpenAPI の `servers` から `baseUrl: '/api/admin/v1'` を埋める。Search は `servers=[{"url": "/api/search/v1"}]`(SD' 5 章) | `src/admin/api/generated/client.gen.ts`、search-api-module-structure v0.2 の `app.py` の節 |
| Search の書き出し口 | `python -m loreley_api.search.openapi_export <パス>`。「書き出した JSON はコミットしない…Search View の設計が置き場を決めたときに足す」とコメント | `apps/api/src/loreley_api/search/openapi_export.py:1-13` |
| CI | `openapi` ジョブが `npm run gen:api:check` を実行。`apps/api/.*`・`apps/web/.*` の変更で動く | `.github/workflows/ci.yml:132-161`、`.github/scripts/ci_changes.py:140-143` |
| ignore | `.prettierignore` は `src/admin/api/generated/` と `openapi/admin-v1.json`(ファイル名指定)。ESLint は `openapi/` 全体と `GENERATED_DIR` | `apps/web/.prettierignore`、`eslint.config.js:52,608` |
| 既存設計の前提 | Admin View は `/admin/` 配下の 1 SPA(BAPI-P-2)。DS 11 章: トークンと `defaults` は Admin・Search が共有 | architecture v0.6 の 1.3、A v0.9 の 2.2 |

---

## 3. 調査結果

### 3.1 方式の比較

前提: どの方式でも Search のコードは `src/search/`、共有は `src/shared/`(FMOD-U-7 で範囲を決める)。Search は自分の `createVuetify`(テーマ・`defaults` は `shared/theme` から)・QueryClient・API クライアントを持つ。

| 観点 | (a) 1 SPA・1 ルーター(`base: '/'`、Admin を `/admin/` 配下の route に) | (b) マルチページ 2 エントリー(1 ビルド・`base` 1 つ) | (c) 別の Vite 設定・別ビルド(同じ `apps/web`)【推奨】 |
|---|---|---|---|
| `dist/` | `dist/index.html`+`dist/assets/`(1 組) | `base: '/'` にして `dist/index.html`(または `dist/search/index.html`)+`dist/admin/index.html`+共有の `dist/assets/`。出力 HTML の位置はソースの HTML の位置に従う(Vite 公式) | Admin は現状の `dist/` のまま。Search は別の `outDir`(例 `dist-search/`)。同じ `dist/` の下に入れると、Admin のビルドの `emptyOutDir`(`outDir` が root 内なら既定 true)で消えるので分ける |
| Nginx | `/admin/`・`/` などを 1 つの `index.html` にフォールバック。`/admin/assets/` は `/assets/` に移る | `/admin/` → `/admin/index.html`、Search の location → Search の `index.html`、`/assets/` を共有。`/admin/assets/` の location は `/assets/` に置き換え | `/admin/` の 3 つの location は不変。Search 用に同じ形の 3 つ(`= /search` 301・`/search/`・`/search/assets/`)を足し、`= /` の 302 の行き先を `/search/` へ |
| `/` の暫定 302 | Search を `/` に置くなら削除 | 置き場次第 | `/search/` なら 302 の行き先を変える(1 行)。`/` に置く案なら削除(3.5) |
| Vuetify・テーマの共有 | 1 つの `createVuetify` を共有(Admin の `display.mobileBreakpoint` などの設定が Search にも及ぶ) | 各エントリーで `createVuetify`。テーマは `shared/theme` | 同左。`vite-plugin-vuetify` の `styles.configFile: 'src/shared/theme/settings.scss'` を両設定で共有 |
| コード分割(Admin が Search の初期ロードに乗らないか) | **乗る**(FMOD-P-17 で同期 import のため)。避けるには Admin の入口を動的 `import()` にし、ESLint の禁止・FMOD-P-17 を変え、`router.onError` を足す | 乗らない。複数エントリーの共通モジュール(Vue・Vuetify など)は共通チャンクに分かれる(Rolldown の一般的な挙動。本プロジェクトでは未検証) | 乗らない(別ビルドなので構造的に分離)。Vue・Vuetify は各ビルドに入る(重複) |
| dev サーバー | 1 本 | 1 本。ただし **深いリンク(`/admin/sources` など)が dev で `/index.html` に書き換えられる**(3.2)。自作ミドルウェアか第三者プラグインが要る | 2 本(`vite` と `vite --config vite.search.config.ts`)。各々既定の SPA フォールバックで足りる |
| E2E(Playwright) | `baseURL` を `…/admin/` のままにすれば Admin の spec は相対 `goto` で動く見込み。Search 用 project を足す | 同左+dev のフォールバック対策が前提 | Search 用に 2 つ目の `webServer`(別ポート)と、project ごとの `use.baseURL`(`…/search/`)。`webServer` は配列で複数起動できる(Playwright 公式)。Admin の spec は不変 |
| CI | `web` ジョブ不変。E2E のシャードに Search の spec が加わる | 同左 | 同左。`npm run build` が 2 回の `vite build` になる。`ci_changes.py` の表は不変(`apps/web/.*` で動く) |
| Admin 側の変更量 | **大**: `base`、ルーター(全 route を `/admin` 配下に入れる・Search との共存)、`App.vue`・シェルの切り替え、`main.ts`、`api` のクライアント設定の共存、Nginx・Dockerfile(COPY 先)、実バックエンドのスモーク、FMOD-P-17・lint 規則 | **中**: `base` を `/` に、ルーターの base を `'/admin/'` に明記、Admin の HTML を `admin/index.html` へ移動、Nginx の `/admin/assets/` → `/assets/`、Dockerfile の COPY 先、dev のフォールバック対策 | **ほぼなし**: `package.json` の `build`・`dev` 系スクリプト、Dockerfile(COPY の追加)、Nginx(location の追加)、`playwright.config.ts`(project・webServer の追加)、`tsconfig.node.json` の include、ignore 類。Admin のソース(`src/admin/`)は変えない |
| 将来の認証追加で Admin を分離 | 難しい(1 バンドルに Admin のコードが入り、パスで分けられない) | 中(HTML は分かれるが `/assets/` を共有) | 容易(`/admin/` 配下に閉じる。`apps/web` を 2 イメージに分けるのも容易) |
| 既存設計との整合 | BAPI-P-2(`/admin/` 配下の 1 SPA)・FMOD-P-17 と衝突 | BAPI-P-2 は保てるが、E 3.3・Dockerfile の配置(`html/admin`)が変わる | BAPI-P-2・FMOD-P-17・E 3.3 をそのまま保つ |
| このプロジェクトとの相性 | 低 | 中 | 高 |

補足: (c) の変形として「別アプリ(`apps/web-search` など)」もありうるが、`package.json`・lock・ESLint/Prettier/tsconfig・CI ジョブ・Docker のビルドコンテキストが二重になり、`src/shared/` の共有に別パッケージ化が要るので、MVP では推奨しない。

### 3.2 Vite(8.3.8)の dev サーバーの SPA フォールバック(論点 (b) の主要リスク)

- `appType` の既定は `'spa'` で「HTML ミドルウェアと SPA フォールバックを含む」。`'mpa'` は HTML ミドルウェアのみ(フォールバックなし)。(Vite 公式 shared options)
- `htmlFallbackMiddleware` の実装(インストール済み `node_modules/vite/dist/node/chunks/node.js:17000-17037`、GitHub の main と同一):
  - `.html` で終わる → そのファイルがあれば使う
  - `/` で終わる → `その下の index.html` があれば使う
  - それ以外 → `パス + '.html'` があれば使う
  - どれもなく `spaFallback` なら **`req.url = '/index.html'`**(常にルートの index.html)
- したがって (b) で Search をルートの `index.html`、Admin を `admin/index.html` にすると、dev で `/admin/sources` は Search の HTML になる(逆も同様)。Vite 公式の MPA の説明も「dev では `/nested/` に移動・リンクすればよい」と、末尾スラッシュのページ単位の挙動しか述べていない。Admin の E2E は深いリンクの再読み込み・相対 `goto('sources')` を多用しているので、(b) では dev 用の書き換えミドルウェア(`configureServer` のプラグイン)を自作する必要がある。`vite preview` も同じ関数を使う(`node.js:35784`)。
- (c) では各 dev サーバーが 1 つの SPA なので、既定の `'spa'` のままでよい(`base: '/search/'` の dev サーバーで `/search/xxx` → `/index.html` → Search の HTML)。

### 3.3 Vite 8 の設定名の変更(実装時の注意)

- `build.rollupOptions` は `build.rolldownOptions` の非推奨の別名(Vite 公式 build options・移行ガイド。インストール済みの型定義にも `@deprecated Use rolldownOptions instead.`)。(b) を採る場合も `build.rolldownOptions.input` で書く。
- `output.manualChunks` のオブジェクト形式は削除、関数形式は非推奨(代替は Rolldown の `codeSplitting`)。(c) では不要。
- 設定の共有は `mergeConfig(defaults, overrides)`(Vite 公式 JavaScript API。オブジェクト形式のみ受け付ける)。例: 共通部分(`vue()`・`vuetify({...})`・`resolve.alias`・`server.proxy`)を 1 つのモジュールに置き、`vite.config.ts`(Admin。`base: '/admin/'`+`test`)と `vite.search.config.ts`(`base: '/search/'`・`root`/入力の HTML・`build.outDir`)で使う。具体の形(Search の HTML の置き場、`root` を変えるか、`outDir` の名前)は P3 で決める。

### 3.4 (c) の場合に変わるファイル(前提タスクへの申し送りの材料。実装はこのタスクの範囲外)

| ファイル | 変更 |
|---|---|
| `apps/web/vite.search.config.ts`(新規。名前は案) | `base: '/search/'`、Search の HTML を入力、`build.outDir: 'dist-search'`(案)、共通設定は `mergeConfig` |
| Search の HTML(新規。置き場は P3) | `src/search/main.ts` を読み込む。タイトル・favicon(Admin と同じくインライン SVG で `/favicon.ico` を要求させない) |
| `apps/web/package.json` | `build` を `typecheck → vite build → vite build --config vite.search.config.ts`、`dev:search` を追加(名前は案) |
| `apps/web/tsconfig.node.json` | `include` に新しい設定ファイル |
| `apps/web/Dockerfile` | builder の COPY に新しい設定と HTML、runtime に `COPY --from=builder /app/dist-search /usr/share/nginx/html/search`。`HEALTHCHECK` は `/admin/` のまま(api の EP-13 の判定と同じ先。Search も確認するかは P3) |
| `apps/web/nginx/default.conf` | `= /search` 301・`/search/`(`try_files $uri /search/index.html`+`no-cache`)・`/search/assets/`(`=404`+immutable+gzip)を Admin と同じ形で追加。`= /` の 302 の行き先を `/search/` へ |
| `apps/web/playwright.config.ts`・`tests/support/shared/e2eServer.ts` | Search 用の 2 つ目の `webServer`(別ポート・`--strictPort`・到達しない転送先)と project(`testDir`・`use.baseURL`)。Admin の project は不変 |
| `.gitignore`・`.dockerignore`・`.prettierignore`・`eslint.config.js` の ignores | `dist-search/` を追加 |
| Vitest | 既存の `vite.config.ts` の `test.include`(`src/**/*.test.ts`)で `src/search/` のテストも動く。ただしその環境の `import.meta.env.BASE_URL` は `/admin/` なので、Search のルーターのテストはメモリ履歴を渡す(Admin と同じ作り) |

### 3.5 Search View の URL: `/search/` と `/` の比較

| 案 | 概要 | 利点 | 欠点・リスク | 相性 |
|---|---|---|---|---|
| **`/search/`(推奨)** | `base: '/search/'`。`/` は 302 で `/search/` へ | Admin と同じ location の形を写せる。`location / { return 404; }` を保てる。将来の別画面(Chat View など)を並べやすい。dev・E2E の作りも Admin と対称 | ルートを開くと 302 を 1 回挟む。URL が少し長い | 高 |
| `/` | `base: '/'`。Search の `index.html` を Nginx の `location /` のフォールバックに | 入口が最短。302 が不要 | `/` 直下の未知のパスがすべて Search の `index.html`(200)になる(A 2.2 の「上記以外は Nginx の 404」が変わる)。Search の `assets/` がルート直下の `/assets/` を占める。将来の画面追加はルート直下の名前空間と競合しうる | 中 |

Vue Router の公式は、サブフォルダに置くときはルーターの `base` を合わせ、Nginx は `try_files $uri $uri/ /index.html` の形でフォールバックすると説明している(サブフォルダではパスを読み替える)。どちらの案もこの範囲で実現できる。

### 3.6 型生成(HO-91 の (2)(3))の実現方法

**Hey API 0.99.0 の複数入力の扱い**

| 方法 | 概要 | 利点 | 欠点 | 相性 |
|---|---|---|---|---|
| **設定の配列(推奨)** | `export default defineConfig([{ input: …/admin-v1.json, output: …/src/admin/api/generated, plugins }, { input: …/search-v1.json, output: …/src/search/api/generated, plugins }])` | 1 本の設定・1 回の `openapi-ts` 実行。`LORELEY_GEN_OUT` の切り替えがそのまま両方に効く。ジョブごとにプラグインを変えられる | 特になし | 高 |
| `input`・`output` の同じ長さの配列(ジョブの行列) | `input: [a, b], output: [x, y]` | 記述が短い | プラグインの設定を両方で共有する形になる(Search で `infiniteQueryOptions` だけ変える等ができない)。0.99.0 の公式ドキュメントでの型の記述は配列を明記していない(例のみ) | 中 |
| 設定ファイルを 2 本(`-f`) | `openapi-ts -f openapi-ts.search.config.ts` | ファイルごとに独立 | スクリプト・`tsconfig.node.json`・Dockerfile の COPY が増える | 低 |
| `input` 配列+単一 `output`(マージ) | 2 つの OpenAPI を 1 つの出力にまとめる | — | クライアント・`baseUrl` が 1 つになり、Admin・Search の分離(R2・R3 の境界)が崩れる。操作名の衝突回避(SD' の operationId 規則)に依存する | 不適 |

- 0.99.0 での裏取り: インストール済みの `node_modules/@hey-api/openapi-ts/dist/index.d.mts` に `defineConfig(config: LazyOrAsync<ReadonlyArray<UserConfig>>): Promise<ReadonlyArray<UserConfig>>` のオーバーロードがある。CLI は `-f, --file <path>`(設定ファイルの指定)と `-i`/`-o` の複数値を持つ(`dist/run.mjs:34`)。
- 出力ディレクトリごとに `client.gen.ts`(シングルトンのクライアント)が生成され、`baseUrl` は各 OpenAPI の `servers` から入る(Admin の生成物で確認)。Search 側は `/api/search/v1` になり、Admin の `configureApiClient()`(interceptor など)と独立する。Search 用のクライアント設定(`parseAs: 'json'`・`responseValidator` など、Admin の 5.1・5.3 の扱いを流用するか)は P3 で決める。
- `@tanstack/vue-query` プラグインを Search でも使うなら、Search の一覧のページングが `limit`/`offset` 型のとき `*InfiniteOptions` が出るかは**未確認**(Admin では `page` を持つ EP で出たため `infiniteQueryOptions: false` にした経緯がある)。ページング方式(ゲート 2・3 の論点)に合わせて P3 で設定する。

**`gen:api` / `gen:api:check` への載せ方(推奨形)**

1. `scripts/gen-api.sh`: Admin の書き出しの次に `uv run --locked --project ../api python -m loreley_api.search.openapi_export "$out_dir/openapi/search-v1.json"` を 1 行足す。`openapi-ts` の実行は 1 回のまま(設定の配列で 2 ジョブ)。
2. `openapi-ts.config.ts`: 上記の配列にする(`baseDir` の扱いは不変)。
3. `scripts/gen-api-check.sh`: `diff -r "$tmp_dir/src/search/api/generated" src/search/api/generated || status=1` を 1 行足す。`openapi/` は既存の `diff -r` でディレクトリ全体を比べているので、`search-v1.json` 用の追加は要らない(SD' 8 章の参考の記述は不要な 1 行を含む)。
4. コミット: `apps/web/openapi/search-v1.json` と `apps/web/src/search/api/generated/` をコミットする(Admin と同じ方針。E 11.1。Dockerfile は型生成をしない前提なので、コミットが必要)。
5. ignore: `.prettierignore` に `src/search/api/generated/` と `openapi/search-v1.json`(現状はファイル名指定のため)。ESLint の ignores に Search の生成ディレクトリ(`openapi/` は既に全体が対象外)。依存ルール(R2・R3 相当)を Search のゾーンにも作るかは FMOD の設計(P3)。
6. CI: `.github/workflows/ci.yml` と `.github/scripts/ci_changes.py` は変えない(`openapi` ジョブは `apps/api/.*`・`apps/web/.*` の変更で動き、`gen:api:check` が両方を検査する)。README の「CI」の説明(`gen:api:check` が何を比べるか)を更新する。
7. 時期: このタスクは設計のみなので、(2)(3) は **Search View の実装タスク(またはその前提タスク)で同時に**入れる、と HO に書く。(2) だけ先に入れると、SD' 8 章が避けた「利用側のない生成物」が残る。

---

## 4. 出典

| 情報 | URL | 公開/更新日 | 種別 |
|---|---|---|---|
| Vite の MPA(`rolldownOptions.input`、出力 HTML の位置はソースの位置に従う、dev で `/nested/`)、Public Base Path(`import.meta.env.BASE_URL`) | https://vite.dev/guide/build | 調査日に閲覧(v8.4.1 の表示) | 公式 |
| `appType`(`spa`/`mpa`/`custom`)と `base` | https://vite.dev/config/shared-options#apptype | 同上 | 公式 |
| `build.outDir`・`build.emptyOutDir`・`build.rolldownOptions`(`rollupOptions` は非推奨の別名) | https://vite.dev/config/build-options | 同上 | 公式 |
| Vite 8 の移行(`rollupOptions` → `rolldownOptions`、`manualChunks` の削除・非推奨) | https://vite.dev/guide/migration | 同上 | 公式 |
| `mergeConfig` | https://vite.dev/guide/api-javascript#mergeconfig | 同上 | 公式 |
| dev サーバーの `htmlFallbackMiddleware`(ルートの `/index.html` へ書き換え) | https://raw.githubusercontent.com/vitejs/vite/main/packages/vite/src/node/server/middlewares/htmlFallback.ts | main(調査日) | 公式リポジトリ。インストール済み 8.3.8 の `dist/node/chunks/node.js:17000-17037` と同一であることを確認 |
| Vite 5 でフォールバック実装を内製化した経緯 | https://github.com/vitejs/vite/pull/14756 | 2023 | 公式リポジトリの PR(検索結果の要約のみで、本文は未読) |
| Hey API の複数ジョブ・ジョブの行列・入力のマージ、設定ファイルの読み込み | https://heyapi.dev/openapi-ts/configuration | 調査日に閲覧(版の記載なし) | 公式 |
| Hey API 0.99.0 の `defineConfig` の配列オーバーロード・CLI の `-f` | `apps/web/node_modules/@hey-api/openapi-ts/dist/index.d.mts`・`dist/run.mjs` | 0.99.0 | 実物(インストール済みパッケージ) |
| Playwright の複数 `webServer`(配列)・`baseURL` | https://playwright.dev/docs/test-webserver | 調査日に閲覧 | 公式 |
| Vue Router の history モードとサーバー設定(Nginx の `try_files`、サブフォルダは base を合わせる) | https://router.vuejs.org/guide/essentials/history-mode.html | 調査日に閲覧 | 公式 |
| Nginx の `try_files` と location の優先順位 | https://nginx.org/en/docs/http/ngx_http_core_module.html#try_files | 調査日に閲覧 | 公式 |

---

## 5. 確度と不確かな点

**確認済み(一次情報・実物で裏取り)**

- Vite 8.3.8 の dev/preview サーバーは、該当 HTML のないパスをルートの `/index.html` に書き換える(公式ソースとインストール済みの実物の 2 か所)。
- `build.rollupOptions` は Vite 8 で非推奨の別名(公式ドキュメント 2 ページと型定義)。
- `outDir` が root 内なら既定で空にされる(公式)。→ (c) で Search の出力を `dist/` の下に置かない理由。
- Hey API 0.99.0 は設定の配列を受け付ける(公式ドキュメントとインストール済みの型定義)。
- Search の OpenAPI の書き出し口は実装済みで、外部に接続しない(`openapi_export.py` を読んで確認)。
- 既存の `gen-api-check.sh` は `openapi/` 全体を比べている(スクリプトを読んで確認)。

**推測・未検証**

- (b) で共通モジュールが共通チャンクに分かれること(Rolldown の一般的な挙動。本プロジェクトのビルドでは試していない)。
- (a) で Admin の E2E が `baseURL` `/admin/` のまま動くこと(相対 `goto` の性質からの推測)。
- (c) の 2 本目の dev サーバーと Vitest・`vue-tsc`・ESLint の組み合わせに問題がないこと(設定上は問題ない見込みだが、実機での確認はしていない。実装タスクで確認する)。
- 2 回の `vite build` によるビルド時間・イメージサイズの増分(未計測)。
- Search で `@tanstack/vue-query` プラグインが `*InfiniteOptions` を出すかどうか(Search の OpenAPI からまだ生成していないため未確認)。
- Hey API の公式ドキュメントには版の記載がなく、配列設定が導入された版は未確認(0.99.0 で使えることは型定義で確認済みなので、このプロジェクトには影響しない)。

**依頼者が判断すべきこと(ゲート 1 の材料)**

- 置き場の URL: `/search/`(推奨)か `/` か。
- ビルド構成: (c)(推奨)か (b)・(a) か。(c) の場合、Search の出力ディレクトリ名・設定ファイル名・HTML の置き場は P3 で決める。
- `web` の `HEALTHCHECK`(と api の EP-13 の `web` 判定)を Search も含めて確認するように広げるか(現状は `/admin/` のみ。推奨は現状維持で、変えるなら別の HO)。

---

## 6. 未解決事項・次工程への申し送り

- P1・ゲート 1: 1 章の推奨と 3.1・3.5 の比較表を選択肢として示す。
- P3(フロントエンド設計): 3.3・3.4 の具体(設定ファイルの分割と `mergeConfig`、Search の HTML・`outDir`、`playwright.config.ts` の project の分け方、Search の API クライアントの設定、Vue Query プラグインの設定)と、FMOD-U-7(`shared/` の範囲)・Search 用の依存ルールのゾーン。
- P4(A v0.9 への追記): BAPI-U-4 の解消(2.2 の `/` と Search View の行、`/search/…` の行の追加)、HO-91 の (2)(3) の決定(3.6 の手順)、前提タスク(Nginx・Dockerfile・`package.json`・`playwright.config.ts`・`gen-api*.sh`・`openapi-ts.config.ts`・ignore 類・README の CI の説明)の HO。SD' 8 章の参考の「`gen-api-check.sh` に `search-v1.json` の diff を足す」は不要である旨も、HO の注記に書くとよい。
- 不審な内容(ページ内の指示めいた記述)は見つからなかった。
