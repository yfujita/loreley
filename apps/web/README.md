# web

Loreley の Web UI(Admin View)。Vue 3 + Vuetify 4 + Vite の SPA で、`/admin/` 配下で配信する。

画面は 9 つ(ダッシュボード D1、データソース一覧 S1・詳細 S2・登録 S3・編集 S4、ジョブ一覧 J1・詳細 J2、文書確認 X1、OpenSearch 状態 O1。記号は `docs/v0.x/ui-design/admin-view-v0.1.md` の画面一覧による)と、SPA 内の 404。API は `/api/admin/v1/` の Admin API だけを呼ぶ。

## Node の版

Node は `.nvmrc` の版(24.15.0)に合わせる。`package.json` の `engines` は `^22.22.2 || ^24.15.0 || >=26`、`.npmrc` は `engine-strict=true` で、範囲外の Node(例: 25)では `npm install` / `npm ci` が失敗する。その場合は `.nvmrc` の版に切り替える。

```sh
nvm use   # または nodebrew / Docker の node:24 など
```

## コマンド

すべて `apps/web` で実行する(リポジトリ直下から `vitest --root apps/web` などは使えない)。

```sh
npm ci                  # 依存のインストール(package-lock.json どおり)
npm run dev             # 開発サーバー: http://localhost:5173/admin/(API は compose の web へ転送。下の「開発サーバーの /api の転送先」)
npm run build           # 型検査 → vite build(成果物は dist/。index.html は直下)
npm run preview         # dist/ の確認
npm run typecheck       # vue-tsc による型検査(src・tests・設定ファイルの 3 つの tsconfig)
npm run lint            # ESLint(依存ルールの検査を含む)
npm run format          # Prettier で整形する
npm run format:check    # Prettier の検査だけ(書き換えない)
npm run test            # Vitest(単体・コンポーネント・契約)
npm run test:e2e        # Playwright(Chromium)
npm run gen:api         # OpenAPI と API クライアントの生成
npm run gen:api:check   # 生成物が最新かの検査
```

- 開発サーバーの URL は末尾スラッシュ付きの `/admin/`。`/admin`(スラッシュなし)は dev では 404 になる。Vite の既定で `localhost` だけを待ち受ける(環境によっては `127.0.0.1` で接続できない。`http://localhost:5173/admin/` を使う)。
- `sass` は Vuetify の SASS 設定(`src/shared/theme/settings.scss`)に必要なため dependencies に入れている。

### 品質ゲートの実行順

変更後は次の順で通す(短時間で終わるものを先に、約 18 分かかる E2E を最後に置く)。`build` は `typecheck` を含む。

前提: `uv`(`gen:api:check` が `apps/api` の Python 環境で OpenAPI を書き出す)/ `npx playwright install chromium`(E2E の初回。下の「テスト」)/ ポート 15173 が空いていること(E2E は専用ポート固定で、使用中だと起動に失敗する)。

```sh
npm run gen:api:check && npm run typecheck && npm run lint && npm run format:check \
  && npm run build && npm run test && npm run test:e2e
```

## API クライアントの生成

`src/admin/api/generated/`(型・SDK・Query)は生成物で、**手で編集しない**。Admin API の変更に追従するときは `npm run gen:api` を実行し、差分をコミットする。2 段で動く(`scripts/gen-api.sh`)。

1. `apps/api` の Python 環境(`uv run --locked`)で `openapi/admin-v1.json` を書き出す(`loreley_api.admin.openapi_export`)
2. `@hey-api/openapi-ts`(`openapi-ts.config.ts`)で `src/admin/api/generated/` を生成する

`gen:api:check`(`scripts/gen-api-check.sh`)は、一時ディレクトリへ同じ手順で再生成し、`openapi/` と `src/admin/api/generated/` を作業ツリーと比べる。差(内容の違い・追加・欠落)があれば非 0 で終わる。作業ツリーも `uv.lock` も変更しない。どちらも **`uv` が必要**。Docker ビルドでは実行しない(生成物はコミット済み)。

## テスト

- **Vitest**(`npm run test`): jsdom 環境、タイムゾーンは `Asia/Tokyo`。`src/**/*.test.ts` と `tests/support/**/*.test.ts` が対象。単体・コンポーネント・契約(コミット済みの OpenAPI と手書きの応答の型の表の整合)のテスト。絞り込みは `npm run test -- src/admin/router`、`npm run test -- -t "テスト名の一部"`。
- **Playwright**(`npm run test:e2e`): Chromium のみ。`tests/e2e/*.spec.ts`。**API はすべてモック**(`tests/support/mockApi.ts`)し、モックしていない `/api/` への要求は失敗として報告する。dev サーバーを E2E 専用ポート 15173 で自動起動する(`playwright.config.ts`・`tests/support/e2eServer.ts`。手動確認用の 5173 のサーバーは再利用しない。転送先も届かない値にしてある)。全件で約 18 分かかる。絞り込みの例:

```sh
npx playwright install chromium                          # 初回だけ。ブラウザが未導入のとき
npx playwright test tests/e2e/jobs.spec.ts               # ファイル単位
npx playwright test tests/e2e/shell.spec.ts -g "スキップ"  # 題名で絞り込み
```

