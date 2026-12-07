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

変更後は次の順で通す(短時間で終わるものを先に、E2E を最後に置く)。`build` は `typecheck` を含む。最後は全件ではなく**変更範囲に応じた E2E**(下の「E2E の実行範囲」)。全件(`npm run test:e2e`)は約 18 分(過去の計測)かかる。全件の E2E は CI が担う(Web を変更した PR、定期実行、手動実行。[ルート README の「CI」](../../README.md#ci))ので、ローカルでは通常行わない。

前提: `uv`(`gen:api:check` が `apps/api` の Python 環境で OpenAPI を書き出す)/ `npx playwright install chromium`(E2E の初回。下の「テスト」)/ ポート 15173 が空いていること(E2E は専用ポート固定で、使用中だと起動に失敗する)。

```sh
npm run gen:api:check && npm run typecheck && npm run lint && npm run format:check \
  && npm run build && npm run test
npx playwright test tests/e2e/admin/jobs/    # 変更範囲に応じた E2E(例。対応は「E2E の実行範囲」)
```

## API クライアントの生成

`src/admin/api/generated/`(型・SDK・Query)は生成物で、**手で編集しない**。Admin API の変更に追従するときは `npm run gen:api` を実行し、差分をコミットする。2 段で動く(`scripts/gen-api.sh`)。

1. `apps/api` の Python 環境(`uv run --locked`)で `openapi/admin-v1.json` を書き出す(`loreley_api.admin.openapi_export`)
2. `@hey-api/openapi-ts`(`openapi-ts.config.ts`)で `src/admin/api/generated/` を生成する

`gen:api:check`(`scripts/gen-api-check.sh`)は、一時ディレクトリへ同じ手順で再生成し、`openapi/` と `src/admin/api/generated/` を作業ツリーと比べる。差(内容の違い・追加・欠落)があれば非 0 で終わる。作業ツリーも `uv.lock` も変更しない。どちらも **`uv` が必要**。Docker ビルドでは実行しない(生成物はコミット済み)。

## テスト

- **Vitest**(`npm run test`): jsdom 環境、タイムゾーンは `Asia/Tokyo`。`src/**/*.test.ts` と `tests/support/**/*.test.ts` が対象。単体・コンポーネント・契約(コミット済みの OpenAPI と手書きの応答の型の表の整合)のテスト。絞り込みは `npm run test -- src/admin/router`、`npm run test -- -t "テスト名の一部"`。
- **Playwright**(`npm run test:e2e`): Chromium のみ。**API はすべてモック**(`tests/support/admin/mockApi.ts`)し、モックしていない `/api/` への要求は失敗として報告する。dev サーバーを E2E 専用ポート 15173 で自動起動する(`playwright.config.ts`・`tests/support/shared/e2eServer.ts`。手動確認用の 5173 のサーバーは再利用しない。転送先も届かない値にしてある)。全件(`npm run test:e2e`)は約 18 分(過去の計測)かかる。通常は変更範囲だけを実行する(下の「E2E の実行範囲」)。CI(`CI` 環境変数あり)のときだけ、`playwright.config.ts` が `retries: 2`(リトライで成功したテストは flaky として集計)と blob reporter を使う。ローカルは、失敗を隠さないよう、リトライなし・`list` reporter。

spec の置き場(`tests/e2e/`。`globalSetup.ts` は直下で、dev サーバーの暖機):

| ディレクトリ      | 内容                                                                                                                                                                                                         | tests(2026-12-04 時点の目安。正確な件数は `--list` で確認する) |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------- |
| `admin/<機能>/`   | Admin View の画面・機能ごとの spec。機能は `smoke`・`shell`・`dashboard`・`sources`・`jobs`・`documents`・`opensearch`・`cross-cutting`・`api-client`                                                        | 715(33 files)                                                  |
| `infrastructure/` | E2E の基盤そのものの確認(API モックの動作、未モックの `/api/` の検出、タイムゾーン)。Admin API のモックの確認を含み、`tests/support/admin/`(`blankPage.ts`・`apiErrors.ts`・`mockApi.ts`・`fixtures/`)を使う | 14(2 files)                                                    |

`jobs`(139)・`sources`(116)・`documents`(76)は、describe 単位で複数の spec に分けてある(`jobsList.spec.ts`・`jobDetailPolling.spec.ts` など)。分割した機能で複数の spec が使うヘルパーは `<機能>Helpers.ts`(`jobsHelpers.ts` など。`*.spec.ts` ではないのでテスト対象にならない)に置く。

絞り込みは Playwright 標準のパス指定と `-g` だけで行う(機能単位の projects や専用の npm script は追加していない。`playwright.config.ts` の project は `chromium` のみ)。すべて `apps/web` で実行する。実行前に件数だけ確かめるときは、同じ引数に `--list` を付ける。

```sh
npx playwright install chromium                                  # 初回だけ。ブラウザが未導入のとき
npm run test:e2e                                                 # 全件(約 18 分。通常は使わない)
npx playwright test tests/e2e/admin/                             # アプリ単位(Admin View 全体)
npx playwright test tests/e2e/admin/jobs/                        # 機能単位
npx playwright test tests/e2e/admin/jobs/ tests/e2e/admin/sources/   # 複数の機能
npx playwright test tests/e2e/admin/jobs/jobDetailPolling.spec.ts    # spec 単位
npx playwright test tests/e2e/admin/documents/ -g "読み取り専用"      # describe・題名で絞り込み(一致するテスト全部)
npx playwright test tests/e2e/admin/documents/documentsReadOnly.spec.ts:30   # 1 テスト(ファイル:行。行番号は例)
npx playwright test tests/e2e/infrastructure/ --list             # 実行せずに選択を確認する
```

`-g` は題名の一部に一致するテストすべてが対象になる(上の `"読み取り専用"` は describe の 3 件)。1 件だけにしたいときは `file:line` か、一意な題名を使い、先に `--list` で件数を確かめる。

`tests/support/` はテストの共通部品。置き場は依存先で決める。

- `admin/`: Admin View 固有。`@/admin/**` の型・実装や、Admin API(`/api/admin/v1`)に依存するもの。`mount.ts`・`composableTesting.ts`(本番に近い Router・QueryClient・Vuetify の土台でのマウント)、`fetchStub.ts`(`fetch` を差し替えて生成クライアントを実際に通す)、`apiErrors.ts`・`mockApi.ts`(エラー応答のビルダーと E2E の API モック)、`blankPage.ts`、`screenCases.ts`(横断確認の画面一覧)、`fixtures/`(API 応答のサンプル。Vitest と E2E で共有)など
- `shared/`: アプリ固有の実装・型・フィクスチャに依存しない、共通利用を想定したテスト基盤。`e2eTest.ts`・`unmockedApi.ts`(`test` の拡張と、未モックの `/api/` を失敗にするガード。実環境への誤接続を防ぐ要)、`e2eServer.ts`、`browser.ts`、`layout.ts`、`queryTesting.ts`、`resizeObserverStub.ts`。現時点の実行環境に固有の設定値(`e2eServer.ts` の `/admin/` を含む base URL、`unmockedApi.test.ts` の URL のサンプル)は許容する。アプリを追加するときに必要な汎用化はそのとき行う。admin に依存しないことは `npm run lint` が検査する(下の「依存ルール」)
- 直下: Vitest の基盤とルールの検査。`setup.ts`(Vitest の共通設定)、`dependencyRules.test.ts`・`dependencyMatrix.test.ts`・`eslintInstance.ts`(依存ルールの検査)、`environment.test.ts`

新しい部品は、`admin/` の型・実装・API パスに依存するなら `admin/`、依存しないなら `shared/` に置く。`fetchStub.ts` は `apiErrors.ts` の型を使うため `admin/` にある。

## E2E の実行範囲

E2E は全件で約 18 分かかる。通常の作業では、変更箇所に対応する範囲だけを実行する。全件の実行は CI(GitHub Actions)が担う。Web を変更した PR(`apps/web/**`。`.md` だけの変更を除く。`.github/**` など、影響範囲を限定できない変更も全件になる)、定期実行(毎日 2:15 JST)、手動実行で、全件を 4 シャードに分けて実行する。詳細は[ルート README の「CI」](../../README.md#ci)。

ローカルでは、共通基盤の変更(表の「全件」の行。影響範囲を限定できない変更)でも全件は実行せず、`admin/` 全体と `infrastructure/` を実行して、全件は PR の CI(`ci-result`)で確かめる(`.claude/rules/e2e-testing.md` の方針)。全件をローカルで実行したいとき、範囲に迷うときは、ユーザーに確認する。

原則:

- 表に記載のない変更も、依存関係から実行範囲を判断する。表にないことを「E2E 不要」と解釈しない。
- 複数の条件に該当する場合は、該当する実行範囲の和集合とする。
- 優先順位: `*.test.ts` や Vitest 専用ファイルだけの変更は、他の行より優先して E2E 不要(`npm run test`)。
- E2E を不要または限定と判断したときは、その理由を作業記録(タスクで作業している場合)に残す。
- 迷ったら 1 段広い範囲(機能 → `admin/`)にする。`admin/` でも足りないと思うときは、全件を実行せず、ユーザーに確認する。

| 変更箇所                                                                                                                                                                                                                                                                                                                                        | 実行する E2E                                                                                                                                                                                                                                                                        |
| ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `src/admin/features/<機能>/**`                                                                                                                                                                                                                                                                                                                  | `tests/e2e/admin/<機能>/`。画面の見た目・構造・ダイアログを変える場合は `admin/cross-cutting/` も(`crossCutting.spec.ts` が全画面 × 全状態の横スクロールとフォーカスを確かめるため)。ジョブ詳細(J2)の登録結果のリンクを変えたら `admin/documents/documentsFromJobDetail.spec.ts` も |
| `src/admin/dialogs/**`                                                                                                                                                                                                                                                                                                                          | 使う機能: `admin/sources/`・`admin/jobs/` + `admin/cross-cutting/`(ダイアログのフォーカスと幅の見え方を確かめる)                                                                                                                                                                    |
| `src/admin/components/**`・`templates/**`・`composables/**`                                                                                                                                                                                                                                                                                     | 使っている機能のディレクトリ + `admin/cross-cutting/`。特定できなければ `admin/` 全体                                                                                                                                                                                               |
| `src/admin/shell/**`                                                                                                                                                                                                                                                                                                                            | `admin/shell/`・`admin/cross-cutting/`・`admin/smoke/`                                                                                                                                                                                                                              |
| `src/admin/router/**`                                                                                                                                                                                                                                                                                                                           | `admin/` 全体(URL と表示の同期・遷移・スクロールの検査が、各機能の spec にもあるため)                                                                                                                                                                                               |
| `src/admin/queries/**`                                                                                                                                                                                                                                                                                                                          | その query を使う機能。invalidation・polling・queryClient なら `admin/` 全体                                                                                                                                                                                                        |
| `src/admin/api/**`(client・errors・pathParams・responseShapes・index・`generated/`)、`openapi/` の生成物                                                                                                                                                                                                                                        | `admin/` 全体(`admin/api-client/` を含む)                                                                                                                                                                                                                                           |
| `src/admin/lib/**` など、この表にないディレクトリ                                                                                                                                                                                                                                                                                               | 影響する機能。特定できなければ `admin/` 全体                                                                                                                                                                                                                                        |
| `tests/e2e/admin/<機能>/` の spec・Helpers だけ                                                                                                                                                                                                                                                                                                 | その spec(Helpers なら機能ディレクトリ)                                                                                                                                                                                                                                             |
| `tests/e2e/infrastructure/**`                                                                                                                                                                                                                                                                                                                   | `infrastructure/`                                                                                                                                                                                                                                                                   |
| `tests/support/admin/blankPage.ts`                                                                                                                                                                                                                                                                                                              | `infrastructure/` と、それを使う spec(`admin/api-client/` など)                                                                                                                                                                                                                     |
| `tests/support/admin/screenCases.ts`                                                                                                                                                                                                                                                                                                            | `admin/cross-cutting/`(`crossCutting.spec.ts` だけが使う)                                                                                                                                                                                                                           |
| `tests/support/admin/fixtures/**`・`mockApi.ts`・`apiErrors.ts`                                                                                                                                                                                                                                                                                 | `admin/` 全体 + `infrastructure/`(fixtures は Vitest も)                                                                                                                                                                                                                            |
| `tests/support/admin/` のその他のヘルパー                                                                                                                                                                                                                                                                                                       | そのヘルパーを使う spec(特定できなければ機能ディレクトリ → `admin/` 全体)                                                                                                                                                                                                           |
| **全件**: `src/shared/**`・`src/main.ts`・`src/admin/app/**`・`tests/support/shared/` の E2E で使うファイル(`e2eTest.ts`・`unmockedApi.ts`・`e2eServer.ts`・`browser.ts`・`layout.ts`)・`playwright.config.ts`・`tests/e2e/globalSetup.ts`・`vite.config.ts`・`package.json`・`package-lock.json`(依存)                                         | ローカル: `admin/` 全体 + `infrastructure/`(全件は PR の CI で確かめる)                                                                                                                                                                                                             |
| Vitest だけの変更(`*.test.ts`、Vitest 用の support。`tests/support/shared/` の `queryTesting.ts`・`resizeObserverStub.ts`・`unmockedApi.test.ts` と、`tests/support/admin/` の `mount.ts`・`composableTesting.ts`・`fetchStub.ts`・`routeStubs.ts`・`viewStates.ts`・`sourceFormPages.ts` を含む。E2E から使われていないことは grep で確認する) | E2E は不要(`npm run test`)                                                                                                                                                                                                                                                          |

実行上の注意:

- 同時に実行するのは 1 本だけ(ポート 15173 固定・既存サーバーの再利用なし)。15173 が使用中なら、止めずに使用元を確かめる。
- E2E は Docker を使わない。結合テスト(`tests/integration/`。9200・8000・8001)とは別物で、他のコンテナは止めない。
- 範囲を決めたら、`--list` で選択された件数を確かめてから実行するとよい。

## 依存ルール

モジュール間の依存(層の向き、`@/` 別名の使用、Vuetify・Vue Query・`@mdi/js`・HTTP の使用場所など。R1〜R17)は、`eslint.config.js` の `no-restricted-imports` などで機械検査する。`npm run lint` が検査する。規則を変えたときに違反が止まらなくならないよう、違反サンプルのテストが `tests/support/dependencyRules.test.ts`(と `dependencyMatrix.test.ts`)にある。設計は `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-module-structure-v0.8.md` の 6 章。

### `tests/support/shared/` の依存の制限

`tests/support/shared/` は admin 固有のものに依存しない共通のテスト基盤なので、テストの規則(R2 と R3 の一部)に加えて、次を禁止する(設計は同じ 6 章の注記「`tests/support/shared/` の依存の制限」。R 番号は付けていない)。

- admin という名前のディレクトリへの相対 import(`../admin/mount`・`../../../src/admin/lib/viewState`・`../../e2e/admin/…` など)
- `@/admin`・`@/admin/**` の import。`import type` も禁止で、公開口 `@/admin/api` の型も使えない
- 上の 2 つを指す動的 `import()` と、型の位置の `import()`(`import('@/admin/api').JobStatus`・`typeof import('../admin/mount')`)
- 文字列 `/api/admin/v1`(文字列リテラルとテンプレートリテラル。モックのパス `**/api/admin/v1/**` も含む)

仕組み: `eslint.config.js` のゾーン `tests-support-shared`(`tests/support/shared/**/*.ts`。`*.test.ts` を含む)が、テストのゾーン `tests` の規則のオプションに上の禁止を足した 1 つのブロックで検査する(flat config では同じ規則を持つブロックが後のものに置き換わるため)。`tests` ゾーンは `tests/support/shared/**` を `ignores` で除く。メッセージは `依存ルール(tests/support/shared):` で始まる。`dependencyRules.test.ts` に、違反の行・テストの規則を引き継いでいることの行・許される行・ゾーンの所属の行がある。

例外:

- `e2eServer.ts` の base URL(`` `http://${E2E_HOST}/admin/` ``)は `/api/admin/v1` を含まないので、検査にかからない(設定・無効化コメントでの例外はない)
- `unmockedApi.test.ts` の URL のサンプルのうち `/api/admin/v1` を含む行は、行ごとに理由つきの `// eslint-disable-next-line no-restricted-syntax -- …` で許している(URL の判定に使うサンプルで、Admin API への依存ではない)。例外を足すときも、ファイル単位・ゾーン単位では除外せず、行ごとに理由を書く

検査の限界: 動的 `import()` は指定が文字列リテラルのときだけ検査する。admin を指す `vi.mock('<パス>')` などの文字列の引数(`/api/admin/v1` を含めば検査にかかる)、`import.meta.glob` のパターン、コメント、`.ts` 以外のファイルは対象外。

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
tests/e2e/             Playwright(globalSetup=dev サーバーの暖機は直下)
  admin/<機能>/        Admin View の機能ごとの spec(smoke・shell・dashboard・sources・jobs・documents・opensearch・cross-cutting・api-client)
  infrastructure/      E2E の基盤の確認(API モック・未モックの検出・タイムゾーン)
tests/support/         テストの共通部品(上記)
  admin/               Admin View 固有(マウント・モック・フィクスチャなど)
  shared/              アプリ固有でない共通基盤(E2E の `test`・未モックのガードなど)
  (直下)               Vitest の setup と、依存ルール・環境のテスト
nginx/                 web コンテナの Nginx 設定
```

設定ファイル: `vite.config.ts`(dev サーバーの転送と、Vitest の設定=`test`)・`eslint.config.js`・`playwright.config.ts`・`openapi-ts.config.ts`・`tsconfig*.json`・`Dockerfile`。

## 設計書

- `docs/v0.x/system-design/ui-admin/frontend/`: アーキテクチャ(`ui-admin-frontend-architecture-v0.6.md`)とモジュール構成(`ui-admin-frontend-module-structure-v0.8.md`)。版番号が最大のものが最新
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
