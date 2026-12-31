# web

Loreley の Web UI。Vue 3 + Vuetify 4 + Vite の 4 つの SPA を持つ。

| アプリ                                          | 配信するパス | ソースと Vite の設定                                 | 呼ぶ API                                                            |
| ----------------------------------------------- | ------------ | ---------------------------------------------------- | ------------------------------------------------------------------- |
| Admin View(管理者向けの管理画面)                | `/admin/`    | `src/admin/`(入口は `src/main.ts`)・`vite.config.ts` | Admin API(`/api/admin/v1/`)                                         |
| Search View(利用者向けの検索画面)               | `/search/`   | `src/search/`・`vite.search.config.ts`               | Search API(`/api/search/v1/`)と、Chat の状態(`/api/chat/v1/status`) |
| Chat View(質問に回答する画面)                   | `/chat/`     | `src/chat/`・`vite.chat.config.ts`                   | Chat API(`/api/chat/v1/`)と、Search API のデータソースの一覧        |
| account(ログイン・パスワード変更・API トークン) | `/account/`  | `src/account/`・`vite.account.config.ts`             | Auth API(`/api/auth/v1/`)                                           |

`web` コンテナは 4 つを配信し、`/` は `/search/` に 302 する(下の「[`web` コンテナ](#web-コンテナdocker-ビルド)」)。

`/admin/` はログインが要る。`/search/`・`/chat/` は、組み込みの利用者 `guest` が有効ならログインなしでも使える(利用者メニューは「未ログイン」とログインへの導線を出す)。全 View の利用者メニュー(`shared/ui/UserMenu.vue`)は `GET /api/auth/v1/me` を読み、API が 401・要変更の 403 を返したら、`/account/` へページごと移る(`shared/api/authRedirect.ts`)。Auth API は OpenAPI がないので、型と呼び出しは手書き(`shared/api/authApi.ts`・`account/api/`)。別のタブで利用者が替わったら、ログイン画面以外の各画面は読み直す(`shared/api/tabUser.ts`。認証の設計 11 章)。

Admin View の画面は 9 つ(ダッシュボード D1、データソース一覧 S1・詳細 S2・登録 S3・編集 S4、ジョブ一覧 J1・詳細 J2、文書確認 X1、OpenSearch 状態 O1。記号は `docs/v0.x/ui-design/admin-view-v0.1.md` の画面一覧による)と、SPA 内の 404。

クロールの途中再開は、データソースの「クロール起動」の「中断したクロールがあれば途中から再開する」(初期値はオフ)で指定し、結果はジョブ詳細の「再開」に出る。ジョブの「再実行」は最初から実行する。再開の条件と限界は [apps/crawler](../crawler/README.md#中断したクロールの再開)。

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
npm run dev:search      # Search View の開発サーバー: http://localhost:5174/search/(5173 と同時に起動できる。転送先は同じ)
npm run dev:chat        # Chat View の開発サーバー: http://localhost:5175/chat/(Chat API の転送先は別に指定する)
npm run dev:account     # ログインなどの画面の開発サーバー: http://localhost:5176/account/login
npm run build           # 型検査 → Admin の vite build(dist/。index.html は直下)→ Search(dist-search/)→ Chat(dist-chat/)→ account(dist-account/)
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

- Search View(`src/search/`)は Admin とは別のビルドで、設定は `vite.search.config.ts`(Vite の `root` は `src/search`、`base` は `/search/`、事前バンドルのキャッシュは `node_modules/.vite-search`)。Admin と共通の部分(プラグイン・`@` の別名・`/api` の転送)は `vite.shared.ts`。Vitest の設定は `vite.config.ts` の 1 つで、Search のテストも実行する。
- Chat View(`src/chat/`)も別のビルドで、設定は `vite.chat.config.ts`(`root` は `src/chat`、`base` は `/chat/`、キャッシュは `node_modules/.vite-chat`)。画面は 1 つで、vue-router と Vue Query を使わない。
- 開発サーバーの URL は末尾スラッシュ付きの `/admin/`・`/search/`・`/chat/`。`/admin`(スラッシュなし)は dev では 404 になる。Vite の既定で `localhost` だけを待ち受ける(環境によっては `127.0.0.1` で接続できない。`http://localhost:5173/admin/` を使う)。
- `sass` は Vuetify の SASS 設定(`src/shared/theme/settings.scss`)に必要なため dependencies に入れている。

### 品質ゲートの実行順

変更後は次の順で通す(短時間で終わるものを先に、E2E を最後に置く)。`build` は `typecheck` を含む。最後は全件ではなく**変更範囲に応じた E2E**(下の「E2E の実行範囲」)。全件(`npm run test:e2e`)は約 18 分(過去の計測)かかる。全件の E2E は CI が担う(Web を変更した PR、定期実行、手動実行。[ルート README の「CI」](../../README.md#ci))ので、ローカルでは通常行わない。

前提: `uv`(`gen:api:check` が `apps/api` の Python 環境で OpenAPI を書き出す)/ `npx playwright install chromium`(E2E の初回。下の「テスト」)/ ポート 15173・15174・15175・15176 が空いていること(E2E は Admin・Search・Chat・account の専用ポート固定で、どれかが使用中だと起動に失敗する)。

```sh
npm run gen:api:check && npm run typecheck && npm run lint && npm run format:check \
  && npm run build && npm run test
npx playwright test tests/e2e/admin/jobs/    # 変更範囲に応じた E2E(例。対応は「E2E の実行範囲」)
```

## API クライアントの生成

`src/admin/api/generated/` と `src/search/api/generated/`(型・SDK・Query)は生成物で、**手で編集しない**。Admin API・Search API の変更に追従するときは `npm run gen:api` を実行し、差分をコミットする。2 段で動く(`scripts/gen-api.sh`)。

1. `apps/api` の Python 環境(`uv run --locked`)で `openapi/admin-v1.json` と `openapi/search-v1.json` を書き出す(`loreley_api.admin.openapi_export`・`loreley_api.search.openapi_export`)
2. `@hey-api/openapi-ts`(`openapi-ts.config.ts`。Admin と Search の 2 要素の配列)で `src/admin/api/generated/` と `src/search/api/generated/` を生成する

`gen:api:check`(`scripts/gen-api-check.sh`)は、一時ディレクトリへ同じ手順で再生成し、`openapi/`・`src/admin/api/generated/`・`src/search/api/generated/` を作業ツリーと比べる。差(内容の違い・追加・欠落)があれば非 0 で終わる。作業ツリーも `uv.lock` も変更しない。どちらも **`uv` が必要**。Docker ビルドでは実行しない(生成物はコミット済み)。

## テスト

- **Vitest**(`npm run test`): jsdom 環境、タイムゾーンは `Asia/Tokyo`。`src/**/*.test.ts` と `tests/support/**/*.test.ts` が対象。単体・コンポーネント・契約(コミット済みの OpenAPI と手書きの応答の型の表の整合)のテスト。絞り込みは `npm run test -- src/admin/router`、`npm run test -- -t "テスト名の一部"`。
- **Playwright**(`npm run test:e2e`): `tests/e2e/` は**モック E2E**。実バックエンドに接続するスモークテスト(`tests/real-backend/`)は設定が別で、`npm run test:e2e` には含まれない(下の「[実バックエンドのスモークテスト](#実バックエンドのスモークテスト)」)。Chromium のみ。**API はすべてモック**(`tests/support/admin/mockApi.ts`・`tests/support/search/mockApi.ts`・`tests/support/chat/mockApi.ts`・`tests/support/account/mockApi.ts`)し、モックしていない `/api/` への要求は失敗として報告する。dev サーバーを 4 つ、E2E 専用ポートで自動起動する。Admin は 15173(`npm run dev`。`/admin/`)、Search は 15174(`npm run dev:search`。`/search/`)、Chat は 15175(`npm run dev:chat`。`/chat/`)、account は 15176(`npm run dev:account`。`/account/`)(`playwright.config.ts` の配列の `webServer`・`tests/support/shared/e2eServer.ts`。手動確認用の 5173〜5176 のサーバーは再利用しない。`/api` と `/api/chat` の転送先も届かない値にしてある)。`webServer` はトップレベルだけの設定なので、1 つのアプリの E2E だけ(パスや `--project` で絞った実行)でも 4 つとも起動し、`globalSetup.ts` が全部を温める(起動の時間と失敗する箇所が増える)。全件(`npm run test:e2e`)は約 18 分(過去の計測)かかる。通常は変更範囲だけを実行する(下の「E2E の実行範囲」)。CI(`CI` 環境変数あり)のときだけ、`playwright.config.ts` が `retries: 2`(リトライで成功したテストは flaky として集計)と blob reporter を使う。ローカルは、失敗を隠さないよう、リトライなし・`list` reporter。利用者メニューが読む `GET /api/auth/v1/me` は、`tests/support/shared/e2eTest.ts` が全テストに「管理者でログイン済み」を返す(変えるテストは、後から `page.route` を登録する)。

spec の置き場(`tests/e2e/`。`globalSetup.ts` は直下で、4 つの dev サーバーの暖機):

| ディレクトリ      | 内容                                                                                                                                                                                                                                                                                                                                         | tests(2026-12-12 時点の目安。正確な件数は `--list` で確認する) |
| ----------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------- |
| `admin/<機能>/`   | Admin View の画面・機能ごとの spec。機能は `smoke`・`shell`・`dashboard`・`sources`・`jobs`・`documents`・`opensearch`・`users`・`cross-cutting`・`api-client`                                                                                                                                                                               | 715(33 files)                                                  |
| `infrastructure/` | E2E の基盤そのものの確認(API モックの動作、未モックの `/api/` の検出、タイムゾーン)。Admin API のモックの確認を含み、`tests/support/admin/`(`blankPage.ts`・`apiErrors.ts`・`mockApi.ts`・`fixtures/`)を使う                                                                                                                                 | 14(2 files)                                                    |
| `search/`         | Search View の spec。プロジェクト `search-chromium`(`baseURL` は `http://localhost:15174/search/`)で実行する。Admin のプロジェクト `chromium` は `testIgnore` で `search/`・`chat/`・`account/` を除く。入口と未知のパス・検索フォームと画面の形・データソースの絞り込み・結果の表示と状態・本文プレビュー・幅ごとの配置・Chat View への導線 | 89(7 files)                                                    |
| `chat/`           | Chat View の spec。プロジェクト `chat-chromium`(`baseURL` は `http://localhost:15175/chat/`)で実行する。質問から出典まで・追加の質問・中止・画面の各状態・送り先の変更・外部への要求が 0 件・幅ごとの配置・スクロール・データソースの絞り込み                                                                                                | 44(4 files。2026-12-28 時点)                                   |
| `account/`        | `/account/` の画面の spec。プロジェクト `account-chromium`(`baseURL` は `http://localhost:15176/account/`)で実行する。ログインと戻り先・パスワード変更・API トークン・幅ごとの配置                                                                                                                                                           | 15(3 files。2026-12-29 時点)                                   |

`jobs`(139)・`sources`(116)・`documents`(76)は、describe 単位で複数の spec に分けてある(`jobsList.spec.ts`・`jobDetailPolling.spec.ts` など)。分割した機能で複数の spec が使うヘルパーは `<機能>Helpers.ts`(`jobsHelpers.ts` など。`*.spec.ts` ではないのでテスト対象にならない)に置く。

絞り込みは Playwright 標準のパス指定と `-g` だけで行う(機能単位の projects や専用の npm script は追加していない。`playwright.config.ts` の project はアプリごとの `chromium`(Admin。`admin/`・`infrastructure/`)・`search-chromium`(Search。`search/`)・`chat-chromium`(Chat。`chat/`)・`account-chromium`(account。`account/`)の 4 つ)。すべて `apps/web` で実行する。実行前に件数だけ確かめるときは、同じ引数に `--list` を付ける。

```sh
npx playwright install chromium                                  # 初回だけ。ブラウザが未導入のとき
npm run test:e2e                                                 # 全件(約 18 分。通常は使わない)
npx playwright test tests/e2e/admin/                             # アプリ単位(Admin View 全体)
npx playwright test tests/e2e/search/                            # アプリ単位(Search View 全体。--project search-chromium と同じ範囲)
npx playwright test tests/e2e/chat/                              # アプリ単位(Chat View 全体。--project chat-chromium と同じ範囲)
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
- `search/`: Search View 固有。`@/search/**` の型・実装や、Search API(`/api/search/v1`)に依存するもの(マウント・E2E の API モック・フィクスチャ)。`admin/`・`chat/` とは互いに import しない(SR-6。`npm run lint` が検査する)
- `chat/`: Chat View 固有(Chat API とデータソースの一覧の応答のサンプル・`fetch` の代役・E2E の API モック)。`@/chat/**` や Chat API(`/api/chat/v1`)に依存するもの。`admin/`・`search/` とは互いに import しない
- `shared/`: アプリ固有の実装・型・フィクスチャに依存しない、共通利用を想定したテスト基盤。`e2eTest.ts`・`unmockedApi.ts`(`test` の拡張と、未モックの `/api/` を失敗にするガード。実環境への誤接続を防ぐ要)、`e2eServer.ts`、`browser.ts`、`layout.ts`、`queryTesting.ts`、`resizeObserverStub.ts`、`openApiContract.ts`(応答の形の表と OpenAPI の突き合わせ。契約テスト用)、`mountWithVuetify.ts`・`sourceOptions.ts`(`shared/ui` の部品のテストのマウントと、データソースの一覧の項目)。現時点の実行環境に固有の設定値(`e2eServer.ts` の `/admin/`・`/search/`・`/chat/` を含む base URL、`unmockedApi.test.ts` の URL のサンプル)は許容する。アプリを追加するときに必要な汎用化はそのとき行う。どのアプリにも依存しないことは `npm run lint` が検査する(下の「依存ルール」)
- 直下: Vitest の基盤とルールの検査。`setup.ts`(Vitest の共通設定)、`dependencyRules.test.ts`・`dependencyMatrix.test.ts`・`eslintInstance.ts`(依存ルールの検査)、`environment.test.ts`

新しい部品は、`admin/` の型・実装・API パスに依存するなら `admin/`、Search のものに依存するなら `search/`、Chat のものに依存するなら `chat/`、どれにも依存しないなら `shared/` に置く。`fetchStub.ts` は `apiErrors.ts` の型を使うため `admin/` にある。

## E2E の実行範囲

E2E は全件で約 18 分かかる。通常の作業では、変更箇所に対応する範囲だけを実行する。全件の実行は CI(GitHub Actions)が担う。Web を変更した PR(`apps/web/**`。`.md` と `tests/real-backend/` だけの変更を除く。`.github/**` など、影響範囲を限定できない変更も全件になる)、定期実行(毎日 2:15 JST)、手動実行で、全件を 4 シャードに分けて実行する。詳細は[ルート README の「CI」](../../README.md#ci)。

ローカルでは全件を実行しない(`.claude/rules/e2e-testing.md` の方針)。共通基盤の変更は、影響する経路の代表的な spec に絞り、広い回帰は PR の CI に任せる。`apps/web/**` の `.md` と `tests/real-backend/` 以外を変えた PR では、CI が E2E の全件を選ぶ。PR では `ci-result` の成功を確かめる。E2E の対象の PR では `e2e` ジョブが実行されたことも確かめ、対象外の PR(`.md` や `tests/real-backend/` だけの変更など)では `e2e` の skip が正常。CI が失敗したら、失敗した spec をローカルで実行して直す。

表の「代表」は次の spec を指す。

| アプリ  | 代表                                             |
| ------- | ------------------------------------------------ |
| Admin   | `admin/smoke/`・`admin/shell/`                   |
| Search  | `search/smoke.spec.ts`・`search/results.spec.ts` |
| Chat    | `chat/chat.spec.ts`                              |
| account | `account/login.spec.ts`                          |

原則:

- 表に記載のない変更も、依存関係から実行範囲を判断する。表にないことを「E2E 不要」と解釈しない。
- 複数の条件に該当する場合は、該当する実行範囲の和集合とする。
- 優先順位: `*.test.ts` や Vitest 専用ファイルだけの変更は、他の行より優先して E2E 不要(`npm run test`)。
- E2E を不要または限定と判断したときは、その理由を作業記録(タスクで作業している場合)に残す。
- 迷ったら 1 段広い範囲(機能 → `admin/`、代表 → そのアプリ全体)にする。それでも足りないと思う分は、PR の CI で確かめる。

| 変更箇所                                                                                                                                                                                                                                                                                                                                                                                                                                | 実行する E2E                                                                                                                                                                                                                                                                        |
| --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `src/admin/features/<機能>/**`                                                                                                                                                                                                                                                                                                                                                                                                          | `tests/e2e/admin/<機能>/`。画面の見た目・構造・ダイアログを変える場合は `admin/cross-cutting/` も(`crossCutting.spec.ts` が全画面 × 全状態の横スクロールとフォーカスを確かめるため)。ジョブ詳細(J2)の登録結果のリンクを変えたら `admin/documents/documentsFromJobDetail.spec.ts` も |
| `src/admin/dialogs/**`                                                                                                                                                                                                                                                                                                                                                                                                                  | 使う機能: `admin/sources/`・`admin/jobs/` + `admin/cross-cutting/`(ダイアログのフォーカスと幅の見え方を確かめる)                                                                                                                                                                    |
| `src/admin/components/**`・`templates/**`・`composables/**`                                                                                                                                                                                                                                                                                                                                                                             | 使っている機能のディレクトリ + `admin/cross-cutting/`。特定できなければ `admin/` 全体                                                                                                                                                                                               |
| `src/admin/shell/**`                                                                                                                                                                                                                                                                                                                                                                                                                    | `admin/shell/`・`admin/cross-cutting/`・`admin/smoke/`                                                                                                                                                                                                                              |
| `src/admin/router/**`                                                                                                                                                                                                                                                                                                                                                                                                                   | `admin/` 全体(URL と表示の同期・遷移・スクロールの検査が、各機能の spec にもあるため)                                                                                                                                                                                               |
| `src/admin/queries/**`                                                                                                                                                                                                                                                                                                                                                                                                                  | その query を使う機能。invalidation・polling・queryClient なら `admin/` 全体                                                                                                                                                                                                        |
| `src/admin/api/**`(client・errors・pathParams・responseShapes・index・`generated/`)、`openapi/admin-v1.json`                                                                                                                                                                                                                                                                                                                            | `admin/` 全体(`admin/api-client/` を含む)                                                                                                                                                                                                                                           |
| `src/admin/lib/**` など、この表にないディレクトリ                                                                                                                                                                                                                                                                                                                                                                                       | 影響する機能。特定できなければ `admin/` 全体                                                                                                                                                                                                                                        |
| `tests/e2e/admin/<機能>/` の spec・Helpers だけ                                                                                                                                                                                                                                                                                                                                                                                         | その spec(Helpers なら機能ディレクトリ)                                                                                                                                                                                                                                             |
| `tests/e2e/infrastructure/**`                                                                                                                                                                                                                                                                                                                                                                                                           | `infrastructure/`                                                                                                                                                                                                                                                                   |
| `tests/e2e/search/**`(spec)                                                                                                                                                                                                                                                                                                                                                                                                             | その spec(`search/` の下の複数の spec が使うヘルパーなら `search/`)                                                                                                                                                                                                                 |
| `tests/real-backend/**`(実バックエンドのスモークテスト)                                                                                                                                                                                                                                                                                                                                                                                 | モック E2E は不要。リポジトリのルートで `scripts/run-admin-real-backend-test.sh` を実行する(下の「実バックエンドのスモークテスト」)                                                                                                                                                 |
| `tests/support/admin/blankPage.ts`                                                                                                                                                                                                                                                                                                                                                                                                      | `infrastructure/` と、それを使う spec(`admin/api-client/` など)                                                                                                                                                                                                                     |
| `tests/support/admin/screenCases.ts`                                                                                                                                                                                                                                                                                                                                                                                                    | `admin/cross-cutting/`(`crossCutting.spec.ts` だけが使う)                                                                                                                                                                                                                           |
| `tests/support/admin/fixtures/**`・`mockApi.ts`・`apiErrors.ts`                                                                                                                                                                                                                                                                                                                                                                         | `admin/` 全体 + `infrastructure/`(fixtures は Vitest も)                                                                                                                                                                                                                            |
| `tests/support/admin/` のその他のヘルパー                                                                                                                                                                                                                                                                                                                                                                                               | そのヘルパーを使う spec(特定できなければ機能ディレクトリ → `admin/` 全体)                                                                                                                                                                                                           |
| `src/search/**`(`api/generated/` を含む)・`openapi/search-v1.json`・`vite.search.config.ts`                                                                                                                                                                                                                                                                                                                                             | `search/`                                                                                                                                                                                                                                                                           |
| `tests/support/search/` の E2E で使うファイル                                                                                                                                                                                                                                                                                                                                                                                           | `search/`                                                                                                                                                                                                                                                                           |
| `src/chat/**`・`vite.chat.config.ts`                                                                                                                                                                                                                                                                                                                                                                                                    | `chat/`                                                                                                                                                                                                                                                                             |
| `tests/e2e/chat/**`(spec)、`tests/support/chat/` の E2E で使うファイル                                                                                                                                                                                                                                                                                                                                                                  | `chat/`(spec だけならその spec)                                                                                                                                                                                                                                                     |
| `src/account/**`・`vite.account.config.ts`・`tests/e2e/account/**`・`tests/support/account/`                                                                                                                                                                                                                                                                                                                                            | `account/`(spec だけならその spec)                                                                                                                                                                                                                                                  |
| `src/shared/ui/**`・`assets/**`                                                                                                                                                                                                                                                                                                                                                                                                         | 使っているアプリを import で調べ、各アプリでその部品を画面に出す spec(特定できなければ代表)。見た目・配置・フォーカスを変える場合は、使っているアプリに応じて `admin/cross-cutting/`・`search/layout.spec.ts`・`chat/layout.spec.ts`・`account/` も                                 |
| `src/shared/theme/**`                                                                                                                                                                                                                                                                                                                                                                                                                   | `admin/shell/`・`search/smoke.spec.ts`・`admin/cross-cutting/`・`search/layout.spec.ts`・`chat/layout.spec.ts`・`account/`                                                                                                                                                          |
| `src/shared/api/` の認証・利用者の切り替えに関わるもの(`authApi.ts`・`authRedirect.ts`・`currentUser.ts`・`tabUser.ts`・`entranceFailure.ts`)と `src/shared/lib/pageNavigation.ts`・`src/shared/ui/UserMenu.vue`                                                                                                                                                                                                                        | 認証の経路を省かない: `account/`、`search/` と `chat/` の `guest.spec.ts`・`userMenu.spec.ts`・`userSwitch.spec.ts`、`admin/shell/`・`admin/users/`・`admin/api-client/`                                                                                                            |
| `src/shared/api/**`(上の行以外)・`src/shared/lib/**`                                                                                                                                                                                                                                                                                                                                                                                    | 使っているアプリで、その処理を通る spec(特定できなければ代表)                                                                                                                                                                                                                       |
| `src/main.ts`・`src/admin/app/**`                                                                                                                                                                                                                                                                                                                                                                                                       | Admin の代表 + `admin/cross-cutting/`(`setupRouter.ts` は `admin/` 全体)                                                                                                                                                                                                            |
| `tests/support/shared/` の E2E で使うファイル(`e2eTest.ts`・`unmockedApi.ts`・`e2eServer.ts`・`browser.ts`・`layout.ts`)・`playwright.config.ts`・`tests/e2e/globalSetup.ts`・`vite.config.ts`・`vite.shared.ts`(4 つのアプリのビルド・dev サーバーの共通部分)・`package.json`・`package-lock.json`(依存)                                                                                                                               | 4 アプリの代表 + `infrastructure/`。`tests/support/shared/pageRestore.ts` はそれを import する spec。画面の描画に関わる依存(Vue・Vuetify など)の更新は、`src/shared/theme/**` の行の spec も                                                                                        |
| Vitest だけの変更(`*.test.ts`、Vitest 用の support。`tests/support/shared/` の `queryTesting.ts`・`resizeObserverStub.ts`・`openApiContract.ts`・`mountWithVuetify.ts`・`sourceOptions.ts`・`unmockedApi.test.ts` と、`tests/support/admin/` の `mount.ts`・`composableTesting.ts`・`fetchStub.ts`・`routeStubs.ts`・`viewStates.ts`・`sourceFormPages.ts`・`sourceFormValues.ts` を含む。E2E から使われていないことは grep で確認する) | E2E は不要(`npm run test`)                                                                                                                                                                                                                                                          |

実行上の注意:

- 同時に実行するのは 1 本だけ(ポート 15173(Admin)・15174(Search)・15175(Chat)・15176(account)固定・既存サーバーの再利用なし)。どれかが使用中なら、止めずに使用元を確かめる。
- E2E は Docker を使わない。結合テスト(`tests/integration/`。9203・8000・8001)とは別物で、他のコンテナは止めない。
- 範囲を決めたら、`--list` で選択された件数を確かめてから実行するとよい。

## 実バックエンドのスモークテスト

`tests/real-backend/` は、compose で起動した実際のスタック(`web`(Nginx)→ `api` → `crawler` / `indexer` → OpenSearch、Chat は `web` → `chat` → `mcp` → `api`、Chat View のデータソースの一覧は `web` → `api`)に Chromium から接続して、ログインと閲覧権限、Admin View の主要な画面、Chat View が実データで動くことを確かめるスモークテスト(15 件。ログインの準備が 1 件、Admin View が 12 件、Chat View が 2 件)。Chat の LLM はスタブ(`tests/integration/llm-stub`)で、実際の LLM は呼ばない。

- モック E2E(`tests/e2e/`)との違い: モック E2E は API をモックし、dev サーバー上で画面の振る舞いを網羅的に確かめる。スモークは、ビルドした `web` と実 API をつないだときに主要な流れが動くことだけを確かめる
- API の結合テスト(`tests/integration/api/`)との違い: 結合テストは pytest で API を直接呼び、ブラウザ・Nginx・画面を通らない

設定(`tests/real-backend/playwright.config.ts`)・fixture・出力先はモック E2E と分けてあり、`npm run test:e2e` と CI の E2E の 4 シャードには含まれない。CI ではジョブ `admin-real-backend` が実行する([ルート README の「CI」](../../README.md#ci))。

### 前提

- Docker(compose v2)が動いていること。Linux では `vm.max_map_count` を 262144 以上にする(低いとスクリプトが警告する)
- `apps/web` で `npm ci` と `npx playwright install chromium` を済ませていること(スクリプトが、ロックを取る前に `npx` と Playwright があるかを確かめる)
- ポート 9203・8000・8001・8080・8090・8003・8005 が空いていること(下の「ポートと排他」)

### 実行

リポジトリのルートで実行する。スクリプトが、スタックの起動(`up -d --build`)、healthy になるまでの待機、Playwright、後始末(`down -v` と `tests/integration/admin-real-backend/data/` の削除)までを行う。

```sh
scripts/run-admin-real-backend-test.sh                     # 全件(15 件)
scripts/run-admin-real-backend-test.sh documents           # spec のファイル名で絞る(apps/web からの相対パスか、その一部)
scripts/run-admin-real-backend-test.sh dashboard sources   # 複数の spec
scripts/run-admin-real-backend-test.sh -g "題名の一部"      # 題名で絞る
scripts/run-admin-real-backend-test.sh --keep              # 終了後もスタックと data/ を残す(失敗後の調査用)
scripts/run-admin-real-backend-test.sh --help              # 使い方・終了コード・環境変数
```

- `--keep` と `-h`/`--help` 以外の引数は、そのまま Playwright に渡る(`apps/web` をカレントにして `npx playwright test -c tests/real-backend/playwright.config.ts` を実行する)。絞り込みでも、スタックの起動と後始末は毎回行う
- 実行条件を変える引数は使えない。`-c`/`--config`(専用設定で動く前提)、`-j`/`--workers`・`--fully-parallel`(実スタックのデータを共有するため直列実行が前提)、`--pass-with-no-tests`(1 件以上実行されたことが成功の条件)は、`-j2`・`--workers=4` のような形も含めて、ロックを取る前・スタックを起動する前に終了コード 1 で止まる
- `--keep` は、失敗後にコンテナやログを調べるためのもの。残したスタックに Playwright を直接実行することはできない(下の「誤接続ガード」)。再実行はスクリプトから行う。その前に、終了時に表示される後始末のコマンド(`docker compose -p loreley-it ... down -v --remove-orphans && rm -rf '<data/>'`)で消す(残っていると、次の実行は事前確認で中止する)
- 終了コード: 0 全成功 / 1 テストの失敗、または引数・事前確認・ロックの失敗(後者は標準エラー出力に理由が出る)/ 10 スタックの起動失敗 / 11 テストは成功したが後始末に失敗 / 130・143 中断
- `LORELEY_IT_WAIT_TIMEOUT_SECS`(起動後の待機の上限。既定 300 秒)と `deploy/compose/.env.example` の変数はそのまま効く。ただし、ホスト側ポート 7 つ・索引名 4 つ・`LORELEY_CRON_TIMEZONE=Asia/Tokyo` はスクリプトが固定する
- 所要時間の目安(ローカルの計測): イメージのビルド後は 1 回約 2 分(うち Playwright 約 30 秒)。初回のイメージのビルドを含むと約 3.5 分

### ログインの準備

プロジェクト `setup`(`tests/real-backend/auth.setup.ts`)が、テストの前に 1 回、初期管理者 `admin`/`admin` でログインして初回のパスワード変更を済ませ、セッションの Cookie(`storageState`)を `test-results/real-backend/.auth/` に保存する。全テストと、準備用の Admin API の呼び出し(`Origin` も付ける)がこれを使う。絞り込みの引数を付けても実行される。初期パスワードと公開 Origin は、スクリプトが空に固定する。

### ポートと排他

- ホスト側ポート 9203・8000・8001・8080・8090・8003(mcp)・8005(LLM のスタブ)は固定。どれかが使用中なら、スクリプトは何も止めずに終了コード 1 で中止し、使用元(Docker コンテナ・`lsof` の結果)を表示する。止めてよいかは利用者が判断する。**他のコンテナは止めない**。開発用の compose スタック(`deploy/compose`)が動いていると、9203・8000・8090・8003 が使用中になる
- プロジェクト名 `loreley-it` と排他ロック `${TMPDIR:-/tmp}/loreley-it.lock` は、結合テスト(`scripts/run-{indexer,crawler,api,mcp,chat}-integration-test.sh`)と共通。同時には実行できない。後から起動した側は、何も消さずに終了コード 1 で中止し、ロックの保持者を表示する。残ったロックの扱いは、[API の結合テストの README](../../tests/integration/api/README.md) の「結合テスト同士は同時に実行できない(排他ロック)」と同じ
- 前回の `loreley-it` のコンテナ・ボリュームや、空でない `tests/integration/admin-real-backend/data/` が残っているときも、何も消さずに中止する(終了時の `down -v` と `rm -rf` で利用者のデータを消さないため)

### 誤接続ガード(スクリプト経由でしか実行できない理由)

テストはデータソースの登録やクロールを行う。同じ 8090 で動く開発用のスタックや、`--keep` で残したスタックに誤って向けると、そのデータを書き換えてしまう。環境変数が残っているだけでは防げないので、Playwright の設定は読み込み時に次をすべて確かめ、1 つでも満たさなければ何も実行せずにエラーで止まる(`--list` も同じ)。実装は `tests/real-backend/support/environment.ts`。

- スクリプトが付ける環境変数 `LORELEY_REAL_BACKEND_BASE_URL`・`LORELEY_REAL_BACKEND_DOCUMENTS_DIR`・`LORELEY_REAL_BACKEND_CRON_TIMEZONE`・`LORELEY_REAL_BACKEND_RUNNER_PID` がそろっている
- 接続先が `http://127.0.0.1:8090` で、文書の置き場所の実パスが `tests/integration/admin-real-backend/data`
- 排他ロックの保持者が、`LORELEY_REAL_BACKEND_RUNNER_PID` の PID の `run-admin-real-backend-test`(結合テストの実行中も通らない)で、その PID のプロセスが存在する(強制終了で残ったロックでは通らない。PID の再利用までは防がない)

そのため、`npx playwright test -c tests/real-backend/playwright.config.ts` を直接実行しても止まる。

### 出力と trace の見方

| 出力                         | 場所                                                                                                                                 |
| ---------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ |
| Playwright の出力            | 標準出力と `tests/integration/admin-real-backend/results/pytest-YYYYMMDD-HHMMSS.log`(名前の「pytest」は結合テストとの共通処理の名残) |
| 失敗した試行の trace         | `apps/web/test-results/real-backend/`(`trace: 'retain-on-failure'`)                                                                  |
| HTML レポート                | `apps/web/playwright-report/real-backend/`(成否によらず作る)                                                                         |
| スタックの状態(失敗したとき) | 後始末の前に、`docker compose ps -a` と各サービスのログの末尾 100 行を標準出力に出す                                                 |

いずれも gitignore 済み。trace と HTML レポートは次の実行で置き換わる。モック E2E(`npm run test:e2e`)を実行すると、その出力先 `test-results/` ごと消えるので、`test-results/real-backend/` の trace も消える。`apps/web` で次のように開く。

```sh
npx playwright show-report playwright-report/real-backend   # HTML レポート。テストの詳細から trace を開ける
npx playwright show-trace test-results/real-backend/<テストのディレクトリ>/trace.zip   # trace を直接開く
```

CI では、同じものが成果物 `admin-real-backend-logs` に入る([ルート README の「CI」](../../README.md#ci)の「失敗したときの調査」)。

### テストの方針と対象外

- **データを注入しない**: OpenSearch に直接書き込まない。準備と期待値の取得は、Auth API(ログインの準備)・Admin API(`web` 経由の `/api/admin/v1/`)・Search API(反映の確認)と画面の操作だけで行う
- 注入しないと作れない状態は対象外: ロックの解放、本文の上限、要約未生成の実データ(実データでは要約未生成の文書を作れないので、文書の確認の要約未生成タブは 0 件の表示だけを確かめる)
- テストごとに一意な `source_id`(`rb-<用途>-<時刻>-<乱数>`)と、`data/<source_id>/` の文書を使う。リトライしても衝突しない
- 組み込みの `guest` は、有効・全データソースで始まる。`guest` の状態に依存する spec は、`guest` フィクスチャで指定する(テストの後で元の設定に戻る)。未ログインでログイン画面に移ることを確かめるときは、無効にする
- `workers: 1`(Crawler の Job Runner は直列で、テストはスタックを共有するため)。CI でだけ `retries: 2`。固定の sleep は使わず、上限つきの待ちで反映を待つ
- テスト 4・5・8・9・11・12 は、準備のクロール(worker スコープの fixture `crawledSource`)の結果を共有する
- すべてのテストで、ページの未捕捉の例外(`pageerror`)が 0 件であることを確かめる

### スキップ・抽出失敗・原本サイズ超過を作る仕組み

準備のクロールの文書は、fixture が `data/<source_id>/` に作る(コミットしない)。

- スキップ: 権限 000 のファイル(`locked.md`)。uid 10001 で動く Crawler が読めず、取得段階のスキップ(`fetch_permission_denied`)になる。macOS の Docker Desktop(ファイル共有は gRPC FUSE)と Linux(CI の GitHub Actions)の両方で、コンテナ内で読めないことを確認済み
- 抽出失敗: 中身が PDF でない `broken.pdf`(登録はされる)
- 原本サイズ超過: 70,000 バイトの `big.txt`。スモーク専用の compose の上書き設定(`tests/integration/admin-real-backend/compose.test.yaml`)で、原本の上限を 64 KiB にしている

### テスト一覧

`tests/real-backend/admin/` の spec 1 つに 1 件(`sources.spec.ts` だけ 3 件)と、`tests/real-backend/chat/chat.spec.ts` の 2 件(プロジェクト `chat-chromium`)。ほかに、上の「ログインの準備」の 1 件がある。

| #   | spec                 | 確かめること                                                                                                                                                                        |
| --- | -------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | `dashboard.spec.ts`  | D1 で、必須の 5 コンポーネントが正常、任意の 3 つが未設定                                                                                                                           |
| 2   | `sources.spec.ts`    | S3 で登録し、S4 で説明と cron を編集した値が S2・S1 に出る。Web サイトの 7 項目が S4 に復元される。Crawler が拒否した URL の行に文言が出る                                          |
| 3   | `crawl.spec.ts`      | S2 からクロールを起動し、J2 で「成功」になる。S2 の直近のジョブも成功になる                                                                                                         |
| 4   | `jobDetail.spec.ts`  | 準備のクロールの J2 に、状態「成功」・日時と、EP-10 と一致する登録結果が出る                                                                                                        |
| 5   | `documents.spec.ts`  | X1 に、スキップ・抽出失敗・原本サイズ超過の実データの行と、要約未生成の 0 件が出る                                                                                                  |
| 6   | `opensearch.spec.ts` | O1 にクラスタ状態と Store 層の索引が出て、リクエスト送信で `GET /_cluster/health` の応答が出る                                                                                      |
| 7   | `apiErrors.spec.ts`  | 実 API の 404・409・400 が、それぞれの画面の表示になる                                                                                                                              |
| 8   | `timezone.spec.ts`   | ブラウザ(America/New_York)と cron(Asia/Tokyo)のタイムゾーンが違っても、日時はブラウザの時刻で出る                                                                                   |
| 9   | `chat.spec.ts`       | Chat View の応答に CSP が付き、データソースを選んで質問すると選んだ範囲の出典が出るまで CSP の違反が 0 件。入力欄の自動の高さが CSP の下で動く。差し込んだ外部の画像は CSP で止まる |
| 10  | `chat.spec.ts`       | Search View の導線(「チャットで質問」)から Chat View を開ける                                                                                                                       |
| 11  | `userAccess.spec.ts` | 管理者が画面で利用者を作り、その利用者が初回のパスワード変更の後、許可されたデータソースの文書だけを検索でき、`/admin/` は 403 になる                                               |
| 12  | `userGuest.spec.ts`  | 未ログインで検索でき、管理者が画面で `guest` の範囲を限定すると対象外が見えなくなり、無効にするとログイン画面になる                                                                 |

## 依存ルール

モジュール間の依存(層の向き、`@/` 別名の使用、Vuetify・Vue Query・`@mdi/js`・HTTP の使用場所など。R1〜R17)は、`eslint.config.js` の `no-restricted-imports` などで機械検査する。`npm run lint` が検査する。規則を変えたときに違反が止まらなくならないよう、違反サンプルのテストが `tests/support/dependencyRules.test.ts`(と `dependencyMatrix.test.ts`)にある。設計は `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-module-structure-v0.9.md` の 6 章。

Search View(`src/search/`・`tests/support/search/`)には、`admin/` と `search/` が互いに import しないこと(SR-1)をはじめとする SR-1〜10 が掛かる。`eslint.config.js` のゾーン(`search-*`・`tests-src-admin`・`tests-src-search`・`tests-support-admin`・`tests-support-search`)で検査し、規則ごとの拒否と許可のサンプルを `tests/support/dependencyRules.test.ts` に置く。テストにも掛かるもの(SR-1 の `src/admin|search` 内のテスト、SR-2 の `search/api` の内部への import(`src/admin|search` のテストの `../api/…` による相対パスも止める。Admin の R2 も同じ)、SR-6 の `tests/support/admin|search` の隔離)を含む。`tests/support/shared/` は Admin にも Search にも依存しない。設計は `docs/v0.x/system-design/ui-search/frontend/ui-search-frontend-v0.1.md` の 13 章(差分版 v0.2 の 11 章もあわせて読む)。

Chat View(`src/chat/`・`tests/support/chat/`)には CR-1〜6 が掛かる(`admin/`・`search/`・`chat/` は互いに import しない、`chat/api` は公開口から、層の向き、`markdown-it`・`eventsource-parser`・`/api/chat/v1` を書ける場所)。データソースの一覧を読むため、`chat/api` には `/api/search/v1` も書ける。ゾーンは `chat-*`・`tests-src-chat`・`tests-support-chat`。設計は `docs/v0.x/system-design/ui-chat/ui-chat-frontend-v0.1.md` の 3 章(追補 v0.2 の 3 章もあわせて読む)。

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
src/search/            Search View(index.html が Vite の root。入口は main.ts)
  api/                 Search API のクライアントの公開口(client・応答の形の表。generated/ は生成物)
  app/                 App.vue と Vuetify・Router・Vue Query の初期化
  components/          画面の形・検索フォーム・結果の一覧・本文プレビュー
  composables/         URL と検索の条件の同期など
  lib/                 条件・キーワード・エラーの種類などの純粋な関数
  pages/               ページ(SearchPage)
  queries/             Vue Query の query
src/chat/              Chat View(index.html が Vite の root。入口は main.ts)
  api/                 API クライアントの公開口(Chat API の逐次の応答の受信と解析、Search API のデータソースの一覧)
  app/                 App.vue と Vuetify の初期化
  components/          画面の形・入力欄・やり取り・回答の本文・出典・会話中の対象の表示
  composables/         会話と Chat の状態・データソースの選択・スクロール
  lib/                 会話の状態遷移・history・Markdown の解析・失敗の文言・対象の範囲の文などの純粋な関数
  pages/               ページ(ChatPage)
src/account/           ログイン・パスワード変更・API トークン(index.html が Vite の root。入口は main.ts。Router は持たない)
  api/                 Auth API の呼び出し(ログイン・パスワード変更・トークン)
  app/                 App.vue(パスで画面を選ぶ)と Vuetify の初期化
  components/          画面の形・コピー欄・発行のフォームとダイアログ
  lib/                 戻り先の検査・入力の規則・失敗の文言などの純粋な関数
  pages/               ページ(LoginPage・PasswordPage・TokensPage)
src/shared/            4 つのアプリの共通部分
  api/                 API エラーの型・タイムアウト付き fetch・応答の検査・エラーの正規化・Unicode の扱い・Chat の状態の取得
  assets/              キャラクターの画像
  lib/                 日時・数値の整形・外部リンクの判定・データソースの絞り込みの型と判定
  theme/               デザイントークン・Vuetify の既定値・アイコン・グローバル CSS
  ui/                  共通 UI 部品(スナックバー・エラー要約・状態ブロック・データソースの絞り込みなど)
openapi/               Admin API・Search API の OpenAPI(admin-v1.json・search-v1.json。gen:api の出力)
scripts/               gen-api.sh・gen-api-check.sh
tests/e2e/             Playwright(globalSetup=4 つの dev サーバーの暖機は直下)
  admin/<機能>/        Admin View の機能ごとの spec(smoke・shell・dashboard・sources・jobs・documents・opensearch・cross-cutting・api-client)
  infrastructure/      E2E の基盤の確認(API モック・未モックの検出・タイムゾーン)
  search/              Search View の spec(プロジェクト search-chromium)
  chat/                Chat View の spec(プロジェクト chat-chromium)
  account/             `/account/` の画面の spec(プロジェクト account-chromium)
tests/real-backend/    実バックエンドのスモークテスト(モック E2E とは別。設定は直下の playwright.config.ts)
  admin/               Admin View の spec(10 件)
  chat/                Chat View の spec(2 件)
  support/             fixture・Admin API の呼び出し・文書の準備・誤接続ガード
tests/support/         テストの共通部品(上記)
  admin/               Admin View 固有(マウント・モック・フィクスチャなど)
  search/              Search View 固有(マウント・fetch の差し替え・E2E の API モック・フィクスチャ)
  chat/                Chat View 固有(応答のサンプル・fetch の代役・E2E の API モック)
  account/             `/account/` 固有(E2E の Auth API モック)
  shared/              アプリ固有でない共通基盤(E2E の `test`・未モックのガードなど)
  (直下)               Vitest の setup と、依存ルール・環境のテスト
nginx/                 web コンテナの Nginx 設定と、認証の 403・503 の静的なページ(errors/)
```

ビルドの出力(コミットしない): `dist/`(Admin)・`dist-search/`(Search)・`dist-chat/`(Chat)・`dist-account/`(account)。

設定ファイル: `vite.config.ts`(Admin のビルドと dev サーバー、Vitest の設定=`test`)・`vite.search.config.ts`(Search のビルドと dev サーバー)・`vite.chat.config.ts`(Chat のビルドと dev サーバー)・`vite.account.config.ts`(account のビルドと dev サーバー)・`vite.shared.ts`(共通部分)・`eslint.config.js`・`playwright.config.ts`・`openapi-ts.config.ts`・`tsconfig*.json`・`Dockerfile`。

## 設計書

- `docs/v0.x/system-design/ui-admin/frontend/`: アーキテクチャ(`ui-admin-frontend-architecture-v0.7.md`)とモジュール構成(`ui-admin-frontend-module-structure-v0.9.md`)。版番号が最大のものが最新
- `docs/v0.x/system-design/ui-search/frontend/`: Search View のフロントエンド設計(`ui-search-frontend-v0.1.md`と差分版 `ui-search-frontend-v0.2.md`〜`v0.4.md`。版番号の順に読む)。依存規則 SR-1〜10 は 13 章
- `docs/v0.x/system-design/ui-chat/`: Chat View の機能設計とフロントエンド設計(どちらも v0.1 と追補 v0.2 を組で読む)。依存規則 CR-1〜6 はフロントエンド設計の 3 章
- `docs/v0.x/system-design/ui-admin/`: Admin 画面の機能設計(機能一覧・MVP と将来拡張の区分)
- `docs/v0.x/ui-design/`: UI デザイン仕様・ワイヤーフレーム・静的 HTML モック(`mockups/`)

## 開発サーバーの `/api` の転送先

dev サーバーは `/api` を `http://127.0.0.1:8090`(compose の `web` コンテナの公開ポート。`WEB_HOST_PORT` の既定値)に転送する。使う前に、`deploy/compose` で `docker compose up -d --build` を実行して `web` を起動しておく(`web` が `/api/` を `api` に中継する)。

転送先は環境変数 `LORELEY_DEV_API_TARGET` で上書きできる(クライアントに露出させないため `VITE_` は付けない)。`WEB_HOST_PORT` を変えたときなどに指定する。compose の `api` はホストに公開されないので、`http://127.0.0.1:8080` は指定できない。

```sh
LORELEY_DEV_API_TARGET=http://127.0.0.1:8091 npm run dev
```

`/api/chat` の転送先は別で、環境変数 `LORELEY_DEV_CHAT_API_TARGET`(既定 `http://127.0.0.1:8090`)で指定する。LLM の費用が発生するので、`LORELEY_DEV_API_TARGET` には追従しない。指定できるのは `web`(Nginx)だけで、`chat` に直接向けると、代理トークンが付かないので 401 になる。Chat View のデータソースの一覧(`/api/search/v1/sources`)は `LORELEY_DEV_API_TARGET` の側から読むので、2 つを別のスタックに向けると、一覧と回答の対象が食い違う。

dev サーバーで View を開くには、先にログインする。`npm run dev:account` を起動して `http://localhost:5176/account/login` でログインすると、Cookie はポートを区別しないので、`localhost` の 5173〜5175 の View でも有効になる。View の dev サーバーは `/account/` を配信しないので、未ログインで移った先は 404 になる。ログインの後の移動先も、5176 では配信されないので 404 になるが、ログインは済んでいる。

## `web` コンテナ(Docker ビルド)

`Dockerfile` は、Node のステージで `npm ci` → `npm run build`(型検査 → Admin・Search・Chat・account の `vite build`)を行い、`dist/` を Nginx のイメージの `/usr/share/nginx/html/admin` に、`dist-search/` を `/usr/share/nginx/html/search` に、`dist-chat/` を `/usr/share/nginx/html/chat` に、`dist-account/` を `/usr/share/nginx/html/account` に、`nginx/errors/` を `/usr/share/nginx/html/errors` にコピーする。Nginx が `/search/`(Search View)・`/chat/`(Chat View。CSP を付ける)・`/admin/`(Admin View)・`/account/`(ログインなど)を静的配信し、`/api/` を `api:8080` に(`/api/chat/` は `chat:8004` に)中継する(設定は `nginx/default.conf`)。`/` は 302 で `/search/` に向ける。

View の HTML と Admin のアセットは、`auth_request` で `api`(`/api/auth/v1/verify`)に問い合わせてから配る。未ログインは `/account/login?next=…` へ 302(`/search/`・`/chat/` は、guest が有効なら配る)、管理者でない利用者の `/admin/` は 403 のページ、`api` に問い合わせられないときは 503 のページになる。`/account/` と `/admin/` 以外のアセットは認証しない。

`/api/chat/` では、`chat` にブラウザの Cookie と `Authorization` を渡さず、`auth_request` で `api` から受け取った代理トークン(検索にだけ使える)に差し替える。`chat` は外部の LLM の応答を扱うので、侵害されてもブラウザを操れないように、応答の `Set-Cookie`・`Location` などを落とし、CSP の `sandbox` を付ける。`api` から受け取れないときは、`chat` と同じ形の JSON の 503 を返す。

ヘルスチェックは `/healthz`。ビルドには npm レジストリへの接続が必要。型生成(`gen:api`)はビルドで行わない。

```sh
docker build -t loreley-web apps/web   # リポジトリのルートで実行
```

通常は compose(`deploy/compose` の `web` サービス)から起動する。起動・公開範囲・運用は `deploy/compose/README.md` を参照。

### 配信の確認(手動)

`nginx/default.conf`・`Dockerfile`・`.dockerignore` を変えたときに、ビルドしたイメージ単体で配信を確かめる手順。自動のテスト・CI のジョブはない(Search View のフロントエンド設計 v0.2 の 16 章)。`/api/` は使わない(`api` がないので確かめない)。コマンドはリポジトリのルートで、bash か zsh で実行する(`docker`・`curl`・`python3`・`lsof` が要る)。

1. ビルドと構文の確認

   ```sh
   docker build -t loreley-web:delivery-check apps/web
   docker run --rm --entrypoint nginx loreley-web:delivery-check -t
   ```

2. 起動。`api` の代わりに、問い合わせ(`/api/auth/v1/verify`)に Cookie の値で答える Nginx を、同じネットワークに `api` という名前で置く。先に `lsof -i :18091` で 18091 が空いていることを確かめる(使用中なら別のポートにする。他のコンテナは止めない)

   ```sh
   cat > /tmp/loreley-auth-stub.conf <<'EOF'
   map "$cookie_s:$arg_view" $verify {
       default 401;
       "admin:admin" 204;
       "admin:user" 204;
       "user:user" 204;
       "user:admin" 403;
   }
   server {
       listen 8080;
       location = /api/auth/v1/verify {
           if ($verify = 204) { return 204; }
           if ($verify = 403) { return 403; }
           return 401;
       }
   }
   EOF
   docker network create loreley-delivery-check
   docker run -d --name loreley-delivery-check-api --network loreley-delivery-check --network-alias api \
     -v /tmp/loreley-auth-stub.conf:/etc/nginx/conf.d/default.conf:ro \
     --entrypoint nginx loreley-web:delivery-check -g 'daemon off;'
   docker run -d --name loreley-delivery-check --network loreley-delivery-check \
     -p 127.0.0.1:18091:80 loreley-web:delivery-check
   B=http://127.0.0.1:18091
   ```

3. curl で確かめる。JS・CSS・画像のファイル名はビルドごとに変わる(ハッシュ付き)。HTML の参照と `docker exec loreley-delivery-check ls /usr/share/nginx/html/search/assets` で調べる

   ```sh
   h() { curl -s -o /dev/null -D - "$@"; }   # GET で応答ヘッダーだけを表示する
   U='-b s=user'; A='-b s=admin'             # 一般の利用者と管理者の Cookie(zsh では ${=U}・${=A} と書く)
   h $B/                                    # 1
   h $B/search/                             # 2
   h "$B/search/?q=a&source=b"              # 2
   h $U $B/search/                          # 3
   h $U $B/chat/                            # 3
   h $B/admin/                              # 4
   h $U $B/admin/                           # 4
   h $A $B/admin/                           # 4
   h $B/admin/assets/<JS のファイル名>       # 5($U・$A も)
   h -H 'Accept-Encoding: gzip' $B/search/assets/<JS のファイル名>       # 6
   h $B/search/assets/<jpg のファイル名>     # 6
   h $B/account/login                       # 7
   h $B/healthz                             # 8
   docker inspect -f '{{.State.Health.Status}}' loreley-delivery-check   # 8(起動から 25 秒ほど待つ)
   curl -s -o /dev/null -w '%{http_code}\n' $U \
     "$B/search/?$(python3 -c 'print("&".join(["source=" + "a" * 256] * 50))')"   # 9
   docker stop loreley-delivery-check-api
   h $U $B/search/                          # 10
   ```

   | #   | 確認                                            | 期待値                                                                                                                                |
   | --- | ----------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------- |
   | 1   | `GET /`                                         | 302、`Location: /search/`(相対)                                                                                                       |
   | 2   | 未ログインの `/search/`                         | 302、`Location: /account/login?next=/search/`(クエリつきは、符号化せずに末尾に置く)、`Cache-Control: no-store`                        |
   | 3   | ログイン済みの `/search/`・`/chat/`             | 200、`Cache-Control: no-cache`、`Content-Security-Policy`(`/chat/` は `nginx/default.conf` の値。ほかは `frame-ancestors 'none'`)     |
   | 4   | `/admin/`(未ログイン・`user`・`admin`)          | 302(ログインへ)・403(権限がない旨のページ)・200                                                                                       |
   | 5   | `/admin/assets/`(未ログイン・`user`・`admin`)   | 401・403・200(`Cache-Control: private, max-age=31536000, immutable`)                                                                  |
   | 6   | `/search/assets/` の JS・CSS・jpg(認証なし)     | 200、`Cache-Control: public, max-age=31536000, immutable`。JS・CSS は gzip を要求すると `Content-Encoding: gzip`。jpg は `image/jpeg` |
   | 7   | `/account/login`(認証なし)                      | 200、`Cache-Control: no-cache`、`Content-Security-Policy: frame-ancestors 'none'`                                                     |
   | 8   | ヘルスチェック                                  | `/healthz` は 200。`docker inspect` の Health が `healthy`                                                                            |
   | 9   | 256 文字の `source` を 50 件付けた `/search/?…` | 414(既知の制約。Nginx の上限は変えない)                                                                                               |
   | 10  | `api` を止めた後の `/search/`                   | 503(ログイン状態を確認できない旨のページ)                                                                                             |

   補足の挙動(どれも設計どおり):
   - `/search` は 301 で `/search/`。`/search?q=…` のクエリは引き継ぐ(`/admin`・`/chat`・`/account` は引き継がない)
   - `/search/assets/missing.js` は 404(`Cache-Control` なし)
   - `/errors/403.html`・`/internal/auth/user` は、直接開くと 404
   - `/index.html` は 404(公式イメージの既定ファイルは配信しない)

4. 片付け。自分が作ったコンテナとイメージだけを消す

   ```sh
   docker rm -f loreley-delivery-check loreley-delivery-check-api
   docker network rm loreley-delivery-check
   docker rmi loreley-web:delivery-check
   /bin/rm -f /tmp/loreley-auth-stub.conf
   ```

検索・プレビューまで確かめるときは、compose で全スタックを起動して `http://127.0.0.1:8090/search/` を開く(`deploy/compose/README.md`)。開発用のスタックが動いているときは、`-p <別のプロジェクト名>` と、ホスト側のポートの環境変数(`WEB_HOST_PORT`・`MCP_HOST_PORT`)を変えて、ぶつからないようにする。
