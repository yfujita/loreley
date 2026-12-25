---
paths:
  - "apps/web/**"
---

# E2E テストの実行ルール

`apps/web` の Playwright E2E を、変更範囲に応じた部分実行で行うためのルール。正本は `apps/web/README.md` の「テスト」と「E2E の実行範囲」(構成・コマンド・変更箇所と実行範囲の表)。ここは要点とエージェント向けの手順だけを書く。

## 方針

- 全件(`npm run test:e2e`。約18分、過去の計測)は通常作業では実行しない。変更範囲に対応する部分だけを実行する。
- 全件は CI(GitHub Actions)が担う。Web を変更した PR(`.md` だけの変更を除く。詳細はルート `README.md` の「CI」)、定期実行(毎日 2:15 JST)、手動実行で全件(4 シャード)が実行される。
- 影響範囲を限定できない変更(共通基盤。README の表の「全件」の行)は、ローカルでは `admin/` 全体と `infrastructure/` と `search/` と `chat/` を実行し、全件は PR の CI(`ci-result`)で確かめる。エージェントはローカルで全件を実行しない。PR の CI の確認は `task-workflow.md` の完了チェックリストにある。
- ローカルで全件を実行したいときは、実行せず、ユーザーに確認する。
- 表にない変更も、依存関係から範囲を判断する。表にないことを「E2E 不要」と解釈しない。複数の条件に該当するときは、範囲の和集合を実行する。`*.test.ts` や Vitest 専用ファイルだけの変更は、他の条件より優先して E2E 不要。迷ったら 1 段広い範囲(機能 → `admin/`)にする。`admin/` でも足りないと思うときは、全件を実行せず、ユーザーに確認する。

## 構成

- `tests/e2e/admin/<機能>/`: 画面・機能ごと(smoke・shell・dashboard・sources・jobs・documents・opensearch・cross-cutting・api-client)
- `tests/e2e/infrastructure/`: E2E の基盤そのものの確認(API モック・未モックの検出・タイムゾーン)。Admin API のモックの確認を含み、`tests/support/admin/`(blankPage・apiErrors・mockApi・fixtures)を使う
- `tests/e2e/search/`: Search View の spec。Playwright のプロジェクト `search-chromium`(Search の dev サーバー・`/search/`)で実行する。Admin のプロジェクト `chromium` は `testIgnore` でこのディレクトリを除く
- `tests/e2e/chat/`: Chat View の spec。Playwright のプロジェクト `chat-chromium`(Chat の dev サーバー・`/chat/`)で実行する。`chromium` は `testIgnore` でこのディレクトリも除く
- `tests/real-backend/`: 実バックエンドに接続するスモークテスト。モック E2E とは別で、このルールの対象外(実行は `apps/web/README.md` の「実バックエンドのスモークテスト」)
- `tests/support/admin/`: Admin 固有。`search/`: Search 固有。`chat/`: Chat 固有(3 つは互いに import しない)。`shared/`: アプリ固有の実装・型・フィクスチャに依存しない共通基盤(現時点の実行環境の設定値は許容)。直下: Vitest の setup と依存ルールのテスト
- dev サーバーは 3 つ(Admin: 15173、Search: 15174、Chat: 15175)。`webServer` はトップレベルだけの設定なので、1 つのアプリの E2E だけ(パスや `--project` で絞った実行)でも 3 つとも起動し、`globalSetup` が全部を温める

## コマンド(`apps/web` で実行)

```sh
npx playwright test tests/e2e/admin/jobs/                       # 機能
npx playwright test tests/e2e/admin/jobs/jobDetail.spec.ts      # spec
npx playwright test tests/e2e/admin/jobs/jobDetail.spec.ts:<行番号> # 1 テスト(file:line)
npx playwright test tests/e2e/admin/ -g "題名の一部"             # 題名で絞り込み
npx playwright test tests/e2e/admin/                            # アプリ全体(Admin View)
npx playwright test tests/e2e/search/                           # アプリ全体(Search View。--project search-chromium と同じ範囲)
npx playwright test tests/e2e/chat/                             # アプリ全体(Chat View。--project chat-chromium と同じ範囲)
npm run test:e2e                                                # 全件
```