`tests/support/` は共通部品。`setup.ts`(Vitest の共通設定)、`mount.ts`・`composableTesting.ts`・`queryTesting.ts`(本番に近い Router・QueryClient・Vuetify の土台でのマウント)、`fetchStub.ts`(`fetch` を差し替えて生成クライアントを実際に通す)、`fixtures/`(API 応答のサンプル)、`e2eTest.ts`・`mockApi.ts`・`unmockedApi.ts`・`screenCases.ts`(E2E の土台・モック・横断確認の画面一覧)がある。

## 依存ルール

モジュール間の依存(層の向き、`@/` 別名の使用、Vuetify・Vue Query・`@mdi/js`・HTTP の使用場所など。R1〜R17)は、`eslint.config.js` の `no-restricted-imports` などで機械検査する。`npm run lint` が検査する。規則を変えたときに違反が止まらなくならないよう、違反サンプルのテストが `tests/support/dependencyRules.test.ts`(と `dependencyMatrix.test.ts`)にある。設計は `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-module-structure-v0.2.md` の 6 章。

## ディレクトリ構成

```
src/admin/             Admin View
  api/                 API クライアントの公開口(client・エラー分類・パス引数・generated/ は生成物)
  app/                 App.vue と Vuetify・Router・Query の初期化
  components/          画面横断の部品(データテーブル・確認ダイアログ・フィルター・自動更新スイッチなど)
  composables/         画面横断の composable(パンくず・タイトル・一覧のクエリ・画面の状態など)
  dialogs/             操作ダイアログ(クロール起動・ジョブ取消・再実行・ロック解放・ソース削除)
  features/            画面ごとの実装(dashboard・sources・jobs・documents・opensearch)
  lib/                 vue に依存しない純粋な関数・型・定数(画面の状態の決定など)
  queries/             Vue Query の query・mutation とキャッシュの無効化
  router/              route 定義・ガード・404・スクロール
  shell/               サイドバー・モバイルバー・スキップリンク・外部リンク
  templates/           ページの型(一覧・詳細・フォーム・ダッシュボード)・ヘッダー・パンくず
src/shared/            Admin View に限らない共通部分
  api/                 API エラーの型と Unicode の扱い
  lib/                 日時・数値の整形
  theme/               デザイントークン・Vuetify の既定値・アイコン・グローバル CSS
  ui/                  共通 UI 部品(スナックバー・エラー要約・状態ブロックなど)
openapi/               Admin API の OpenAPI(admin-v1.json。gen:api の出力)
scripts/               gen-api.sh・gen-api-check.sh
tests/e2e/             Playwright の spec と globalSetup(dev サーバーの暖機)
tests/support/         テストの共通部品(上記)と、依存ルール・環境のテスト
nginx/                 web コンテナの Nginx 設定
```

設定ファイル: `vite.config.ts`(dev サーバーの転送と、Vitest の設定=`test`)・`eslint.config.js`・`playwright.config.ts`・`openapi-ts.config.ts`・`tsconfig*.json`・`Dockerfile`。

## 設計書

- `docs/v0.x/system-design/ui-admin/frontend/`: アーキテクチャ(`ui-admin-frontend-architecture-v0.2.md`)とモジュール構成(`ui-admin-frontend-module-structure-v0.2.md`)。版番号が最大のものが最新
- `docs/v0.x/system-design/ui-admin/`: Admin 画面の機能設計(機能一覧・MVP と将来拡張の区分)
- `docs/v0.x/ui-design/`: UI デザイン仕様・ワイヤーフレーム・静的 HTML モック(`mockups/`)

## 開発サーバーの `/api` の転送先

dev サーバーは `/api` を `http://127.0.0.1:8090`(compose の `web` コンテナの公開ポート。`WEB_HOST_PORT` の既定値)に転送する。使う前に、`deploy/compose` で `docker compose up -d --build` を実行して `web` を起動しておく(`web` が `/api/` を `api` に中継する)。

転送先は環境変数 `LORELEY_DEV_API_TARGET` で上書きできる(クライアントに露出させないため `VITE_` は付けない)。`WEB_HOST_PORT` を変えたときなどに指定する。compose の `api` はホストに公開されないので、`http://127.0.0.1:8080` は指定できない。

```sh
LORELEY_DEV_API_TARGET=http://127.0.0.1:8091 npm run dev
```

## `web` コンテナ(Docker ビルド)

`Dockerfile` は、Node のステージで `npm ci` → `npm run build`(型検査 → `vite build`)を行い、`dist/` を Nginx のイメージの `/usr/share/nginx/html/admin` にコピーする。Nginx が `/admin/` を静的配信し、`/api/` を `api:8080` に中継する(設定は `nginx/default.conf`)。ビルドには npm レジストリへの接続が必要。型生成(`gen:api`)はビルドで行わない。

```sh
docker build -t loreley-web apps/web   # リポジトリのルートで実行
```

通常は compose(`deploy/compose` の `web` サービス)から起動する。起動・公開範囲・運用は `deploy/compose/README.md` を参照。
