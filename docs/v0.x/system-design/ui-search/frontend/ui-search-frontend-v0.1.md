# Search View フロントエンド設計書 v0.1

- 版: v0.1(新規)
- 更新日: 2026-12-08
- 前版: なし
- 改訂の要点: Search View(利用者向けの検索画面)のフロントエンドの設計を新しく書く。アーキテクチャ(第 I 部)とモジュール構成(第 II 部)を 1 本にまとめる(タスクのゲート A の A-1)。Admin View のフロントエンド設計(E・F)と同じ内容は E・F の節を参照し、本書は Search 固有の差分だけを書く。機能設計の未決 SF-U-3・SF-U-4・SF-U-5 と、UI 仕様が本書に委ねた事項(前の結果を残すか、部品の置き場など)に答える。
- 出典: タスク `20261208_create_search_view_design` のフェーズ P3(作業プラン 0002)。確定事項の出典は 0001(要件の確認)・0003(ゲート A)・0007(ゲート 1。VG1-n)・0010(ゲート 2。VG2-n)・0014(ゲート 3。VG3-n)・0017(ゲート 4。VG4-n)。
- 状態: **本書が決めた判断(SFE-P-1〜26)は、ゲート 3(2026-12-08。作業記録 0014 の VG3-1〜4)で、すべて推奨どおり確定した**。ID の接頭辞 `SFE-P` は変えず、区分を「確定(VG3-n)」とする(機能設計書・UI 仕様と同じ方式)。SFE-K は、0001・0003・0007・0010・0017(ゲート 4。VG4-n)で確定した事項の引用。未決(SFE-U)は実装時の確認事項として残る。
- 同一 v0.1 内の更新(2026-12-08。ゲート 3 の回答の反映): SFE-P-1〜26 の区分を「案」から「確定(VG3-n)」にし、各節の見出し・17 章・20.3 を合わせた。内容は変えていない。対応は VG3-1 = SFE-P-9、VG3-2 = SFE-P-7、VG3-3 = SFE-P-4・5・26、VG3-4 = それ以外の SFE-P と RF-1〜16。
- 同一 v0.1 内の更新(2026-12-08。レビュー(作業記録 0016 の R-S)への対応): 5.6・5.7・9.1・14 章・SFE-P-23(同じ条件の「検索」の `refetch()` は検索の対象のときだけ。`refetch()` が `enabled: false` を無視するための補足で、VG3-4 の意図は変えない)、6 章(非 JSON の 4xx の行)、12.1・12.2・16 章・11 章の「推奨」「案」の表記を確定に、関連文書の表(E v0.7・F v0.9・DS v0.3)、0.2・18 章(HO 番号の対応)、13.1(「4 つ」)、3.6(CI の事実)、17 章 RF-16・20.5 I-175(反映済み)。
- 同一 v0.1 内の更新(2026-12-08。PR #107 の外部レビューへの対応。作業記録 0021): 3.4・5.6・9.2・16 章に長い URL の HTML 取得の 414(既知の制約)と配信の完了条件(Docker イメージ経由の確認)、5.6 に範囲外ページの補正に使う `total` の条件(9.1 のテストにも追加)、5.6・5.7 に「データソースの選択を外す」を SEP-03 に依存せず出すこと(414 の回復操作の切り替えを含む。VG2-4 の細部の変更)、5.4 に手動の再試行と自動の再試行の関係を足した。
- 同一 v0.1 内の更新(2026-12-08。ゲート 4 の回答の反映。作業記録 0017 の VG4-1): `shared/theme/icons.ts` に足すアイコンに `mdiMagnify`(0 件表示の虫眼鏡)を加え、`mdiChevronUp`・`mdiMagnify` の 2 つにした(11 章・12.1・20.1・SFE-K-7)。再レビューへの対応として、5.6「検索の実行」の行・14 章・SFE-P-23 に、キーワードが長すぎるときは URL を変えず入力欄にエラーを出すだけ(UI 5.3)であることを明記し、冒頭の状態と 0.1 の凡例の出典に 0017 を足した(決定の内容は変えていない)。
- 同一 v0.1 内の更新(2026-12-08): 外部仕様の調査 R3(`agent_tasks/20261208_create_search_view_design/research/search-frontend-external-specs.md`)を根拠に加えた。3.2(`root`・`cacheDir` を絶対パスに)、9.2(Admin の `testIgnore`、`globalSetup`、Search の開発サーバーが常に起動すること)、5.7・5.8(取り消しの条件、`isFetchNextPageError` の判定順)、16 章の ST-7、20 章(20.1・20.3 の SFE-P-1・22、20.4、20.6)を更新した。案の区分は変えていない。

### 関連文書と略号(いずれも `docs/v0.x/` 配下)

| 略号 | 文書 |
| --- | --- |
| SF | `system-design/ui-search/ui-search-functions-v0.1.md`(Search View 機能設計) |
| UI | `ui-design/search-view-v0.1.md`(Search View UI デザイン仕様。モック `ui-design/mockups/search-view-v0.1.html`) |
| DS | `ui-design/design-system-v0.1.md`〜`v0.3.md`(v0.3 の 11 章が Search の流用方針。確定(VG2-4)) |
| E | `system-design/ui-admin/frontend/ui-admin-frontend-architecture-v0.7.md`(Admin フロントエンドのアーキテクチャ。本書の節の参照は v0.6 から変わらない節を指す。本書の反映後の版) |
| F | `system-design/ui-admin/frontend/ui-admin-frontend-module-structure-v0.9.md`(Admin フロントエンドのモジュール構成。同上) |
| A | `system-design/api/api-base-design-v0.9.md`(api 共通基本設計。申し送り HO の正本) |
| S | `system-design/api/search/search-api-v0.2.md`(Search API 仕様。SEP-01〜03) |
| SC・SD' | `system-design/api/search/search-api-architecture-v0.2.md`・`search-api-module-structure-v0.2.md` |
| R1・R2 | タスクの調査 `agent_tasks/20261208_create_search_view_design/research/search-view-build-and-codegen.md`・`nginx-access-log-query.md` |

---

## 0. この文書について

### 0.1 区分の凡例

| 区分 | 意味 |
| --- | --- |
| 確定 | 作業記録 0001・0003・0007・0010・0017(ゲート 4。VG4-n)でユーザーが確定した事項。出典(VG1-n など)を付ける |
| 確定(VG3-n) | 本書が設計し、ゲート 3(作業記録 0014)でユーザーが確定した判断(SFE-P-n) |
| 案 | ユーザー未確認の判断。本書の SFE-P には残っていない(19 章の「提案」は本書の設計に含めない) |
| 事実 | コード・設定・実行で確かめた事実。出典(`path:line`・実行の記録)を付ける |
| 推測・導出 | 確認していない推測、または他の確定事項からの導出。そう明記する |
| 未決 | 判断できない、または実装時に確かめる事項(SFE-U-n)。確認方法を付ける |

### 0.2 ID 体系

- 確定・本書が決めた判断・未決: `SFE-K-n` / `SFE-P-n` / `SFE-U-n`(20 章が一覧の正本)。`SFE-P` はゲート 3 で確定した(区分は各行の「確定(VG3-n)」。ID は変えない)。
- 既存設計との不整合: `I-170`〜`I-179`(本書の予約範囲。20.5)。
- 前提タスク: `ST-n`(16 章)。他文書への反映点: `RF-n`(17 章)。申し送り: `申送-F-n`(18 章。A v0.9 の 9.2.17 で HO 番号を振った。対応は 18 章)。
- 依存ルール: Search 側の規則は `SR-n`(13 章)。Admin の `R1`〜`R17`(F 6 章)と番号を共有しない。

### 0.3 本書が決めないこと

- 機能・文言・見た目(SF・UI が正)。本書は SF・UI の確定事項を変えない。食い違いは 20.5 に書く。
- Nginx・Dockerfile・compose・CI の**実装**(スコープ外。0001)。本書は方針を決め、実施は前提タスク(16 章)に渡す。
- Admin View の機能・見た目の変更(スコープ外)。Admin のコードの変更は、本書が求めるもの(12 章の移動・追加)に限り、前提タスクとして実施する。

---

# 第 I 部 アーキテクチャ

## 1. 位置づけ

### 1.1 範囲

Search View は `/search/` に置く 1 ページの SPA(Q1 検索・結果と、その上に開くダイアログ Q2 本文プレビュー。UI 2 章)。Admin View と同じ `apps/web` の中で、**Search 専用の Vite 設定による別のビルド**にする(確定(VG1-5))。Search API(SEP-01〜03。S)だけを呼び、Admin API は呼ばない。Admin への導線は出さない(確定(VG1-6))。

### 1.2 Admin(E)と共有するもの・違うもの

| 観点 | Admin(E) | Search(本書) | 区分 |
| --- | --- | --- | --- |
| 技術スタック・版の固定(E 2 章) | Vue 3・Vuetify 4.3.4・Vue Router・TanStack Vue Query・Hey API・Vitest・Playwright | **同じ**(依存を足さない。同じ `package.json`) | 導出(VG1-5 の同じ `apps/web`) |
| ビルド | `vite.config.ts`・`base: '/admin/'`・`dist/` | `vite.search.config.ts`・`base: '/search/'`・`dist-search/`(3 章) | 置き場・別ビルドは確定(VG1-5)。ファイル名・出力先は確定(VG3-4。SFE-P-1) |
| 配信 | Nginx の `/admin/`(E 3.3) | Nginx の `/search/`(同じ型。3.4) | 確定(VG3-3。SFE-P-4) |
| テーマ・`defaults`・アイコン | `shared/theme`(E 4.1・DS 3 章) | **同じものを読む**。`createVuetify` は Search が別に呼ぶ(4.1) | 共有は確定(DS v0.3 11 章。VG2-4)。呼び方は確定(VG3-4。SFE-P-8) |
| 共通部品 | `shared/ui` | **同じものを使う**(`StateBlock`・`PageAlert`・`TopProgress`・`TimeText`・`StatusTag`・`FormField`。UI 11.1) | 確定(VG2-4) |
| API クライアント | `admin/api`(E 5.3) | `search/api`。HTTP の汎用部分は `shared/api` を共有(12 章) | 確定(VG3-1・VG3-4。SFE-P-9・10) |
| Query の既定値(E 5.4) | `retry` 1 回など | 再試行の対象が違う(5.4。SF-U-5) | 確定(VG3-4。SFE-P-11) |
| URL が条件の正(E 5.6) | `push`・`replace` の使い分け | **同じ考え方**(5.6) | 確定(VG1-4・SF-P-17) |
| ルーター | 複数 route・`meta`・テンプレート 4 型(E 4.3・4.4) | 1 route。`meta`・テンプレートを使わない(4.2) | テンプレートを使わないことは確定(DS v0.3 11 章)。ルーターの形は確定(VG3-4。SFE-P-8) |
| 状態管理(E 8 章) | Pinia なし。URL とサーバー状態と画面のローカル状態 | **同じ**(7 章) | 導出 |
| a11y(E 9.1・DS 8 章) | | **同じ方針**。Search 固有の規約は UI 8 章(8 章) | 確定(VG2-4) |
| エラーの形(A 5.2・E 6 章) | `ApiError`(`shared/api/apiError.ts`) | **同じ型**。表示の対応は SF 4.3・UI 5.9(6 章) | 確定(SF-P-18)。型の共有は導出 |
| 結果不明(E 6.5) | 書き込みにある | **なし**(Search は読み取りだけ。SF 4.3) | 導出 |
| E2E | `tests/e2e/admin/`・ポート 15173 | `tests/e2e/search/`・ポート 15174(9.2) | 確定(VG3-4。SFE-P-22) |

---

## 2. 技術スタック

E 2 章のとおり。Search のために依存を足さない(確定(VG3-4)。SFE-P-1 の一部)。`@tanstack/vue-query` の `useInfiniteQuery`(5.8)・Vue Router の `createWebHistory` は、既存の依存に含まれる(導出)。

---

## 3. ビルド・配信

### 3.1 置き場と `base`(確定(VG1-5))

- URL は `/search/`。条件はクエリ(5.6)。プレビューは URL を持たない(確定(SF-P-16))。
- 同じ `apps/web` の中で Search 専用の Vite 設定・別ビルドにする。

### 3.2 Vite の設定(確定(VG3-4)。SFE-P-1・2・3)

| 項目 | 値 | 理由 |
| --- | --- | --- |
| 設定ファイル | `apps/web/vite.search.config.ts` | R1 の推奨(c)。Admin の `vite.config.ts` を変えずに足せる |
| 共通部分 | `plugins`(`@vitejs/plugin-vue`・`vite-plugin-vuetify`)・`resolve.alias`(`@` → `src`)・`server.proxy`(`/api`)を、Admin と同じ値にする。共有の方法は、共通部分を関数か定数で 1 か所に置いて両方から読む(`mergeConfig` か、小さな `vite.shared.ts`。どちらにするかは実装で決めてよい) | 設定の二重管理を避ける。Admin の設定の値は変えない |
| `root` | `src/search`(Search の HTML の置き場。3.3)。**設定ファイルからの絶対パス**(`fileURLToPath(new URL('./src/search', import.meta.url))`)で渡す | Vite の開発サーバーは、未知のパスを **`root` 直下の `index.html`** に書き換える(R1。`htmlFallbackMiddleware`)。`root` が `apps/web` のままだと `/search/…` に Admin の `index.html` が返る。`/search/foo` は `base` が剥がされ `src/search/index.html` が返ることを確認済み(R3 2.1)。相対パスの `root` は**作業ディレクトリ**基準で解決される(R3 2.1)ので、実行場所に依存しないよう絶対パスにする |
| `base` | `/search/` | 確定(VG1-5) |
| `build.outDir` | `apps/web/dist-search`(絶対パスで指定) | Admin の `dist/` と分ける。`outDir` は `root` 基準で解決される(R3 2.1)。`dist/search/` にすると Admin のビルドが空にする(`outDir` が `root` 内なら `emptyOutDir` の既定は true。R3 2.1 で確認) |
| `build.emptyOutDir` | `true` を明示 | `outDir` が `root` の外のとき、既定は false で警告を出す(R3 2.1 で確認) |
| `server.port` | `5174`(`strictPort`。SFE-P-3) | Admin の開発サーバー(5173)と同時に起動できるように |
| `cacheDir` | `apps/web/node_modules/.vite-search` を**設定ファイルからの絶対パス**(`fileURLToPath(new URL('./node_modules/.vite-search', import.meta.url))`)で渡す | 相対パスは `root` 基準で解決され、`node_modules/.vite-search` と書くと `src/search/node_modules/.vite-search` になる。未指定の既定は `root` から最も近い `package.json` のディレクトリの `node_modules/.vite`(= Admin と同じ場所)で、事前バンドルのハッシュに `root` が入るため、共有すると 2 つの開発サーバーが互いのキャッシュを作り直す(R3 2.1 でソースを確認。共有したときの具体の症状は事例からの推測) |
| `server.fs.allow` | 指定しない | 既定は workspace の探索で、このリポジトリでは `apps/web`(Admin と同じ値)。`src/shared`・`node_modules` を読める(R3 2.1 で確認) |
| `envDir`・`publicDir` | 指定しない(任意で `envDir` を `apps/web` の絶対パス、`publicDir: false` にしてよい) | どちらも `root` 基準(R3 2.1)。現在 `apps/web` に `.env*`・`public/` はないので影響はない。将来足すと Search だけが読まないので、足すときに揃える |
| `test` | 書かない | Vitest は `vite.config.ts` の 1 つで Admin と Search の両方を実行する(9.1) |
| `styles.configFile`(vite-plugin-vuetify) | `src/shared/theme/settings.scss` を `apps/web` 基点の絶対パスで渡す | 相対パスは Vite の `root` 基準で解決され(R3 2.2 で確認)、`src/search/src/shared/...` になって壊れる |

- 採らなかった案(R1 の比較): (a) 1 つの Vite 設定に複数の入口(MPA)— 同じビルドになり VG1-5 に合わない。(b) Search を別パッケージ(`apps/search-web`)— 依存・設定の二重管理。(c') `root` を `apps/web` のまま `search.html` を置き、開発サーバーに書き換えの小さなプラグインを足す — 自前のミドルウェアを保守することになる。`root` の変更で済むなら不要(R3 で `root` の変更の外部仕様は確認できた。ST-3 の実機確認(SFE-U-1)で問題が出たときの代替として残す)。

### 3.3 Search の HTML と入口(確定(VG3-4)。SFE-P-2)

- `apps/web/src/search/index.html`: `<html lang="ja">`、`<title>文書を検索 - Loreley</title>`(UI 4 章の未入力の題名)、`<div id="app">`、`<script type="module" src="./main.ts">`。ファビコンは Admin の `index.html` と同じインラインの SVG を複製する(Nginx が `/favicon.ico` を 404 にするため。`apps/web/index.html:6-10` の注記と同じ理由)。
- 入口は `apps/web/src/search/main.ts`(4.1)。
- `src/` の下に HTML を置くのは、`root` を `src/search` にするため(3.2)。Dockerfile は `src` を丸ごとコピーしている(事実。`apps/web/Dockerfile:37`)ので、コピーの対象を足す必要はない(導出)。`tsconfig.app.json` の `src/**/*.ts`・`*.vue` に Search のコードが自動で入る(事実。2.4 の要点。F 2.4)。

### 3.4 本番の配信(Nginx。確定(VG3-3)。SFE-P-4。実装は前提タスク ST-1)

Admin の location(E 3.3。事実: `apps/web/nginx/default.conf:27-55`)と同じ型で、`/search/` の location を足す。

| location | 内容 | Admin の対応 |
| --- | --- | --- |
| `= /search` | `return 301 /search/;` | `= /admin`(`:31-32`) |
| `/search/` | `try_files $uri /search/index.html;`・`Cache-Control: no-cache`(SPA フォールバック。`/search/` 配下の未知のパスは `index.html` の 200) | `/admin/`(`:39-41`) |
| `/search/assets/` | `try_files $uri =404;`・`Cache-Control: public, max-age=31536000, immutable`・gzip(Admin と同じ設定) | `/admin/assets/`(`:48-55`) |
| `= /` | `return 302 /search/;`(行き先を `/admin/` から替える) | 現在は `302 /admin/`(`:27-28`) |

- `/` の行き先の変更は、**Search View の実装・配信と同時に**行う(確定(VG1-5))。Search の `dist-search/` が配信されていない状態で `/` を `/search/` に向けると、`/search/index.html` がなく 404 になるため、ST-1(Nginx)と ST-2(Dockerfile)は同じ変更で入れる(確定(VG3-3)。SFE-P-26)。
- `absolute_redirect off`(`:13`)と `location / { return 404; }`(`:22-23`)はそのまま。`/api/` の location(`:59-`)も変えない(Search API は `/api/` の中継で届く。A 2.2)。
- **ヘルスチェック**は `/admin/` のまま(E 3.6。`HEALTHCHECK` と Admin の EP-13 が使う)。Search のための確認は足さない(確定(VG3-3)。SFE-P-5。理由: 同じ Nginx・同じイメージなので、`/admin/` が応答すれば `/search/` も配信できる。`dist-search` の欠落はビルドの失敗で検出する(3.6))。ヘルスチェックを足さない代わりに、配信(ST-1・ST-2)の完了条件として、Docker イメージ経由の確認(16 章の「配信の完了条件」)を行う。既存の E2E は Vite の開発サーバーを使い、Dockerfile・Nginx を通らないため。
- アクセスログの `q`(HO-93・Issue #99)は本書のスコープ外。Search View の配信の前に #99 の対策を入れる前提がある(Issue #99 の題名。SF 3.6)。#99 の対象に Referer と `/search/` の HTML 取得の行が加わること(確定(VG1-4)の申し送り)は、SF 7.2 の申送案-c のとおり。

### 3.5 Docker のビルド(確定(VG3-3)。SFE-P-5。実装は前提タスク ST-2)

- ビルドの段: `COPY` に `vite.search.config.ts`(と共通設定のファイルを作るならそれも)を足す。`npm run build` が Admin と Search の両方を作る(3.6)。
- 配信の段: `COPY --from=builder /app/dist-search /usr/share/nginx/html/search` を足す(Admin の `:47` と同じ形)。
- `.dockerignore`・`.gitignore`・`.prettierignore` に `dist-search/` を足す。ESLint の `loreley/ignores` にも足す(`apps/web/eslint.config.js:608`)。

### 3.6 `package.json` のスクリプト(確定(VG3-4)。SFE-P-6。実装は前提タスク ST-3)

| スクリプト | 変更 |
| --- | --- |
| `build` | `npm run typecheck && vite build && vite build --config vite.search.config.ts`(型検査は 1 回。`tsconfig.app.json` が両方を含む) |
| `dev:search` | 新設。`vite --config vite.search.config.ts` |
| `preview:search` | 足さない(要件にない。必要なら実装で足してよい) |
| `typecheck` | 変えない。`tsconfig.node.json` の `include` に `vite.search.config.ts` を足す |
| `test`・`lint`・`format` | 変えない(Search のファイルを自動で含む) |
| `test:e2e` | 変えない(Playwright の設定で 2 つのプロジェクトを持つ。9.3) |
| `gen:api`・`gen:api:check` | スクリプトの中身を変える(5.2) |

- `build` を 1 つにまとめる理由: CI の `web` ジョブ・Dockerfile が `npm run build` を呼ぶので、Search の型・ビルドの失敗を同じ入口で検出できる(事実: CI の `web` ジョブが `npm run build` を実行する。`.github/workflows/ci.yml:128`)。ビルド時間の増加は R1 の未確認事項(SFE-U-9)。

---

## 4. アプリ構成

### 4.1 起動の組み立て(確定(VG3-4)。SFE-P-8)

`src/search/main.ts` が、Admin の `src/main.ts`(E 4.1)と同じ順で組み立てる。

1. `import 'vuetify/styles'`・`import '@/shared/theme/global.css'`(Admin と同じ。F 2.4)。
2. `configureSearchApiClient()`(`@/search/api`。5.3)を 1 回呼ぶ。
3. `createApp(App)` に、`setupVuetify()`(`search/app/setupVuetify.ts`。`shared/theme` の `vuetifyDefaults`・`displayOptions`・`iconOptions`・`lightTheme` と、日本語のロケールで `createVuetify` する。Admin の `admin/app/setupVuetify.ts` と同じ内容)、ルーター(4.2)、`VueQueryPlugin`(Search 専用の `QueryClient`。5.4)を登録して `#app` にマウントする。

- `createVuetify` を Search が別に呼ぶのは、Search が Admin の `admin/app` を import できない(13 章の SR-1)ため。設定の値は `shared/theme` にあり、2 つの `setupVuetify` の差は呼ぶ側だけ(数行の重複)。`VuetifyOptions` を `shared/theme` に移して両方が読む案は、Admin の変更が増えるので採らない(確定(VG3-4)。SFE-P-8。12 章)。
- `displayOptions`(`mobileBreakpoint: 'md'`)は Admin のサイドバーのための値(事実。`src/shared/theme/display.ts`)。Search の画面は `useDisplay().mobile` を使わず、幅の切り替えは UI 7 章の値(600px・840px・1145px)を CSS のメディアクエリか `useDisplay` の `width` で書く。共有の `displayOptions` はそのまま渡す(差し替えない)(確定(VG3-4)。SFE-P-8。理由: DS 3 章の設定を 1 組に保つ)。

### 4.2 ルーター(確定(VG3-4)。SFE-P-8)

- Vue Router を使う。`createWebHistory(import.meta.env.BASE_URL)`(`/search/`)。route は 1 つ(`name: 'search'`、`path: '/'`、`component: SearchPage`)。
- 未知のパス(`/search/foo` など。Nginx のフォールバックで `index.html` が返る)は、`{ path: '/', query: to.query }` に `replace` で置き換える(catch-all の `redirect`)。404 の画面は作らない(Search は 1 ページ。UI に 404 の画面がない)。
- route `meta`・ガード・テンプレートは使わない(DS v0.3 11 章の訂正。確定(VG2-4))。
- 採らなかった案: ルーターを使わず `history.pushState`・`popstate` を自前で扱う — `push`・`replace`・「戻る」での再描画を自前で書くことになり、Admin(E 5.6)の書き方と揃わない。

### 4.3 シェルと `document.title`(確定(VG3-4)。SFE-P-24)

- シェル(上部バー 48px と `main`)は `search/components/SearchShell.vue`(UI 4 章)。ナビ・Admin への導線なし(確定(VG1-6))。
- `document.title` は UI 4 章の 3 つの形。URL の条件(5.6)から純粋関数 `searchTitle(conditions)`(`search/lib/title.ts`)で作り、ページが `watchEffect` で反映する。Admin の `useDocumentTitle`(`admin/composables/useDocumentTitle.ts`)は接尾辞が「Loreley 管理」に固定で、`admin/` にある(SR-1 で import できない)ので使わない。

---

## 5. データ取得層

### 5.1 全体の流れ

E 5.1 と同じ形(生成 SDK → 生成クライアント(interceptor で `ApiError` に正規化) → Query → 画面)。違いは次のとおり。

- Search は読み取り(GET)だけで、mutation・invalidate・ポーリングがない(導出。S)。
- 生成 SDK と Query の Options は `search/api/generated/`(5.2)。Admin の生成物とは別のモジュールで、生成クライアント(`client.gen.ts` の `client`)も別のインスタンス(R3 2.3 で確認。生成物の実物は ST-4 で確かめる)。

### 5.2 型生成(HO-91 の (2)(3)。確定(VG3-2)。SFE-P-7。実装は前提タスク ST-4)

| 項目 | 内容 |
| --- | --- |
| OpenAPI の書き出し | `gen-api.sh` に `uv run --locked --project ../api python -m loreley_api.search.openapi_export "$out_dir/openapi/search-v1.json"` を足す(Admin の行と同じ形。`apps/web/scripts/gen-api.sh` の Admin の行の次) |
| 生成の設定 | `openapi-ts.config.ts` を `defineConfig([admin, search])` の配列にする(Hey API 0.99.0 の配列の多重定義。R1 で確認)。Admin の要素は今の設定と同じ値。Search の要素は `input: openapi/search-v1.json`・`output: src/search/api/generated`・プラグインは Admin と同じ(`@hey-api/client-fetch`・`@hey-api/typescript`・`@hey-api/sdk`・`{ name: '@tanstack/vue-query', infiniteQueryOptions: false }`)。`LORELEY_GEN_OUT` の扱いも同じ |
| 差分の検査 | `gen-api-check.sh` に `diff -r "$tmp_dir/src/search/api/generated" src/search/api/generated \|\| status=1` を足す。`openapi/search-v1.json` は既存の `diff -r "$tmp_dir/openapi" openapi`(`gen-api-check.sh:14`)が比べるので、行は足さない |
| コミット | `apps/web/openapi/search-v1.json` と `apps/web/src/search/api/generated/` をコミットする(Admin と同じ。E 5.2) |
| lint・format の対象外 | `.prettierignore` に `src/search/api/generated/` と `openapi/search-v1.json` を足す(今は `openapi/admin-v1.json` をファイル名で挙げている。事実: `apps/web/.prettierignore`)。ESLint は `openapi/` を丸ごと除外済み(`eslint.config.js:608`)で、生成ディレクトリだけを足す(`GENERATED_DIR`(`:52`)を 2 つの配列にする) |
| CI | `ci.yml`・`ci_changes.py` は変えない。`apps/api/.*` と `apps/web/.*` の変更で `openapi` ジョブが動く(事実: `.github/scripts/ci_changes.py:128-144`)。ルートの `README.md` の「CI」の説明に、`gen:api:check` が Search の生成物も検査することを書き足す |
| 書き出しの口の注記 | `apps/api/src/loreley_api/search/openapi_export.py` の docstring の「書き出した JSON はコミットしない」(事実: 同ファイル 9〜12 行)を、本書の決定に合わせて直す(I-173) |

- SDK と Options の名前は operationId から作られる(導出): `search_documents` → `searchDocuments`・`searchDocumentsOptions`、`fetch_document` → `fetchDocument`・`fetchDocumentOptions`、`list_search_sources` → `listSearchSources`・`listSearchSourcesOptions`(operationId は `apps/api/src/loreley_api/search/routers/` の関数名。Admin の生成物の名前の付き方からの類推。ST-4 で生成して確かめる。SFE-U-3)。
- 配列の各要素は別々のジョブとして生成され、出力先ごとに独立した `client.gen.ts` ができる。`baseUrl` はそのジョブの OpenAPI の `servers[0].url`(Search は `/api/search/v1`)が入る(R3 2.3 で確認)。
- `infiniteQueryOptions: false` にする理由: Admin と同じ(生成される `*InfiniteOptions` は内部に `@ts-ignore`・`as any` を含む。`openapi-ts.config.ts` の注記)。SEP-01・02 は `offset` を持つので、無効にしなければ生成される(R3 2.3 で確認)。プレビューの追記(5.8)は手書きの `infiniteQueryOptions` で作る。
- 採らなかった案: (a) HO-91 の (1) のまま(コミットしない・CI に載せない)— Search View が型を使うので、生成物がないとビルドできない。(b) 生成物をコミットせずビルドの前に生成する — `gen-api.sh` は `apps/api` の Python 環境(uv)が要り、`web` の Docker ビルドに Python を持ち込むことになる。Admin の前例(コミット)と揃える。

### 5.3 API クライアント(確定(VG3-4)。SFE-P-10)

`search/api/client.ts` の `configureSearchApiClient()` が、Search の生成クライアントを 1 回だけ設定する(冪等。Admin の `configureApiClient` と同じ判定。事実: `apps/web/src/admin/api/client.ts:147-166`)。

| 設定 | 値 | Admin(E 5.3)との差 |
| --- | --- | --- |
| `baseUrl` | 設定しない(生成物が `servers` の `/api/search/v1` を持つ。R3 2.3 で確認) | 同じ |
| `fetch` | `fetchWithTimeout`(`shared/api` へ移したもの。12 章)。**タイムアウトは 45 秒**(GET だけ) | 値は Admin の読み取りと同じ |
| `parseAs` | `'json'` | 同じ(2xx の HTML を `invalid_response` にする) |
| `responseValidator` | 空・オブジェクトでない 2xx を拒否(`shared/api` へ移したもの) | 同じ |
| response interceptor | 2xx の最小限の形の検査。SEP-01: `items`(配列)・`total`(数値)、各行の `document_id`(文字列)・`title`(文字列)・`digest`(配列)。SEP-02: `content`(文字列か null)・`next_offset`(数値か null)・`total_length`(数値か null)。SEP-03: `items`(配列)、各行の `source_id`(文字列)。満たさなければ `invalid_response`(status つき) | 同じ仕組み(`admin/api/responseShapes.ts`)を Search の小さな表で持つ。検査の関数(`findShapeProblem`)を共有するかは 12 章 |
| error interceptor | `toSearchApiError`: 共通の正規化(`shared/api` の `normalizeFetchError`。12 章)をそのまま使う | パス値の検証の拒否(`InvalidPathParamError`)はない |
| request interceptor | 置かない | Admin のパス値の検証(`assertValidPathParams`)に当たるものはない |

- **タイムアウトを 45 秒にする理由**: SEP-01・02 は OpenSearch の 1 回の読み取りで、OpenSearch が応答しないときは `api` が約 10 秒で 503 を返す(A 5.6 の実測)。45 秒は Admin の読み取りと同じ値で、通常の応答に十分な余裕がある(推測: Search の実測はない)。SEP-03 は計算上の最悪が約 90 秒(HO-77)で 45 秒を超えうるが、そのときは絞り込みの選択肢だけが使えなくなり(SF-P-5)、キーワード検索は続けられるので許容する。
- 採らなかった案: (a) SEP-03 だけ 90 秒にする — Nginx の `proxy_read_timeout`(90 秒)と同じで、Nginx の 504 と競る。利用者を 90 秒待たせる。(b) クライアントのタイムアウトを持たない — 開発サーバー(Vite の proxy)では Nginx の 90 秒が効かず、本文の受信が止まったときに終わらない。
- **タイムアウトの表示**: SF 4.3・UI 5.9 の表に行がない(I-175)。本書は「504(非 JSON)」の行と同じ表示(「サーバーの応答がありません」「しばらくしてから再試行してください。」・再試行あり・補助文字なし)にする(確定(VG3-4)。SFE-P-17)。
- **SEP-02 のパス値**: `document_id` は SEP-01 の応答の値をそのまま使い、送信前の検証はしない(確定(VG3-4)。SFE-P-10。理由: 値は API が返したもので、生成 SDK が `encodeURIComponent` する。形が違えば API が 400 `invalid_request` を返し、UI 6.5 の「予期しないエラー」になる)。

### 5.4 Query の既定値と再試行(SF-U-5 への回答。確定(VG3-4)。SFE-P-11)

Search 専用の `QueryClient`(`search/queries/queryClient.ts`。Admin とは別のインスタンス。SFE-P-25)。既定値は E 5.4 と同じ(`staleTime: 0`・フォーカスと再接続で再取得しない・`gcTime` 5 分・`networkMode: 'always'`)で、**再試行の判定だけが違う**。

| 失敗 | Admin(E 5.4) | Search(本書) | 理由 |
| --- | --- | --- | --- |
| 通信断(`network`) | 1 回 | **1 回**(1 秒後) | 一時的な切断・`api` の再起動で回復しうる。読み取りなので再送は安全 |
| Nginx の 502・503・504(`invalid_response`) | 1 回 | **1 回**(1 秒後) | `api` の再起動・停止の直後で回復しうる |
| JSON の 503 `unavailable`(`retryable=true`) | 1 回 | **再試行しない** | `api` が OpenSearch の 429・5xx を既に 2 回再試行している(A 5.6。SG3-5)。主な原因の 429 は回復に数秒かかり、即時に近い再送は効きにくく、大きなハイライトの連続送信は 429 を増やしうる(S 6.4 R-4。実測で有効だったのは連続送信の間隔だけ)。利用者の「再試行」(UI 5.9)で送り直せる |
| 500 `internal_error`・その他の JSON の 5xx | `retryable` に従う(通常 false) | **再試行しない** | 同じ要求の再送で直る見込みがない |
| タイムアウト | しない | **しない** | 45 秒を 2 回待たせない |
| 4xx・形の違う応答 | しない | **しない** | 再送で変わらない |

- 自動の再試行は全 SEP(01・02・03)で同じ規則にする。`retry` の関数は `search/queries/queryClient.ts` に置く(Admin の `shouldRetryRead` は `admin/queries/` にあり import できない(SR-1)。判定が違うので共有しない)。
- 応答の `retryable` は、この表の「JSON の 5xx を再試行しない」判断にだけ使う(SF 4.3 の「`retryable` は自動の再試行の判断にだけ使う」の範囲。導出)。
- 利用者の「再試行」は、利用者の 1 回の操作につき 1 回の取得を始める(`refetch()`)。その取得には、通常の自動再試行の規則(本節の表)が効く(例: 通信断なら 1 秒後にもう 1 回送りうる)。送っている間(自動の再試行を含む)は `aria-disabled` で無効にし、クリックを無視する(UI 5.9。VG4-2)。
- 採らなかった案: (a) Admin と同じ(503 `unavailable` も 1 回)— 上の 429 の理由。(b) 再試行しない(通信断・Nginx の 502〜504 も)— `api` の再起動の直後など、待てば回復する失敗で利用者の操作を要する。(c) 503 `unavailable` を数秒あけて 1 回 — 間隔の値の根拠(実測)がない。429 の実測(HO-83・HO-88)の結果で見直す(申送-F-5)。

### 5.5 Query の key(確定(VG3-4)。SFE-P-12)

- SEP-01・03 は生成された `searchDocumentsOptions`・`listSearchSourcesOptions` をそのまま使い、key も生成物のもの(`query` のオブジェクトを含む)を使う。Search には invalidate・ポーリングがなく、Admin の key factory と `withKey`(E 5.4)は要らない(導出)。
- key が条件と 1 対 1 になるよう、`query` は 5.6 の正規化後の値から作る(`q` は正規化した文字列、`source_ids` は重複を除いた昇順、`limit: 10`、`offset: (page − 1) × 10`。`q` がないときと `source_ids` が空のときは項目ごと送らない)。
- SEP-02 は手書きの `infiniteQueryOptions`(5.8)で、key は `['search', 'document', documentId]`。

### 5.6 URL と条件の同期(確定(VG3-4)。SFE-P-12・23。方針は確定(VG1-4・SF-P-17))

**パラメータ**(SF 3.6 の例と同じ。Admin の J1 の `source`・`page` と揃える)

| 名前 | 値 | 省略したとき |
| --- | --- | --- |
| `q` | 正規化したキーワード(5.9) | キーワードなし |
| `source` | データソースの ID。繰り返す(`source=a&source=b`) | 選択なし(すべて) |
| `page` | 1〜1000 の整数 | 1 |

**正規の形**: `q` は空なら省略、`source` は重複を除いて `source_id` の昇順(メニューの並び。S 5.2)、`page` は 1 なら省略。

**URL を読む(復元)**: 純粋関数 `readConditions(query)`(`search/lib/searchParams.ts`)が次の順で処理し、条件と「正規の形の URL」と「案内」(50 件超)を返す。

1. `q`: 文字列でなければ(配列など)最初の値。5.9 の正規化。256 コードポイントを超えたら、条件に「長すぎる」を付ける(検索しない。入力欄にエラー。SF 3.6)。URL からは消さない(利用者が直せるように。置き換えは正規化の分だけ)。
2. `source`: 形式(`^[A-Za-z0-9][A-Za-z0-9._-]{0,255}$`)に合わない値を除く → 重複を除く(最初の出現を残す)→ 先頭 50 件 → 昇順(SF-P-6)。51 件以上だったら案内「先頭の 50 件で検索しています」(UI 5.8)。
3. `page`: 整数でない・1 未満・1000 超は 1(SF 3.6)。
4. 未知のパラメータは捨てる(正規の形に含めない)。

URL が正規の形と違えば、`router.replace` で置き換える(履歴を積まない。確定(SF-P-17))。

**長い URL の既知の制約**: この復元は Search View のアプリが起動して初めて動く。`/search/?q=…&source=…` が Nginx のリクエスト行の上限(`large_client_header_buffers` の既定 4 8k。`default.conf` に指定なし)を超えると、HTML の取得そのものが Nginx の 414(HTML)になり、アプリは起動せず、正規化も 6 章の 414 の表示も動かない。URL による条件の再現は Nginx の上限内に限る(SF 3.6)。MVP では Nginx の設定も URL の長さの制御(`push` する前の長さの検査など)も足さない。配信の完了条件(16 章)で、長い URL を直接開くと Nginx の 414 になることを確かめる。

**URL を書く(条件の変更)**: すべて `router.push`(履歴を積む。確定(SF-P-17))。

| 操作 | 変更 |
| --- | --- |
| 検索の実行(Enter・「検索」) | 入力欄のキーワードが長すぎる(正規化後に 256 コードポイント超)ときは、URL を変えず(`push` しない)、入力欄にエラーを出すだけ(UI 5.3。表示中の結果・状態はそのまま)。それ以外は、`q` を入力欄の正規化後の値に、`page` を 1 に。**URL が今と同じなら `push` しない。そのうえで、条件が検索の対象(キーワードかデータソースがあり、かつキーワードが長すぎない)のときだけ SEP-01 を `refetch()` する。未入力・長すぎるときは何もしない**(SFE-P-23)(Vue Router は同じ場所への `push` で遷移しないため。同じ条件での「検索」は最新の結果を取り直す操作と解釈する。推測)。`refetch()` は Query の `enabled: false` を無視して取得する(`@tanstack/query-core` の `queryObserver.js:210-270`。レビューで確認)ので、検索の対象かどうかを呼ぶ側で判定する(VG3-4 の意図を変えない補足) |
| メニューを閉じて選択が変わった | `source` を新しい選択に、`page` を 1 に(UI 5.4。SVD-P-7) |
| 「データソースの選択を外す」 | `source` を空に、`page` を 1 に。この操作は SEP-03 に依存しないので、**URL に選択がある限り**、SEP-03 の読み込み中・失敗(想定外の 4xx を含む)・0 件(未登録)でも出す(メニュー(選択肢)は出さないまま、解除の操作だけ出す。SF 3.2) |
| ページの移動 | `page` だけ |

**応答による補正**(すべて `replace`。確定(SF 4.1))

- 範囲外(`offset ≥ total` かつ `total > 0`): `page` を `ceil(min(total, 10000) / 10)` に。案内(UI 5.8)を出す。補正は Admin の `useLastPageRedirect`(E 5.6)と同じ考え方で、Search 側に小さく書く(`admin/composables` は import できない)。
- `total = 0` で `page ≥ 2`: `page` を 1 に(案内なし。UI 5.8)。
- **補正に使う `total` の条件**(上の 2 つに共通): **現在の Query key に対応する最新の取得が、成功して完了したもの**の `total` だけを使う。次のときは補正しない: 取得中(初回)、`placeholderData` で前の結果を仮に表示している間(5.7。`isPlaceholderData`)、同じ key のキャッシュの再取得中(`isFetching`)、取得の失敗(`isError`)。前の条件・前のページの `total` や古いキャッシュの `total` で誤って補正しないため。Admin の `useLastPageRedirect` が、最新の取得が成功して完了した件数(`settledItemsLength`)だけで判定するのと同じ考え方(事実: `apps/web/src/admin/composables/useLastPageRedirect.ts:11,24,33`。未確定の間は `null` で補正しない)。

**検索するかどうか**: 条件が「キーワードなし・データソースなし」なら SEP-01 を呼ばない(未入力。確定(SF-P-1))。キーワードが長すぎるときも呼ばない。Query の `enabled` で表す。

### 5.7 Q1 の取得(SEP-01・SEP-03。確定(VG3-4)。SFE-P-13・14)

**前の結果を残すか(UI 5.8・SF 4.1 の P3 への回答)**: **同じ条件(`q` と `source` が同じ)の中でのページの移動だけ、前の結果を残す**。条件が変わったとき(検索の実行・データソースの変更)は残さず、初回と同じ読み込み中(スケルトン)にする。

- 残すときの見せ方は UI 5.8 の「ページの移動中(同じ条件)」(カードの上端に `TopProgress`・結果は薄くしない・`aria-busy="true"`・status は「検索しています」)。実装は `placeholderData` で、前のデータの key の `q`・`source_ids` が今と同じときだけ前のデータを返す(Admin の `keepPreviousWithinScope`(E 5.6)と同じ考え方。Search 側に小さく書く)。
- 理由: 件数行の見出しは URL のキーワード(今の条件)を出す(UI 5.5)ので、条件が変わったのに前の結果を残すと、見出しと結果が食い違う。ページの移動では見出し・件数が変わらず、結果だけが入れ替わるので、残す方がちらつかない。
- 採らなかった案: (a) 常に残す — 上の食い違い。(b) 常に残さない — ページの移動のたびにカードがスケルトンに変わる。フォーカスは件数行に移す(UI 5.7)ので操作上の問題はないが、Admin の前例(範囲内で残す)と揃えた。
- 同じ条件の「検索」(5.6 の `refetch()`。検索の対象のときだけ)と「再試行」でも、表示中の結果があれば残す(Query の `refetch` は既存のデータを保つ。導出)。エラーの後の「再試行」はデータがないので残すものがない。

**古い応答で上書きしない(確定(SF-P-19))の実現**: key が条件ごとに違うので、画面が表示するのは常に今の key のデータで、遅れて届いた前の条件の応答は前の key のキャッシュに入るだけ(導出: Query の key の仕組み)。加えて、生成 SDK の Options は Query の `signal` を `fetch` に渡すので、使われなくなった取得は中断される(TanStack Query v5 は、key の変更で前のクエリの**観察者が 0 になり、かつ `queryFn` が `signal` を読んでいれば**取得を取り消して状態を取得前に戻す。R3 2.4 で確認)。**取り消しは観察者が 0 のときだけ**で、同じ key を他の部品も観察していれば取り消されない(その応答は前の key のキャッシュに入るだけで、表示は上書きしない)。手書きの Options(5.8 の `infiniteQueryOptions` など)でも、`queryFn` の `signal` を生成 SDK の呼び出しに必ず渡す(渡さないと取り消されず、再試行が止まるだけになる。R3 3 章)。中断(`AbortError`)は `ApiError` にせず(`toApiError` と同じ扱い。事実: `apps/web/src/admin/api/errors/toApiError.ts:39`)、画面に出ない。

**SEP-03**: 画面を開いたときに 1 回取得する(`staleTime: 0`。フォーカスで再取得しない)。失敗の「再試行」は `refetch()`。SEP-01 とは独立に失敗する(確定(SF-P-5))。SEP-03 の失敗中も URL の選択をそのまま送る(確定(VG2-4))。SEP-03 の読み込み中・失敗・0 件でも、URL に選択があれば「データソースの選択を外す」を出す(5.6 の表)。SEP-01 の 414 の回復操作は「データソースを選ぶ」(メニューを開く)だが、SEP-03 が使えない(読み込み中・失敗・0 件)ときは代わりに「データソースの選択を外す」にする(SF 4.3。PR #107 のレビュー(作業記録 0021)を受けたユーザーの指示による VG2-4 の細部の変更)。

### 5.8 Q2 の取得(SEP-02。SF-U-3 への回答を含む。確定(VG3-4)。SFE-P-15)

- `useInfiniteQuery` で、1 ページ = SEP-02 の 1 回の応答(`max_length` は既定の 10,000 を送らずに使う。確定(SF-P-14))。`initialPageParam: 0`、`getNextPageParam: (last) => last.next_offset ?? undefined`(`next_offset` の値をそのまま使い、自分で数えない。S 2.2)。
- 「続きを読み込む」は `fetchNextPage()`。続きの失敗は、読み込み済みのページを残したまま `isFetchNextPageError` で末尾に出し(UI 6.5)、「再試行」は同じ `fetchNextPage()`(同じ `offset`)。
  - **画面の分岐は `isFetchNextPageError` を `isError` より先に判定する**。続きの失敗のときは `isError` も true になり(読み込み済みの `data` は残る)、`isError` で全体のエラー表示(UI 6.5 の「取得失敗(最初の読み込み)」)に分けると、読み込み済みの本文が消える(R3 2.4 で確認)。
- **閉じたら捨てる**: `gcTime: 0`。開き直すと先頭から読み直す(UI 6.6)。`staleTime: 0` のまま無限の取得を再利用すると、再取得が読み込み済みの全ページを先頭から順に取り直す(R3 2.4 で確認)ため、キャッシュを残さない。閉じたときの取得中の応答は捨てる(UI 6.6。`signal` による中断)。
- 開いた直後の見出し・出典は結果の行の値(UI 6.3)。ダイアログに渡すのは結果の行の値(`document_id`・`title`・`url`・`path`・`source_id`・`source_updated_at`)。

**SF-U-3(長い本文の描画)への回答**

- 本文は、ページ(取得した範囲)ごとに 1 つの `<span>` にして、`white-space: pre-wrap` の 1 つの要素の中に並べる(`v-for` の `key` はページの `offset`)。続きの追記は末尾に `<span>` を 1 つ足すだけで、読み込み済みの文字列を作り直さない(1 つの文字列を連結して 1 つのテキストにすると、追記のたびに全文のテキストノードを作り直す。推測)。インラインの `<span>` なので、範囲の境目で改行は入らない(導出)。
- MVP では、読み込み済みの量の上限・仮想スクロールを**設けない**。理由: 追記は利用者の明示的な操作(1 回 10,000 コードポイント)で、5 MiB の文書の全文(約 175〜525 回の操作。SF 3.5)を読み込む使い方は稀と見込む(推測)。仮想スクロールは、可変の高さの折り返したテキストを扱う実装が重い。
- **実装時に実測する(SFE-U-7)**: 開発用の環境で、日本語中心の本文を 50 回(50 万コードポイント)・175 回(約 5 MiB)まで追記し、1 回の追記の描画(ボタンを押してから文が更新されるまで)とスクロールの体感を測る。50 回で 1 回の追記が 200 ms を超える、またはスクロールが目に見えて引っかかるときは、上限(例: 読み込み済みが一定量を超えたら「続きを読み込む」を出さず、開き直すよう案内する)を設ける案を UI の変更として戻す(UI 6.4 の見せ方が変わるため、ユーザーの確認が要る)。

### 5.9 キーワードの正規化(SF-U-4 への回答。確定(VG3-4)。SFE-P-16)

- クライアントの空白の除去を、**API と同じ文字の集合**にする。`search/lib/keyword.ts` の `normalizeKeyword(raw)`: 前後の空白を除く → `normalize('NFC')` → 空なら「キーワードなし」→ コードポイントの数(`[...s].length`)が 256 を超えたら「長すぎる」。API の順序(事実: `apps/api/src/loreley_api/search/criteria/keyword.py:26`)と同じ。
- 空白の集合は、Python の `str.isspace()` が真の文字(API は `str.strip()`。同ファイル 20 行の docstring)を正規表現の文字クラスで明示する: U+0009〜U+000D、U+001C〜U+001F、U+0020、U+0085、U+00A0、U+1680、U+2000〜U+200A、U+2028、U+2029、U+202F、U+205F、U+3000。
- **差の実測**(事実。2026-12-08、本書の作成時にローカルの `python3` と `node` で全コードポイントを判定): JavaScript の `trim()` との差は、Python だけが空白とする U+001C〜U+001F・U+0085 と、JavaScript だけが空白とする U+FEFF。上の集合を使えば差がなくなる。`apps/api` が使う Python の版での一致は、実装時に同じ方法で確かめる(Unicode の版で集合が変わりうる。推測)。
- 送る値: 正規化した値を `q` に入れ、URL にも同じ値を書く(5.6)。
- 採らなかった案: `trim()` のまま差を受け入れる — 食い違ってもエラーにはならない(SF 3.1)が、U+0085 だけの入力が「キーワードあり」として送られ、API がキーワードなしとして全件の一覧を返す(SF-P-1 の「未入力では呼ばない」と食い違う)など、説明しにくい挙動が残る。文字クラス 1 つで解消できる。

---

## 6. エラー処理(確定(VG3-4)。SFE-P-17)

E 6.1(方針)・6.2(読み取りの失敗)と同じ枠組み。Query の `error` を `isApiError` で確かめてから、表示の種類に写す(Query の `error` を `ErrorResponse` と信じて `.error.code` を読まない。E 6.1。FARC-P-44)。

**写像**(純粋関数 `describeSearchError(error, endpoint)`(`search/lib/errorView.ts`)。文言の正は UI 5.9・6.5。本表は判定の条件だけ)

| `ApiError` | 判定 | UI の行 | 再試行の操作 |
| --- | --- | --- | --- |
| `api`・503・`unavailable` | `code` | 5.9 の 503 `unavailable` | あり |
| `api`・5xx(上以外) | `status ≥ 500` | 予期しないエラー(5xx) | あり |
| `api`・400・`invalid_request`・`details.errors[].field` が `q` | `field` | 入力欄の長さのエラー(SEP-01 だけ) | なし |
| `api`・400・`invalid_request`・`field` が `source_ids` か `source_ids[i]` | `field` | 「データソースの指定が正しくありません」(SEP-01 だけ) | なし(選択を外す操作) |
| `api`・404・`document_not_found` | `code` | 見つからない(SEP-02 だけ) | なし |
| `api`・その他の 4xx | `status` | 予期しないエラー(4xx) | なし |
| `invalid_response`・414 | `status` | 検索条件が長すぎます(SEP-01)。SEP-02・03 は予期しないエラー(4xx) | なし |
| `invalid_response`・502・503 | `status` | サーバーに接続できません | あり |
| `invalid_response`・504 | `status` | サーバーの応答がありません | あり |
| `timeout` | `kind` | **504 と同じ表示**(I-175) | あり |
| `invalid_response`・4xx(414 以外。非 JSON の 4xx) | `status` | 予期しないエラー(4xx) | なし |
| `invalid_response`・その他(5xx の上以外・形の違う 2xx・空の本文・status なし) | — | 予期しないエラー(非 JSON(4xx を除く)・形の違う 2xx・空の本文) | あり |
| `network` | `kind` | サーバーに接続できません(通信断の文) | あり |

- 補助文字「HTTP {状態}({code})」は UI 5.9 のとおり(非 JSON は code なし、通信断・タイムアウトは補助文字なし)。
- 出す場所は SF 4.3(SEP-01 は結果の領域、SEP-03 は絞り込みの行、SEP-02 はプレビューの中)。通知(スナックバー)は使わない(UI に指定がない。導出)。
- `field` の判定で `source_ids[i]` の形を扱うのは、S の `details.errors[].field` の書き方(SF 4.3 の表)に合わせるため。

---

## 7. 状態管理

E 8 章と同じく Pinia を使わない(導出)。下の表の置き場の分け方は確定(VG3-4。SFE-P-25)。

| 状態 | 置き場 |
| --- | --- |
| 検索の条件(キーワード・データソース・ページ) | URL(5.6)。正 |
| 検索結果・データソースの一覧・本文 | Query のキャッシュ(5.5・5.8) |
| 入力欄の未実行の値 | `SearchForm` のローカル状態。URL の `q` が変わったら(検索の実行・「戻る」)、その値で上書きする。データソースの変更による再検索では上書きしない(UI 5.3) |
| メニューの中の未反映の選択 | `SourceMenu` のローカル状態。開いた時点の URL の選択で初期化し、閉じたときに比べて反映する(UI 5.4) |
| プレビューの開閉・開いた文書 | `SearchPage` のローカル状態(URL に入れない。確定(SF-P-16)) |
| 案内(範囲外・50 件超)の表示 | `SearchPage` のローカル状態。次の条件の変更・ページの移動で消す(UI 5.8) |

`localStorage`・`sessionStorage` は使わない(E 8 章。F の R14 と同じ)。

---

## 8. アクセシビリティ・Vuetify の注意

- 規約は UI 8 章(確定(VG2-4))と DS 8 章。実装の要点だけを書く。
  - 件数の `role="status"` は常に DOM に置き、中身だけを変える(UI 8 章)。エラーのときは空にする。
  - ページの移動: URL の `page` が変わり、新しい結果を描画した後(`nextTick`)に件数行の `h2`(`tabindex="-1"`)へフォーカスを移し、スクロールする。前の結果を残す(5.7)ので、取得中に移すのではなく、取得の完了(`isFetching` が false になった時点)で移す(確定(VG3-4)。SFE-P-25)。検索の実行ではフォーカスを動かさない(UI 5.3)。
  - 「再試行」の成功の後は件数行の `h2` へ、再びエラーならボタンに残す(UI 8 章)。
  - API のテキストは `v-html` を使わず、テキストとして出す。ESLint の `vue/no-v-html` が `error`(E 11.1。`base-rules`。Search のファイルにも効く)。
- **Vuetify 4.3.4 の要確認(UI 11.3 の 5 項目)**は、実装の最初の段で、実物の部品で確かめる(SFE-U-6)。確かめ方と、期待と違ったときの方針:

| # | 項目 | 確かめ方 | 期待と違ったとき |
| --- | --- | --- | --- |
| 1 | `VMenu` の中のチェックボックスの一覧: 開いたときのフォーカス、Esc で閉じて起動ボタンに戻るか、Tab で中を回るか、閉じたこと(`update:modelValue` の false)で反映できるか | 部品のテスト(jsdom)でフォーカスの移動と emit を見る。フォーカスの循環・Esc は E2E(Chromium)で見る | 不足する動き(初期のフォーカス・起動ボタンへの戻り)だけを、`SourceMenu` が `nextTick` でフォーカスを移して補う。反映は `update:modelValue` の false で起こす(閉じ方によらない) |
| 2 | `VPagination` の `total-visible`・`aria-current`・前後のボタンの名前(日本語のロケール)・端のボタンの無効 | 部品のテストで DOM の属性を見る | 名前が日本語にならなければ、ロケールの文言(`$vuetify.pagination.ariaLabel.*`)を Search の `createVuetify` で上書きする(推測: Vuetify の部品の文言はロケールで変えられる) |
| 3 | `VDialog` の `fullscreen` の幅による切り替え・`scrollable` で見出しを固定して本文だけをスクロール・閉じたときのフォーカスの戻り | E2E(375px と 1280px) | 見出しの固定ができなければ、カードの中を flex にして本文の領域だけに `overflow: auto` を付ける。フォーカスが戻らなければ、開いたボタンへ戻す処理を `SearchPage` に書く |
| 4 | `VTextField` の `type="search"` の消去ボタン | 目視(UI レビュー) | 機能上の問題はない(UI 11.3)。出す・隠すは実装で決める |
| 5 | `-webkit-line-clamp` | 対応ブラウザの表(DS 10.1)での確認 | 対応の見込み(UI 11.3)。ずれたら UI に戻す |

- `data-testid` は UI 9 章のとおり。`VDialog`・`VMenu` で属性が付く要素は実装で確かめて固定する(UI 9 章)。

---

## 9. テスト方針(確定(VG3-4)。SFE-P-21・22)

### 9.1 Vitest(単体・部品)

- 設定は Admin と同じ `vite.config.ts` の `test`(E 10.1)。`include` の `src/**/*.test.ts` に Search のテストが入る(事実: `apps/web/vite.config.ts:35`)。Search 専用の Vitest の設定は作らない。
- `tests/support/setup.ts` で、Admin と同じく Search のクライアントも設定し(`configureSearchApiClient()`)、`baseUrl` を絶対 URL に上書きする(E 10.1 の Admin の扱いと同じ。jsdom で相対 URL の `Request` を作れないため。推測: Admin の上書きの理由と同じ)。
- 対象と種類:

| 対象 | 種類 | 主な確認 |
| --- | --- | --- |
| `search/lib/`(`searchParams`・`keyword`・`pagination`・`errorView`・`title`) | 単体 | 5.6 の正規化の全規則(形式違い・重複・51 件・page の範囲・未知のパラメータ)、5.9 の空白の集合(各コードポイント)・NFC・コードポイント数、最大ページ・次ページの判定(S 3.4)、6 章の写像の全行、題名の 3 形 |
| `search/api/` | 単体 | `configureSearchApiClient` の冪等、形の検査(3 SEP)、Nginx の HTML・空の本文・`AbortError` の扱い(`fetch` の差し替え) |
| `search/queries/` | 単体 | 再試行の判定(5.4 の全行)、key が正規化後の条件と 1 対 1、範囲内だけ前のデータを残す、プレビューの `getNextPageParam`、**範囲外ページの補正は現在の key の最新の取得が成功して完了した `total` だけで行い、前の結果を残している間(`placeholderData`)・再取得中・失敗時には補正しない**(5.6) |
| `search/components/`・`pages/` | 部品(Vuetify を mount) | UI の状態の表(5.8・5.9・6.5)の各状態の DOM・`data-testid`・フォーカスの移動、メニューを閉じたときだけ 1 回反映、URL の `push`・`replace`(ルーターの記録)、**未入力(キーワードもデータソースもない)・長すぎるキーワードで「検索」を押しても SEP-01 を呼ばない**(同じ URL での `refetch` を含む。5.6)、**SEP-03 の読み込み中・失敗・0 件でも URL に選択があれば「データソースの選択を外す」を出し、SEP-01 の 414 の回復操作を SEP-03 の状態で切り替える**(5.7。UI 5.4・5.9。PR #107 の I-3) |

- Vuetify を mount するテストの補助は `tests/support/search/mount.ts`(Search の `vuetifyOptions` を使う)。Admin の `tests/support/admin/mount.ts` は使わない(SR-6)。

### 9.2 E2E(Playwright。置き場と範囲だけ)

- **置き場**: `apps/web/tests/e2e/search/`。モックと定数は `tests/support/search/`(`mockApi.ts`・`fixtures/`)。`tests/support/shared/` の汎用の部品(`e2eTest.ts`・`unmockedApi.ts`・`browser.ts` など)は使ってよい。
- **構成**: `playwright.config.ts` を、プロジェクト 2 つ・`webServer` 2 つにする(Playwright の配列の `webServer` と、プロジェクトごとの `testDir`・`use.baseURL`。R3 2.5 で確認。`webServer` が配列のときは `baseURL` を明示する必要がある)。
  - Admin: 今のプロジェクト(`chromium`。`baseURL` は `/admin/`・ポート 15173)に `testIgnore: '**/tests/e2e/search/**'`(または同じ範囲の正規表現・`path.resolve` した絶対パス)を足すだけ(名前・設定は変えない)。`'search/**'` にしない理由: Playwright は文字列の `testIgnore` に `**/` を前置し、**絶対パス**に対して大文字小文字を区別せずに照合する(R3 2.5)ので、チェックアウト先のパスに `search` という名前のディレクトリがあると、Admin の spec がすべて除外される。プロジェクトの `testIgnore` はトップレベルの値を置き換える(マージしない)。
  - Search: プロジェクト `search-chromium`(`testDir: 'tests/e2e/search'`・`baseURL: http://localhost:15174/search/`)。`webServer` に `npm run dev:search -- --port 15174 --strictPort`(`reuseExistingServer: false`・`LORELEY_DEV_API_TARGET=http://127.0.0.1:1`。Admin と同じ理由。E 10.2)を足す。
  - ポートと URL の定数は `tests/support/shared/e2eServer.ts` に `E2E_SEARCH_PORT`・`E2E_SEARCH_BASE_URL` として足す(`/search/` を含む URL は、F 6 章の `tests/support/shared` の検査(e)の対象外。導出)。Search の `webServer.url` は `http://localhost:15174/search/`(`/` や末尾スラッシュなしの `/search` は開発サーバーで 302・404 になる。R3 3 章)。
  - **`globalSetup` の温め**: 既存の `tests/e2e/globalSetup.ts` は `config.projects[0]?.use.baseURL` を 1 つ温める前提(R3 2.5)。これを、`e2eServer.ts` の 2 つの定数(Admin・Search)を温める形に変える。Search 側で待つ要素は Q1 の `h1`「文書を検索」(UI 8 章)。
  - **Admin の E2E だけを実行するときも Search の開発サーバーが起動する**: `webServer` はトップレベルだけの設定で、`--project` やパスで絞っても配列のすべてが起動し、`globalSetup` より前に起動する(R3 2.5)。起動時間と失敗点が増えることを、E2E の規約と README(ST-7)に書く。
- **範囲**(UI 11.4 の重点を含む。1 シナリオずつ書く): 未入力→検索→結果(URL の `q`)、データソースのメニューを閉じたときだけ 1 回の SEP-01、ページの移動(URL・フォーカス・`h2`)、ブラウザの「戻る」で前の条件、URL の直接指定(範囲外・51 件超・長すぎるキーワード)、0 件・データソースの未登録、SEP-01 の 503・Nginx の HTML 504・通信断と「再試行」、SEP-03 の失敗でキーワード検索が続けられる、プレビューの開く・続き・最後・404・閉じてフォーカスが戻る、375px と 1280px の配置(UI 7 章)。Chromium だけ(E 10.2 と同じ)。
- **E2E の範囲外**: 本番の配信(Dockerfile・Nginx の location・`/` の 302・長い URL の 414)は、開発サーバーを使う E2E では確かめられない。16 章の「配信の完了条件」で、Docker イメージ経由で確かめる。
- **対象外**: 実バックエンドに接続するスモーク(`tests/real-backend/`。Admin だけ)は Search では作らない(要件にない。提案は 19 章)。
- E2E の規約(`.claude/rules/e2e-testing.md`)と README の範囲の表は Admin 専用の書き方なので、Search の追加に合わせて直す(前提タスク ST-7。17 章の RF-12)。

---

## 10. 静的解析・品質ゲート

- E 11.1・11.2 と同じ(`lint`・`format:check`・`typecheck`・`test`・`build`・`gen:api:check`・`test:e2e`)。Search のための新しいゲートは足さない。
- ESLint の依存ルールは 13 章。`tests/support/dependencyRules.test.ts`・`dependencyMatrix.test.ts`(ゾーンの所属と規則の回帰テスト)に Search のゾーンの行を足す(前提タスク ST-6)。

---

# 第 II 部 モジュール構成

## 11. ディレクトリ構成(確定(VG3-4)。SFE-P-18)

```
apps/web/
├── vite.config.ts               # Admin(変更なし。Vitest の設定も持つ)
├── vite.search.config.ts        # Search(新設。3.2)
├── openapi/
│   ├── admin-v1.json
│   └── search-v1.json           # 新設(5.2)
├── src/
│   ├── main.ts                  # Admin の入口(変更なし)
│   ├── shared/                  # 共有(12 章で範囲を見直す)
│   ├── admin/                   # Admin(12 章の移動の分だけ変わる)
│   └── search/
│       ├── index.html           # Search の HTML(Vite の root。3.3)
│       ├── main.ts              # 入口(4.1)
│       ├── app/                 # App.vue・setupVuetify.ts・setupQuery.ts・router.ts
│       ├── api/                 # generated/(生成)・client.ts・responseShapes.ts・index.ts(公開口)
│       ├── queries/             # queryClient.ts(再試行)・documents.ts・document.ts・sources.ts・placeholder.ts
│       ├── lib/                 # searchParams.ts・keyword.ts・pagination.ts・errorView.ts・title.ts(純粋)
│       ├── composables/         # useSearchConditions.ts(URL ↔ 条件)・useOutOfRangeRedirect.ts
│       ├── components/          # SearchShell・SearchForm・SourceFilter・SourceMenu・SourceTag・ResultHeader・ResultList・ResultRow・ResultPagination・PreviewDialog・PreviewBody
│       └── pages/               # SearchPage.vue(Q1。ダイアログの開閉を持つ)
└── tests/
    ├── e2e/search/              # 新設(9.2)
    └── support/search/          # 新設(mount.ts・mockApi.ts・fixtures/)
```

- ファイル名は例(役割と層を決めるもの)。部品の分け方は実装で変えてよいが、層(13 章)は守る。
- Admin の `features/`・`templates/`・`shell/`・`dialogs/` に当たる層は作らない(Search は 1 ページで、ページ固有の部品は `components/` で足りる。導出)。
- **UI 11.1 の部品の置き場**: `StateBlock`・`PageAlert`・`TopProgress`・`TimeText`・`StatusTag`・`FormField` は `shared/ui` のものを使う。`StatusTag` の `kind=document` は `shared/ui/statusMaps.ts` に行を足す(確定(DS v0.3 4.1。VG2-4))。`shared/theme/icons.ts` に足すアイコンは `mdiChevronUp`(確定(UI 11.1。VG2-4))と `mdiMagnify`(0 件表示の虫眼鏡。確定(VG4-1))の 2 つ。シェル・フォーム・データソースの行とメニュー・データソースのタグ・件数行・結果の行・ページング・プレビューは `search/components/`(UI 11.1 の「Search 側」。置き場の具体は確定(VG3-4)。SFE-P-18)。

## 12. `shared/` の範囲の見直し(FMOD-U-7 の残り。確定(VG3-1)。SFE-P-9)

### 12.1 結論(確定(VG3-1))

`shared/` の今の範囲(F 2.3・3.1・3.2)は変えず、**HTTP の汎用部分だけを `admin/api` から `shared/api` へ移す**。Admin の振る舞い・公開口(`@/admin/api`)は変えない。

| 移すもの(`admin/api` → `shared/api`) | 現在の場所(事実) | 移した後 |
| --- | --- | --- |
| `fetchWithTimeout`(本文の受信完了までのタイムアウト・利用者の中断の伝搬・`content-length` の除去) | `src/admin/api/client.ts:37-` | `shared/api/fetchWithTimeout.ts`。タイムアウトの値を引数(メソッドから値を返す関数)で受ける。Admin は 45 秒・90 秒を渡す |
| `validateResponseBody`(空・オブジェクトでない 2xx の拒否) | `src/admin/api/client.ts:98-` | `shared/api/` |
| `isAbortError`・`isTimeoutError` と、`toApiError` のうちパス値以外の正規化 | `src/admin/api/errors/toApiError.ts:15-65` | `shared/api/normalizeFetchError.ts`。Admin の `toApiError` は、`InvalidPathParamError`・`URIError` を先に判定してから共通の関数を呼ぶ形にする |
| 形の検査の関数(`findShapeProblem`・`ResponseShapeError`・型) | `src/admin/api/responseShapes.ts` | `shared/api/responseShape.ts`。**表(`RESPONSE_SHAPES`)は Admin に残す** |

| 移さないもの | 理由 |
| --- | --- |
| Admin の `RESPONSE_SHAPES`・`pathParams`・`describeError`・`errorTable` | Admin API 固有 |
| `shouldRetryRead`・`createAppQueryClient`・`keepPreviousWithinScope`・`useLastPageRedirect`・`useListParams`(`admin/queries`・`admin/composables`) | `shared` は `@tanstack/vue-query`・`vue-router` を import しない(F の R1)。Search は判定が違う(5.4)か、数行で書ける(5.6・5.7)ので Search 側に小さく書く |
| `useDocumentTitle` | 接尾辞が Admin 固有(4.3) |
| `setupVuetify` の `vuetifyOptions` | Admin の変更を増やさない(4.1)。Search が同じ値で `createVuetify` する |

- 足すもの(確定事項の実施): `shared/ui/statusMaps.ts` の `document`、`shared/theme/icons.ts` の `mdiChevronUp`(VG2-4)と `mdiMagnify`(VG4-1)(11 章)。

### 12.2 比較

| 案 | 内容 | 利点 | 欠点 |
| --- | --- | --- | --- |
| **(B) 汎用の HTTP 部分を `shared/api` へ移す(採用。確定(VG3-1))** | 上の表 | 微妙な実装(本文の受信までのタイムアウト・`content-length` の除去・Safari 16.4 を考えた中断の伝搬。`client.ts:20-36` の注記)を 1 か所に保てる。Admin の不具合の修正が Search にも効く | Admin のコードの移動とテストの移動が要る(前提タスク ST-5)。振る舞いは変えない |
| (A) Search 側に複製する(Admin を変えない) | `search/api` に同じ処理を書く | Admin を触らない | 約 100 行の微妙な処理の二重管理。片方だけ直る |
| (C) Search が `@/admin/api` を import する | | 変更が最小 | `admin` と `search` の相互依存を作る(SR-1 に反する)。Admin の公開口が Search の都合で変えにくくなる |

### 12.3 Admin への影響

- 変わるファイル: `src/admin/api/client.ts`・`errors/toApiError.ts`・`responseShapes.ts`(移した関数を `shared/api` から import する)、これらのテスト(移した関数のテストは `shared/api/*.test.ts` へ移す。Admin 固有の部分のテストは残す)、`shared/ui/statusMaps.ts`・`shared/theme/icons.ts`(行の追加)。
- `@/admin/api` の公開口・`configureApiClient` の振る舞い・Admin の画面は変えない。移した後に Admin の単体テスト・E2E が通ることで確かめる。
- `shared/api` は既に `fetch` を使ってよい(F の R3)ので、規則の変更は要らない(導出)。F 2.3・3.2 の `shared/api` の説明(「API 共通のエラーの形」)を「API 共通のエラーの形と HTTP の汎用処理」に直す(RF-9)。

## 13. 依存ルール(確定(VG3-4)。SFE-P-19・20)

### 13.1 Admin の規則(F 6 章)との関係

- F の R1〜R17 は Admin と `shared` にそのまま効く。次の 4 つ(R3・R13・R15 と、下の箇条の R1)だけ、Search を足したことで文言を直す(RF-10)。
  - **R3**: `fetch`・`XMLHttpRequest`・`@hey-api/*` を使ってよい場所に `search/api/` を足す。文字列 `'/api/search/v1'` は `search/api/` の中だけ(`'/api/admin/v1'` と同じ扱い)。
  - **R13**: `createVuetify` を呼ぶのは `admin/app/setupVuetify.ts` と `search/app/setupVuetify.ts` だけ。
  - **R15**: 「`admin/app/` を import するのは `main.ts` だけ」は Admin の `src/main.ts` のこと。Search は SR-5。
- R1(`shared` は `admin` を import しない)に、`search` を足す(`shared` は `search` も import しない)。

### 13.2 Search の規則

| # | 規則 | 理由 |
| --- | --- | --- |
| SR-1 | `admin/` と `search/` は互いに import しない(`@/admin/**` ⇔ `@/search/**`。相対 import も) | 別のビルド・別のアプリ。共有したいものは `shared/` に置く(12 章) |
| SR-2 | `search/api/generated/` を import してよいのは `search/api/` の中だけ。外は `@/search/api`(公開口)だけ | F の R2 と同じ |
| SR-3 | `@tanstack/vue-query` を import してよいのは `search/queries/` と `search/app/setupQuery.ts` だけ | F の R4 と同じ。画面が Query の API を直接使わない |
| SR-4 | `search/lib/` は `vue`・`vue-router`・`vuetify`・`.vue`・`queries`・`composables`・`components` を import しない(純粋)。型は `@/search/api` から `import type` で可 | F の R5 と同じ |
| SR-5 | `search/app/` を import するのは `search/main.ts` だけ。`search/main.ts` は `app`・`@/search/api`(`configureSearchApiClient`)・`vuetify/styles`・`shared/theme/global.css` だけを import する | F の R15・2.4 と同じ |
| SR-6 | `tests/support/search/` は `tests/support/admin/`・`src/admin/` を import しない。`tests/support/admin/` も `tests/support/search/`・`src/search/` を import しない | SR-1 をテストの補助に広げる。`tests/support/shared/` の検査(F 6 章。Issue #62)と同じ考え方 |
| SR-7 | `search/queries/` は `components`・`pages`・`app`・`vue-router`・`vuetify` を import しない | F の R6 と同じ |
| SR-8 | `search/components/` は `queries`・`@/search/api`(値)・`pages`・`app` を import しない(`import type` は可)。データは props で受ける | F の R7 と同じ。見た目の部品はデータ取得を知らない |
| SR-9 | `search/composables/` は `components`・`pages`・`app` を import しない。`vue`・`vue-router`・`lib`・`queries` は可 | 層を保つ |
| SR-10 | `search/api/` は `search/` の他のモジュールを import しない(`shared/api` と自分の `generated/` だけ) | F の R17 と同じ |

- **層**: 0 `shared` → 1 `search/api`・`search/lib` → 2 `search/queries`・`search/composables` → 3 `search/components` → 4 `search/pages` → 5 `search/app` → 6 `search/main.ts`。F 2.2 の Admin の層と同じ向き。
- R12(`@mdi/js` は `shared/theme/icons.ts` だけ)・R14(ストレージを使わない)・`vue/no-v-html`・動的 `import()` の禁止・素のタイマーの禁止など、`eslint.config.js` の全体の規則は Search にも効く(導出: 全体のブロックに効く)。

### 13.3 ESLint のゾーン(実装は前提タスク ST-6)

- `eslint.config.js` の `sourceZone(...)` で、`src/search/` の層ごとにゾーンを足す(`search-api`・`search-lib`・`search-queries`・`search-composables`・`search-components`(`.vue` は `vuetify: 'any'`)・`search-pages`・`search-app-setup-vuetify`(`vuetify: 'setup'`)・`search-app`・`search-main`(`vuetify: 'main'`))。どのゾーンにも入らない `src/**` のファイルは `loreley/zone/unclassified` で失敗する(事実: `apps/web/eslint.config.js:587-`)ので、`src/search/**` のすべてのファイルがどれかに入ること。
- `MODULES` の対応表に `@/search/*` を足し、SR-1 を Admin 側のゾーン(`admin-*`・`main`)と Search 側のゾーンの両方の禁止に入れる。
- `GENERATED_DIR`(`:52`)を Admin と Search の 2 つにし、`sourceZone` の `ignores`・`loreley/ignores` の両方に入れる。
- ゾーンの名前・規則の書き方は Admin の既存の書き方に合わせる(実装で決めてよい)。

## 14. 画面 → route → ページ → composable → SEP の対応表(確定(VG3-4)。SFE-P-18)

| 画面 | route(`name`・`path`) | ページ・部品 | composable(Query) | SEP |
| --- | --- | --- | --- | --- |
| Q1 検索・結果 | `search`・`/`(`/search/`) | `pages/SearchPage.vue`(`SearchForm`・`SourceFilter`・`SourceMenu`・`ResultHeader`・`ResultList`・`ResultRow`・`ResultPagination`) | `useSearchConditions`(URL ↔ 条件。5.6)、`useSearchDocuments(conditions)`(`queries/documents.ts`。5.7)、`useSearchSources()`(`queries/sources.ts`)、`useOutOfRangeRedirect`(5.6) | SEP-01(`searchDocuments`)、SEP-03(`listSearchSources`) |
| Q2 本文プレビュー | なし(Q1 の上のダイアログ。URL を持たない) | `components/PreviewDialog.vue`・`PreviewBody.vue`(`SearchPage` が開閉を持つ) | `useDocumentPreview(documentId)`(`queries/document.ts`。5.8) | SEP-02(`fetchDocument`) |

| 操作 | 部品 | 結果 |
| --- | --- | --- |
| 検索の実行 | `SearchForm` | `useSearchConditions().submit(keyword)`(入力が長すぎるときは URL を変えず入力欄のエラーだけ。それ以外で URL が変わるなら `push`。同じなら、検索の対象のときだけ `refetch`、未入力・長すぎるときは何もしない。5.6) |
| データソースの反映(メニューを閉じる・選択を外す) | `SourceMenu`・`SourceFilter` | `setSources(ids)`(`push`) |
| ページの移動 | `ResultPagination` | `setPage(n)`(`push`)→ 完了後に件数行へフォーカス |
| 再試行 | 各エラーの表示 | 該当の Query の `refetch()`(プレビューの続きは `fetchNextPage()`) |
| プレビューを開く・閉じる | `ResultRow`・`PreviewDialog` | `SearchPage` のローカル状態 |

## 15. テストの配置(確定(VG3-4)。SFE-P-21)

| 種類 | 置き場 |
| --- | --- |
| 単体・部品 | 対象の隣の `*.test.ts`(`src/search/**`。F 7.1 と同じ) |
| 移した `shared/api` のテスト | `src/shared/api/*.test.ts` |
| テストの補助 | `tests/support/search/`(`mount.ts`・`mockApi.ts`・`fixtures/`) |
| E2E | `tests/e2e/search/` |
| 依存ルールの回帰 | `tests/support/dependencyRules.test.ts`・`dependencyMatrix.test.ts` に行を足す |

- E2E の規約(`.claude/rules/e2e-testing.md`)と、CI の `ci_changes.py`(`apps/web/.*` で `web`・`openapi`・`e2e` が動く。事実: `.github/scripts/ci_changes.py:140-144`。**変更は要らない見込み**)への影響は前提タスク ST-7・ST-8 に渡す。

---

# 第 III 部 前提タスク・反映点・確認状況

## 16. 前提タスク(確定(VG3-3)。SFE-P-26)

| ID | 対象 | 内容 | 本書の節 |
| --- | --- | --- | --- |
| ST-1 | `apps/web/nginx/default.conf` | `/search` の 301、`/search/`・`/search/assets/` の location、`/` の 302 の行き先を `/search/` に。完了条件は下の「配信の完了条件」 | 3.4 |
| ST-2 | `apps/web/Dockerfile`・`.dockerignore` | `vite.search.config.ts` のコピー、`dist-search` → `html/search`、`dist-search/` の除外。完了条件は下の「配信の完了条件」 | 3.5 |
| ST-3 | `vite.search.config.ts`(新設)・`package.json`・`tsconfig.node.json`・`.gitignore`・`.prettierignore` | Search のビルドと開発サーバー | 3.2・3.6 |
| ST-4 | `openapi-ts.config.ts`・`scripts/gen-api.sh`・`gen-api-check.sh`・`openapi_export.py` の docstring・生成物のコミット・ルート `README.md` の「CI」 | 型生成(HO-91 の (2)(3)) | 5.2 |
| ST-5 | `src/shared/api`・`src/admin/api`(移動)・`statusMaps.ts`・`icons.ts` | `shared/` の見直し | 12 章 |
| ST-6 | `eslint.config.js`・`tests/support/dependencyRules.test.ts`・`dependencyMatrix.test.ts` | Search のゾーン・SR-1〜10・R3・R13 の文言 | 13 章 |
| ST-7 | `playwright.config.ts`・`tests/support/shared/e2eServer.ts`・`tests/e2e/globalSetup.ts`・`tests/support/setup.ts`・`.claude/rules/e2e-testing.md`・README の E2E の範囲の表 | 2 つ目のプロジェクトと開発サーバー(Admin の `testIgnore` は `'**/tests/e2e/search/**'`)、`globalSetup.ts` の `config.projects[0]` 前提を 2 つのサーバーを温める形に変更、Vitest の setup に Search のクライアント。Admin の E2E だけでも Search の開発サーバーが起動することを規約・README に書く | 9 章 |
| ST-8 | `.github/`(`ci.yml`・`ci_changes.py`) | 変更は要らない見込み。E2E のシャードが 2 つの開発サーバーを起動することと、所要時間を確かめる | 5.2・15 章 |
| — | Issue #99 | Search View の配信の前に、アクセスログの `q` の対策(Referer・`/search/` の HTML 取得の行を含む。SF 7.2 の申送案-c) | 3.4 |

**分け方(確定(VG3-3))**: 2 つにする。

1. **土台**(ST-3〜ST-8): `apps/web` の中だけの変更で、Admin の振る舞いを変えず、配信もしない。Search View の実装タスクの最初のフェーズとして入れる(空の Search の画面が `npm run dev:search` で開き、ビルド・lint・型生成の検査・E2E の空のプロジェクトが通るところまで)。
2. **配信**(ST-1・ST-2): Search View の実装が終わった後、同じ変更で入れる。`/` の 302 の変更を Search の配信と同時にする(確定(VG1-5))ため、この 2 つを分けない。Issue #99 が先に終わっていること。

**配信の完了条件**(ST-1・ST-2): 既存の E2E(9.2)は Vite の開発サーバーを使い、Dockerfile・Nginx を通らないので、**ビルドした `web` の Docker イメージ**(Nginx 経由)で次を確かめる。ヘルスチェックは `/admin/` のまま(3.4)。

| # | 確認 | 期待 |
| --- | --- | --- |
| 1 | `GET /` | 302 で `Location: /search/` |
| 2 | `GET /search/` | 200 で Search View の HTML(`/search/assets/` を参照する `index.html`) |
| 3 | 2 の HTML が参照する `/search/assets/` の JS・CSS | 200 で取得できる |
| 4 | `GET /admin/` | 引き続き 200 で Admin View の HTML(ヘルスチェックも成功) |
| 5 | `GET /search/?q=…`(クエリ付き)を直接開く | 200 で Search View の HTML(SPA フォールバック。ブラウザで開くと条件が復元される) |
| 6 | Nginx のリクエスト行の上限を超える長い `/search/?…`(例: 256 文字の `source` を 50 件) | Nginx の 414(既知の制約の確認。5.6・SF 3.6) |

確認の手段(curl などの手動の手順か、スクリプト・CI のジョブにするか)は配信のタスクで決める(未決。本書は確認の項目だけを決める)。

採らなかった案: (a) 全部を 1 つの前提タスク — 配信だけが Search の実装の完了を待つので、土台の変更が長く寝る。(b) ST ごとに別タスク — 依存(ST-3 が ST-4・6・7 の前提)の調整が増える。

## 17. 他文書への反映点(P4 の入力。確定(VG3-4))

| ID | 文書 | 節 | 内容 |
| --- | --- | --- | --- |
| RF-1 | A | 2.2(`/` の行・「上記以外」の行・`/admin/…` の行の後) | `/search/…` の行を足す(Search View。`web` が配信。フォールバックは `/search/` 配下。本書 3.4)。`/` は「Search View の配信と同時に 302 `/search/`(それまでは `/admin/`)」に。BAPI-U-4 の「未決」を解消の記述に |
| RF-2 | A | 10.4(BAPI-U-4)・9.2(HO-49・HO-76・HO-91・HO-93 の状態)・9.2 に HO-94〜 | BAPI-U-4 を解消(VG1-5・本書)。HO-49 の Search View の配置・`shared` の範囲の部分、HO-76 の BAPI-U-4 の部分、HO-91 を「本書で決定(ゲート 3 の後)」に。HO-93 は Issue #99 との関係を追記。新しい HO は 18 章 |
| RF-3 | E | 1.3 | Search View の置き場・別ビルドが決まったこと(本書を参照)。FARC-U-17 を解消 |
| RF-4 | E | 3.3・FARC-P-40 | `/search/` の location と、`/` の 302 の行き先の変更(配信と同時)。本書 3.4 を参照 |
| RF-5 | E | 3.5 | Docker のビルドが 2 つの出力を持つこと |
| RF-6 | E | 5.2 | 生成の設定が配列になり、Search の生成物もコミット・検査すること(Admin の出力は変わらない) |
| RF-7 | E | 5.3 | `fetchWithTimeout` などの置き場が `shared/api` に移ったこと(振る舞いは変えない) |
| RF-8 | E | 10.2・11.1・11.2 | Playwright のプロジェクトと開発サーバーが 2 つ。ESLint のゾーンに Search。`gen:api:check` の対象に Search |
| RF-9 | F | 1.2・2.1・2.3・3.2・3.3 | `src/search/` の存在と、`shared/api` の範囲(HTTP の汎用処理)。2.3 の「決めない」を本書の参照に。FMOD-U-7 を解消 |
| RF-10 | F | 6 章 | R1・R3・R13・R15 の文言(13.1)。Search の規則(SR-1〜10)は本書が正で、F は参照だけ |
| RF-11 | F | 2.4・7.1 | ルート直下の設定ファイルに `vite.search.config.ts`。テストの配置に `tests/support/search/`・`tests/e2e/search/` |
| RF-12 | `.claude/rules/e2e-testing.md`・README | E2E の範囲の表 | Search の E2E(9.2)。**本タスクでは変えず、前提タスク ST-7 で直す**(Search の E2E がまだ存在しないため。0014 の補足) |
| RF-13 | SF | 4.3・8.3 | 4.3 にクライアントのタイムアウトの行(I-175)。8.3 の SF-U-3・4・5 を本書の回答で解消 |
| RF-14 | UI | 5.8・5.9・6.4・6.5・14 章 | 5.8 の「前の結果を残すかは P3」を本書 5.7 の結論に。5.9・6.5 にタイムアウトの行(I-175)。6.4 の「描画の上限は P3」を本書 5.8 に |
| RF-15 | DS | — | 変更なし(DS v0.3 11 章が「`shared/` の範囲はフロントエンド設計が決める」としており、本書が決めた) |
| RF-16 | SD' | 8 章 | HO-91 の (2)(3) が本書で決まったこと。**反映済み**: SD' は改訂せず、A v0.9 の HO-91 に注記した(P4) |

## 18. 申し送り(HO 番号は A v0.9 の 9.2.17 で振った)

対応: 申送-F-1〜F-6 → HO-96〜HO-101(順に 1 対 1)、申送-F-7 → HO-95(SF 7.2 の申送案-e と同じ)。内容の正本は A 9.2.17。

| ID | 対象 | 内容 |
| --- | --- | --- |
| 申送-F-1 | Search View の実装タスク(土台) | ST-3〜ST-8 を最初のフェーズとして実施する(16 章) |
| 申送-F-2 | Search View の実装タスク(配信) | ST-1・ST-2 を Search の実装の後に同じ変更で入れ、`/` の 302 を `/search/` へ替える。Issue #99 が先 |
| 申送-F-3 | `apps/api/src/loreley_api/search/openapi_export.py` | docstring の「コミットしない」を直す(I-173。ST-4 に含める) |
| 申送-F-4 | Search View の実装時 | SF-U-3 の描画の実測(5.8 の方法と基準)。基準を超えたら UI の変更として戻す |
| 申送-F-5 | HO-83・HO-88 の実測 | 429 の実測の結果で、Search の自動の再試行(503 `unavailable` を再試行しない。5.4)を見直す |
| 申送-F-6 | Search View の実装時 | 実機での確認(20.4・20.6)。外部仕様は R3 で確認済み。残るのは、Search の開発サーバー・ビルドと Admin の開発サーバーへの副作用(SFE-U-1)、Search の生成物の実物(SFE-U-3)、E2E のシャードの所要時間(SFE-U-5)、Vuetify の 11.3(SFE-U-6) |
| 申送-F-7 | Admin View(別タスク) | Admin → Search の導線(SF 7.2 の申送案-e。ゲート 1 の VG1-6)。本書では扱わない |

## 19. 提案(要件にないため本書の設計に含めないもの)

- **Search の HTML に `<meta name="referrer" content="no-referrer">`**(または Nginx で `/search/` に `Referrer-Policy`): 同一オリジンの SEP-01〜03・アセットの要求の Referer に `q` が入らなくなる(SF 3.6 の (a))。Issue #99 の対策の選択肢の 1 つで、#99 の設計で採否を決める。
- **Search の実バックエンドのスモーク**(Admin の `tests/real-backend/` と同じ形): 要件にない。Search View の実装の後に必要なら別タスク。

---

## 20. 確認状況

### 20.1 確認した事実(2026-12-08)

- Admin のビルド・配信・型生成・テストの現状: `apps/web/vite.config.ts`(`base: '/admin/'`、Vitest の `include` は `src/**/*.test.ts` と `tests/support/**/*.test.ts`)、`apps/web/index.html`、`nginx/default.conf:13-83`、`Dockerfile:36-47`、`openapi-ts.config.ts`(単一の設定・`infiniteQueryOptions: false`)、`scripts/gen-api.sh`・`gen-api-check.sh:14-15`、`package.json:9-21`、`playwright.config.ts`(プロジェクト 1 つ・`webServer` 1 つ)、`tests/support/shared/e2eServer.ts`、`.prettierignore`、`eslint.config.js:52・587・608`。
- Admin の API クライアント・Query: `src/admin/api/client.ts:13-166`、`errors/toApiError.ts:15-65`、`responseShapes.ts`、`src/admin/queries/queryClient.ts:25-63`、`src/admin/app/setupVuetify.ts`、`src/shared/theme/icons.ts`(`mdiChevronUp`・`mdiMagnify` はない)、`src/shared/ui/statusMaps.ts`(`document` はない)、`src/shared/theme/display.ts`。
- Search API: `apps/api/src/loreley_api/search/criteria/keyword.py:15-30`(空白の除去 → NFC → 空 → 長さ)、`openapi_export.py:1-14`(docstring の「コミットしない」)。
- CI: `.github/scripts/ci_changes.py:128-144`(`apps/api/.*`・`apps/web/.*` で `openapi` が動く)。
- 空白の集合の差(5.9): `python3` の `str.isspace()` と `node` の `String.prototype.trim()` で全コードポイントを判定した(本書の作成時。版はローカルの既定)。
- 読んだ文書: SF・UI・DS v0.3・E v0.6・F v0.8・A v0.9(2.2・5.6・9.2.16・10.4)・S v0.2(2・4〜6 章)・SD' v0.2(8 章)・R1・R2・R3・作業記録 0001〜0004・0007・0009・0010。
- 外部仕様(R3 `agent_tasks/20261208_create_search_view_design/research/search-frontend-external-specs.md`。2026-12-08。インストール済みの実物のソース・型定義と公式文書で確認): Vite 8.3.8 の `root`(作業ディレクトリ基準)・`cacheDir`・`envDir`・`publicDir`・`build.outDir`(`root` 基準)、`cacheDir` の既定と事前バンドルのハッシュに `root` が入ること、`server.fs.allow` の既定(このリポジトリでは `apps/web`)、`emptyOutDir` の既定、dev の SPA フォールバック(R3 2.1)。vite-plugin-vuetify 2.1.3 の `styles.configFile` は `root` 基準(2.2)。Hey API 0.99.0 の配列設定のジョブの独立・`baseUrl` の既定・`*InfiniteOptions` の生成条件(2.3)。TanStack Query 5.108.4 の取り消しの条件・無限の取得の再取得・`isFetchNextPageError`(2.4)。Playwright 1.65.1 の配列の `webServer`(すべて起動・`globalSetup` より前)・プロジェクトの `testDir`・`use`・`testIgnore` の照合(2.5)。

### 20.2 確定(SFE-K)

| ID | 内容 | 出典 |
| --- | --- | --- |
| SFE-K-1 | Search View は `/search/` に置き、同じ `apps/web` の中で Search 専用の Vite 設定・別ビルドにする。`/` の 302 の行き先は、Search View の実装・配信と同時に `/search/` へ替える(前提タスク) | VG1-5 |
| SFE-K-2 | 検索条件(キーワード・データソース・ページ)を URL に反映する。条件の変更は履歴に積み、正規化は置き換える | VG1-4(SF-P-17) |
| SFE-K-3 | プレビューはダイアログで、開閉を URL・履歴に入れない | VG1-2・VG2-3(SF-P-16) |
| SFE-K-4 | Search から Admin への導線を出さない | VG1-6 |
| SFE-K-5 | 古い応答で新しい条件の表示を上書きしない | VG1-7(SF-P-19) |
| SFE-K-6 | SEP-03 が失敗しても、URL で指定された選択はそのまま送る。データソースの選択の変更はメニューを閉じたときに 1 回反映する | VG2-4・VG2-2 |
| SFE-K-7 | `StatusTag` の `kind=document` を `shared/ui/statusMaps.ts` に、`mdiChevronUp`・`mdiMagnify` の 2 つを `shared/theme/icons.ts` に足す。トークン・`defaults` は Admin と共有する 1 組 | VG2-4(DS v0.3 4.1・11 章、UI 11.1)、VG4-1(`mdiMagnify`) |
| SFE-K-8 | フロントエンド設計は 1 本にまとめ、章でアーキテクチャとモジュール構成を分ける | 0003 の A-1 |
| SFE-K-9 | Nginx・Dockerfile・compose の実装変更は本タスクのスコープ外 | 0001 |

### 20.3 ゲート 3 で確定した判断(SFE-P。ID は変えない)

すべてゲート 3(2026-12-08。作業記録 0014)で推奨どおり確定した。対応: VG3-1 = SFE-P-9、VG3-2 = SFE-P-7、VG3-3 = SFE-P-4・5・26、VG3-4 = それ以外(一括承認)。

| ID | 内容 | 節 | 区分 |
| --- | --- | --- | --- |
| SFE-P-1 | `vite.search.config.ts`(`root: src/search`・`base: /search/`・`outDir: dist-search`・`emptyOutDir`・ポート 5174・`cacheDir` を `apps/web/node_modules/.vite-search` に分ける・`root`・`outDir`・`cacheDir`・`styles.configFile` は設定ファイルからの絶対パス・共通部分は 1 か所)。依存を足さない | 3.2・2 章 | 確定(VG3-4) |
| SFE-P-2 | Search の HTML と入口を `src/search/index.html`・`src/search/main.ts` に置く | 3.3 | 確定(VG3-4) |
| SFE-P-3 | 開発サーバー `npm run dev:search` はポート 5174(Admin の 5173 と同時に起動できる) | 3.2・3.6 | 確定(VG3-4) |
| SFE-P-4 | Nginx に `= /search`(301)・`/search/`(フォールバック・no-cache)・`/search/assets/`(404・immutable・gzip)を足し、`/` を 302 `/search/` に | 3.4 | 確定(VG3-3) |
| SFE-P-5 | Docker のビルドで `dist-search` を `html/search` に置く。ヘルスチェックは `/admin/` のまま | 3.4・3.5 | 確定(VG3-3) |
| SFE-P-6 | `build` が Admin と Search の両方を作る。`dev:search` を足す | 3.6 | 確定(VG3-4) |
| SFE-P-7 | HO-91 の (2)(3): `openapi-ts.config.ts` を配列に、`gen-api.sh`・`gen-api-check.sh` に Search を足し、`openapi/search-v1.json` と生成物をコミットする。CI は変えない | 5.2 | 確定(VG3-2) |
| SFE-P-8 | Search の起動・`createVuetify` を Search が別に呼ぶ・Vue Router の 1 route と catch-all の置き換え | 4.1・4.2 | 確定(VG3-4) |
| SFE-P-9 | `shared/` の範囲: HTTP の汎用部分(`fetchWithTimeout`・`validateResponseBody`・エラーの共通の正規化・形の検査の関数)を `admin/api` から `shared/api` へ移す(12 章の (B))。Admin の公開口・振る舞いは変えない | 12 章 | 確定(VG3-1) |
| SFE-P-10 | Search の API クライアント: 読み取りのタイムアウト 45 秒、`parseAs: 'json'`、3 SEP の最小限の形の検査、パス値の検証なし | 5.3 | 確定(VG3-4) |
| SFE-P-11 | 自動の再試行(SF-U-5): 通信断と Nginx の 502〜504 は 1 回(1 秒後)。JSON の 503 `unavailable`・5xx・タイムアウト・4xx は再試行しない | 5.4 | 確定(VG3-4) |
| SFE-P-12 | URL のパラメータ `q`・`source`・`page`、正規の形、復元の規則、Query の key は生成物のもの | 5.5・5.6 | 確定(VG3-4) |
| SFE-P-13 | 前の結果を残すのは同じ条件の中のページの移動だけ | 5.7 | 確定(VG3-4) |
| SFE-P-14 | 古い応答の扱いは key の分離と `signal` による中断 | 5.7 | 確定(VG3-4) |
| SFE-P-15 | プレビューは `useInfiniteQuery`・`gcTime: 0`。本文はページごとの `<span>`。上限・仮想スクロールなし(SF-U-3)。実装時に実測する | 5.8 | 確定(VG3-4) |
| SFE-P-16 | キーワードの空白の除去を API(Python の `isspace`)と同じ集合にする(SF-U-4) | 5.9 | 確定(VG3-4) |
| SFE-P-17 | エラーの写像(6 章)。クライアントのタイムアウトは 504 と同じ表示 | 6 章・5.3 | 確定(VG3-4) |
| SFE-P-18 | ディレクトリ構成と、画面 → route → ページ → composable → SEP の対応 | 11 章・14 章 | 確定(VG3-4) |
| SFE-P-19 | 依存ルール SR-1〜10 と、F の R1・R3・R13・R15 の文言の変更 | 13 章 | 確定(VG3-4) |
| SFE-P-20 | ESLint のゾーンを Search の層ごとに足す | 13.3 | 確定(VG3-4) |
| SFE-P-21 | Vitest は 1 つの設定で両方。Search のテストの補助は `tests/support/search/` | 9.1・15 章 | 確定(VG3-4) |
| SFE-P-22 | E2E: `tests/e2e/search/`、Playwright のプロジェクト `search-chromium` とポート 15174 の開発サーバー、Admin のプロジェクトに `testIgnore: '**/tests/e2e/search/**'`、`globalSetup` で 2 つのサーバーを温める、範囲は 9.2 | 9.2 | 確定(VG3-4) |
| SFE-P-23 | 入力欄のキーワードが長すぎるときの「検索」は URL を変えず入力欄にエラーを出すだけ(UI 5.3)。同じ条件で「検索」を押したときは URL を変えず、条件が検索の対象(キーワードかデータソースがあり、キーワードが長すぎない)のときだけ SEP-01 を取り直す(`refetch`。`enabled: false` を無視するため呼ぶ側で判定)。未入力・長すぎるときは何もしない | 5.6 | 確定(VG3-4) |
| SFE-P-24 | `document.title` は Search の純粋関数とページの `watchEffect` | 4.3 | 確定(VG3-4) |
| SFE-P-25 | Search 専用の `QueryClient` と、状態の置き場(URL・Query・部品のローカル状態。Pinia なし)。ページの移動後のフォーカスを取得の完了時に移すこと(8 章)を含む | 5.4・7 章・8 章 | 確定(VG3-4) |
| SFE-P-26 | 前提タスクを「土台」(ST-3〜8。Search 実装タスクの最初のフェーズ)と「配信」(ST-1・2。Search 実装の後。Issue #99 が先)の 2 つに分ける | 16 章 | 確定(VG3-3) |


### 20.4 未決・実装時確認(SFE-U)

| ID | 内容 | 確認方法 | 時期 |
| --- | --- | --- | --- |
| SFE-U-1 | **外部仕様は解消**(`fs.allow`・`emptyOutDir`・`cacheDir`・`envDir`・`publicDir`・`outDir` の基準、dev のフォールバック。R3 2.1)。**残るもの**: (a) `vite.search.config.ts` で、空の Search の画面が `dev:search` で開き、ビルドが `dist-search/` に出ることの実機確認(HTML の `./main.ts` の解決を含む)。(b) **Admin の開発サーバーへの副作用**: Admin(`root: apps/web`・入口の指定なし)の依存の走査は `root` 以下の `**/*.html` を対象にし、除外は `dist`・`node_modules` などだけなので、`src/search/index.html` とローカルでビルドした `dist-search/index.html` も走査される(R3 2.1。ソースで確認)。後者で警告・失敗が出るかは未確認 | ST-3 で「Search をビルドしてから Admin の `npm run dev` を起動する」を試す。(b) で問題が出たら、Admin の `optimizeDeps.entries` を `index.html` に限るなどで対処し、Admin の設定の変更として扱う。(a) で問題が出たら 3.2 の (c') に替える | ST-3 |
| SFE-U-2 | **解消**(R3 2.2): `styles.configFile` の相対パスは Vite の `root` 基準。3.2 の案(絶対パス)どおり | — | — |
| SFE-U-3 | 外部仕様は**解消**(配列設定のジョブの独立・`baseUrl` が `servers[0].url`・`offset` を持つ操作に `*InfiniteOptions` が出る。R3 2.3)。**残るもの**: Search の生成物の実物(SDK・Options の名前、`queryFn` が `signal` を `fetch` に渡すこと。Admin の生成物からの類推) | ST-4 で生成して確かめる | ST-4 |
| SFE-U-4 | **解消**(R3 2.4): 観察者が 0 で `signal` を読んでいれば取り消す。無限の取得の再取得は全ページを先頭から順に取り直す。`isFetchNextPageError` がある。5.7・5.8 に反映した | 単体テストで振る舞いを固定する(確認ではなく回帰の防止) | 実装 |
| SFE-U-5 | 外部仕様は**解消**(配列の `webServer` はすべて起動し `globalSetup` より前、プロジェクトの `testDir`・`use`・`testIgnore` の扱い。R3 2.5)。**残るもの**: E2E のシャードで 2 つの開発サーバーを起動したときの所要時間(実測の対象) | ST-7・ST-8 で測る | ST-7・ST-8 |
| SFE-U-6 | Vuetify 4.3.4 の UI 11.3 の 5 項目 | 8 章の表の方法 | 実装の最初 |
| SFE-U-7 | プレビューの描画性能(SF-U-3) | 5.8 の方法と基準 | 実装 |
| SFE-U-8 | Search の自動の再試行と 429 の関係 | HO-83・HO-88 の実測 | 別タスク(申送-F-5) |
| SFE-U-9 | `build` が 2 回の `vite build` になったときの時間(R1 の未確認事項) | ST-3 で測る | ST-3 |
| SFE-U-10 | `apps/api` の Python の版での `str.isspace()` の集合が 5.9 の集合と同じか | `uv run --project apps/api python -c ...` で全コードポイントを判定し、単体テストの期待値と比べる | 実装 |

### 20.5 既存設計との不整合(I-170〜179)

| ID | 文書 | 内容 | 対応 |
| --- | --- | --- | --- |
| I-170 | A 2.2・10.4(BAPI-U-4)、E 1.3・3.3(FARC-P-40・FARC-U-17)、F 2.3(FMOD-U-7) | Search View の置き場・`/` の扱い・`shared` の範囲を「未決・暫定」と書いている。VG1-5 と本書で決まった | RF-1〜4・RF-9(P4) |
| I-171 | F 6 章の R13・R15・R3 | `createVuetify` を `admin/app/setupVuetify.ts` だけ、HTTP を `admin/api`・`shared/api` だけに限っている。Search を足すと文言が合わない | RF-10(P4)・ST-6 |
| I-172 | E 10.2、`.claude/rules/e2e-testing.md`、README の E2E の範囲の表 | E2E のプロジェクト・開発サーバー・`baseURL` を Admin だけの前提で書いている | RF-8・RF-12・ST-7 |
| I-173 | `apps/api/src/loreley_api/search/openapi_export.py:9-12`、SD' 8 章(SAM-P-17 の (1)) | 「書き出した JSON はコミットしない」。HO-91 の (2)(3) を本書で決めた(確定(VG3-2))ので食い違う(SD' 8 章は「Search View の設計時に (2)(3) を選ぶ」としているので、設計の矛盾ではなく実装の注記の更新) | ST-4・申送-F-3 |
| I-174 | SD' 8 章 | (2) の説明が「`gen-api-check.sh` の `diff` を 1 つ足す」としているが、`openapi/search-v1.json` は既存の `diff -r openapi` が既に比べる。足す `diff` は生成ディレクトリの分(5.2)。設計の矛盾ではない | 記録のみ |
| I-175 | SF 4.3・UI 5.9・6.5 | クライアントのタイムアウト(`ApiError` の `timeout`)の行がない。Admin(E 6.5)にはある | **反映済み**。504 と同じ表示(確定(VG3-4)。SFE-P-17)。RF-13(SF 4.3 に行を足した)・RF-14(UI 5.9・6.5 に行を足した。P4) |

### 20.6 外部仕様の確認点(調査に回すもの)

外部仕様の根拠は R1 と R3(`research/search-frontend-external-specs.md`)。R3 で確認した結果は 20.1・20.4 と各節に反映した。

| # | 論点 | 状態 | 根拠 |
| --- | --- | --- | --- |
| 1 | Vite 8.3: `root` をサブディレクトリにしたときの `server.fs.allow`・`cacheDir`・`envDir`・`publicDir`・`outDir` の基準、`emptyOutDir`、2 つの開発サーバーのキャッシュ、dev のフォールバック | 確認済み(3.2 の `root`・`cacheDir` を絶対パスに修正) | R3 2.1 |
| 1' | Admin の開発サーバーが `src/search/index.html`・`dist-search/index.html` を依存の走査に含めたときの影響 | 未確認(SFE-U-1 の (b)。実機) | R3 2.1・5 章 |
| 2 | vite-plugin-vuetify 2.1.3: `styles.configFile` の基点 | 確認済み(`root` 基準) | R3 2.2 |
| 3 | @hey-api/openapi-ts 0.99.0: 配列設定の独立性・`baseUrl`・`*InfiniteOptions` の条件 | 確認済み。Search の生成物の実物は ST-4(SFE-U-3) | R3 2.3 |
| 4 | TanStack Query v5(Vue): 取り消しの条件・無限の取得の再取得・`isFetchNextPageError` | 確認済み(5.7・5.8 に注記) | R3 2.4 |
| 5 | Playwright 1.65.1: 配列の `webServer`・プロジェクトごとの `testDir`・`baseURL`・`testIgnore` の照合 | 確認済み(9.2 の `testIgnore` を修正)。シャードの所要時間は実測(SFE-U-5) | R3 2.5 |
| 6 | Vuetify 4.3.4: UI 11.3 の 5 項目 | 未確認(SFE-U-6。調査より実物での確認が早い) | — |