実行前に、同じ引数に `--list` を付けて、選択された件数を確かめる。行番号は `--list` の出力の `file:line` で確かめる。`-g` は一致するテストすべてが対象なので、1 件だけにしたいときは `file:line` か一意な題名を使う。

## 変更箇所と実行範囲

README の「E2E の実行範囲」の表に従う(表はここに複製しない)。下は**抜粋**で、表にない行(queries・api・shell/router・dialogs・lib など)は、必ず README の「E2E の実行範囲」の表を読む。

- `src/admin/features/<機能>/**` → その機能のディレクトリ。画面の見た目・構造・ダイアログを変える場合は `admin/cross-cutting/` も(全画面 × 全状態の横スクロールとフォーカスを確かめる)。ジョブ詳細(J2)の登録結果のリンクは `admin/documents/documentsFromJobDetail.spec.ts` も
- `src/admin/components|templates|composables` → 使っている機能 + `admin/cross-cutting/`。特定できなければ `admin/` 全体
- `tests/support/admin/` の fixtures・`mockApi.ts`・`apiErrors.ts` → `admin/` 全体 + `infrastructure/`。`screenCases.ts` → `admin/cross-cutting/`
- `tests/e2e/infrastructure/**`・`blankPage.ts` → `infrastructure/`(`blankPage.ts` はそれを使う spec も)
- `src/shared/**`・`src/main.ts`・`src/admin/app/**`・`tests/support/shared/` の E2E で使うファイル(`e2eTest.ts`・`unmockedApi.ts`・`e2eServer.ts`・`browser.ts`・`layout.ts`)・`playwright.config.ts`・`tests/e2e/globalSetup.ts`・`vite.config.ts`・`vite.shared.ts`・依存(`package.json`・`package-lock.json`) → ローカルは `admin/` 全体 + `infrastructure/` + `search/` + `chat/`(全件は PR の CI で確かめる)
- `src/admin/api/**`(`generated/`・`responseShapes.ts`・`index.ts` を含む)・`openapi/admin-v1.json` → `admin/` 全体
- `src/search/**`(`api/generated/` を含む)・`openapi/search-v1.json`・`vite.search.config.ts` → `search/`。`tests/e2e/search/**`・`tests/support/search/` の E2E で使うファイル → `search/`(spec だけならその spec)。`vite.shared.ts` は全件の行
- `src/chat/**`・`vite.chat.config.ts`・`tests/e2e/chat/**`・`tests/support/chat/` の E2E で使うファイル → `chat/`(spec だけならその spec)
- Vitest だけの変更(`*.test.ts`、Vitest 専用の support。`queryTesting.ts`・`resizeObserverStub.ts`・`unmockedApi.test.ts`、`tests/support/admin/` の `mount.ts`・`composableTesting.ts`・`fetchStub.ts`・`routeStubs.ts`・`viewStates.ts`・`sourceFormPages.ts` を含む) → E2E 不要(`npm run test`)

## 実行上の注意

- 同時に実行するのは 1 本だけ。ポート 15173(Admin)・15174(Search)・15175(Chat)は固定で、既存サーバーを再利用しない。どれか 1 つでも使用中なら起動に失敗する。使用中なら止めずに、使用元を確かめてユーザーに報告する。
- E2E は Docker を使わない。結合テスト(`tests/integration/`。9203・8000・8001)とは別物で、他のコンテナは止めない。
- test-reviewer の変異確認中は、E2E も結合テストも回さない。
- 作業記録には、実行した範囲・コマンド・件数・結果と、範囲を選んだ理由(全件を省いた理由、E2E を不要または限定と判断した理由)を書く。

## 置き場の規則

- 新しい spec は `tests/e2e/admin/<機能>/`(Search View は `tests/e2e/search/`、Chat View は `tests/e2e/chat/`)に置く。画面をまたぐ確認は `cross-cutting/`、E2E の基盤の確認は `infrastructure/` に置く。
- 機能内の複数の spec が使うヘルパーは `<機能>Helpers.ts`(`*.spec.ts` にしない)に置く。機能をまたぐものは `tests/support/admin/`(Search は `tests/support/search/`、Chat は `tests/support/chat/`)、アプリに依存しないものは `tests/support/shared/` に置く。
