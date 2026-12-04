# 0002 作業プラン: E2E テストの再編と部分実行ルールの整備(Issue #59)

日付: 2026-12-04
作成: planner(メインが保存)。**ユーザー承認待ち**(承認後に P0 から開始)。

## 1. 目的とゴール

Admin View の E2E(全件で約18分)を、アプリ・機能ごとのディレクトリに再編する。肥大化した spec を分割し、support をアプリ固有と共通に分ける。ローカルとエージェントの通常作業を「変更範囲に合わせた部分実行」にし、開発を効率化する。全件実行は CI(#56)が担う。

### 完了条件(Issue #59 に対応)

| # | 完了条件 | 確認方法(フェーズ) |
| --- | --- | --- |
| A1 | E2E が `tests/e2e/admin/<機能>/`・`tests/e2e/infrastructure/` に再編されている | ツリーの確認(P2・P5) |
| A2 | `jobs` / `sources` / `documents` の spec が describe 単位で分割されている | 4.3 の分割表との照合(P3・P5) |
| A3 | support が `admin/`・`shared/`・直下(Vitest 基盤)に分かれ、`shared/` は Admin に依存しない | 4.1 の表との照合と grep(P1・P5) |
| A4 | 部分実行(全件・アプリ・機能・spec・1テスト)が Playwright 標準の機能だけで動く | 代表ケースを実行(P5) |
| A5 | テスト数と網羅性が変わらない(E2E の「describe 階層+テスト名」の多重集合が再編前と一致。Vitest の件数も一致) | `--list` の比較と Vitest の件数(P0・P5) |
| A6 | 全件実行が1回成功する | `npm run test:e2e`(P5) |
| A7 | 実行ルールが人向け(README)とエージェント向け(`.claude/rules/e2e-testing.md`)に文書化され、設計書が v0.5 で追従している | document-reviewer(P6・P7) |
| A8 | typecheck・lint・format:check・Vitest が通る | 各フェーズの検証(P1〜P5) |

## 2. 確定事項・前提

### 確定事項(0001 から)

- Q1: support の部品はすべて `support/admin/` と `support/shared/` に振り分ける。Vitest の基盤とルール系テスト(`setup.ts`・`dependencyRules.test.ts`・`dependencyMatrix.test.ts`・`eslintInstance.ts`・`environment.test.ts`)は `tests/support/` 直下に残す。`src/**/*.test.ts` の import は機械的に置換し、型検査で漏れがないことを確かめる。
- Q2: 通常作業は部分実行を基本とする。マージ前の全件実行は CI(#56)の責務とし、task-workflow.md の完了チェックリストに全件実行は追加しない。本タスクだけは再編の正しさを確かめるため、全件を1回実行する。
- Q3: `ui-admin-frontend-module-structure` を v0.5 として差分改訂する(7.1 と 7.3 の fixtures の置き場)。document-writer が書き、document-reviewer がレビューする。
- 配置: `tests/e2e/admin/{smoke,shell,dashboard,sources,jobs,documents,opensearch,cross-cutting,api-client}/` と `tests/e2e/infrastructure/`。`globalSetup.ts` は `tests/e2e/` 直下に残す。
- 分割するのは jobs / sources / documents だけ。部分実行はパス指定と `-g` だけで行い、projects 分割や npm script 追加はしない。`globalSetup` と `webServer` は変えない。移動は `git mv`。
- 対象外: 全件の高速化、不安定テストの修正、ビルド成果物配信、GitHub Actions、シャーディング、将来アプリ用の空ディレクトリ・設定、結合テスト(`tests/integration/`)。プロダクト機能は変えない。既存テストを削除しない。`fullyParallel` を維持する。API モックと実環境誤接続防止(`LORELEY_DEV_API_TARGET=http://127.0.0.1:1`・unmockedApi のガード)を維持する。

### プランで置いた前提(承認時に確認)

- P-1: 実行ルールの置き場は `apps/web/README.md`(人向け)と `.claude/rules/e2e-testing.md`(エージェント向け。frontmatter は `paths: ["apps/web/**"]`)。
- P-2: 分割後の spec から共通で使うヘルパー(`openJobs`・`openJob`・`openSources`・`openDocuments` など)は `tests/e2e/admin/<機能>/<機能>Helpers.ts` に置く(`*.spec.ts` ではないのでテスト対象にならない)。support には入れない。
- P-3: 振り分けの基準は「`shared/` は `support/admin/`・`@/admin/**`・`/api/admin/v1` に依存しない」。依存を断つためのコード変更(型の移動など)はしない。依存がある部品は `admin/` に置く。
- P-4: ヘルパーとテスト本体の中身は変えない。変えるのは移動、import のパス、コメント中のパス、ヘッダーコメントの分担記述だけ。重複するヘルパー(`dialog`・`queryOf` など)も統合しない。
- P-5: ファイル名は既存の camelCase にそろえる。ディレクトリ名は 0001 の kebab-case。

## 3. 影響範囲

- `apps/web/tests/support/`: 23ファイルを `admin/`・`shared/` へ移動(4.1)。直下に残る5ファイルのうち `environment.test.ts` は import を、`dependencyRules.test.ts` はパス文字列(`:658`・`:996`・`:997`)を直す。
- `apps/web/tests/e2e/`: 13の spec を移動・分割(4.2・4.3)。新規ヘルパー3ファイル。`globalSetup.ts` は変更しない。
- `apps/web/src/**/*.test.ts`: support の import を約120ファイル・約400か所で機械的に置換。コメント中のパスは9ファイル(`CrawlStartDialog.test.ts:2,35`・`JobCancelDialog.test.ts:2`・`JobRerunDialog.test.ts:2`・`LockReleaseDialog.test.ts:2`・`SourceDeleteDialog.test.ts:111`・`DocumentsTable.test.ts:2`・`DocumentsPage.test.ts:3`・`JobsTable.test.ts:2`・`JobsListPage.test.ts:3`)。
- `apps/web/src/admin/app/setupVuetify.ts:12`: コメントのパスだけ。
- `apps/web/playwright.config.ts:3,5`: `e2eServer` の import とコメント。`testDir`・`globalSetup`・`webServer` は変えない。
- `vite.config.ts`・`tsconfig.test.json`・`eslint.config.js`: 変更なしの見込み。
- コメント中のパス: `screenCases.ts:1`・`resizeObserverStub.ts:5`、`shell.spec.ts:301`・`smoke.spec.ts:1`・`opensearchRequest.spec.ts:3`。
- 文書: `apps/web/README.md`(37〜46行、57〜68行、96〜97行)、`.claude/rules/e2e-testing.md`(新規)、`docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-module-structure-v0.5.md`(新規。v0.4 は変更しない)。
- 変更しないもの: プロダクトコード(`setupVuetify.ts` のコメントを除く)、`.claude/rules/task-workflow.md`、`CLAUDE.md`、結合テスト、Docker・compose。

## 4. 具体的な再編案

### 4.1 support の振り分け表

| 現在(`tests/support/`) | 配置先 | 理由(依存) |
| --- | --- | --- |
| `apiErrors.ts` | `admin/` | `@/admin/api` の型と `fixtures/jobs` |
| `blankPage.ts` | `admin/` | `/admin/blank`(Admin の base 配下) |
| `composableTesting.ts` | `admin/` | `mount.ts`(admin)に依存 |
| `documentsByTab.ts` | `admin/` | Admin のフィクスチャとモック |
| `fetchStub.ts` | `admin/` | `apiErrors` の `MockResponse` 型に依存(P-3。型は移動しない) |
| `mockApi.ts` | `admin/` | `**/api/admin/v1/**` |
| `mount.ts` | `admin/` | `@/admin/app/setupVuetify` |
| `routeStubs.ts` | `admin/` | `@/admin/lib/routeNames` |
| `screenCases.ts` | `admin/` | Admin の全画面 × 状態 |
| `sourceFormPages.ts` | `admin/` | `@/admin/features/sources` |
| `viewStates.ts` | `admin/` | `@/admin/lib/viewState` |
| `fixtures/`(dashboard・documents・jobs・meta・opensearch・sources・`fixtures.test.ts`) | `admin/fixtures/` | Admin API のスキーマ型。`fixtures.test.ts` の `../../../src/...` は `../../../../src/...` に直す |
| `browser.ts` | `shared/` | Playwright の Page だけに依存 |
| `e2eServer.ts` | `shared/` | E2E の dev サーバーの場所(ランナーの基盤)。`/admin/` は Vite の base 由来(README とルールに注記) |
| `e2eTest.ts` | `shared/` | `test` の拡張と未モックのガード(誤接続防止の要) |
| `unmockedApi.ts`・`unmockedApi.test.ts` | `shared/` | origin 直下の `/api/` 全体を判定(アプリ非依存) |
| `layout.ts` | `shared/` | Playwright の `expect` だけに依存 |
| `queryTesting.ts` | `shared/` | `@tanstack/vue-query` だけに依存 |
| `resizeObserverStub.ts` | `shared/` | Vitest だけに依存 |
| `setup.ts`・`dependencyRules.test.ts`・`dependencyMatrix.test.ts`・`eslintInstance.ts`・`environment.test.ts` | 直下のまま | Q1 で確定 |

- support 内の相対 import: 同じディレクトリ内はそのまま。`environment.test.ts` の `./apiErrors` などは `./admin/…`・`./shared/queryTesting` に直す。admin から shared を参照する箇所は `../shared/…`。
- `shared/` が admin に依存しないことは grep で確かめる。

### 4.2 spec の配置(分割しないもの)

| 現在 | 移動先 |
| --- | --- |
| `smoke.spec.ts`(6件) | 基盤確認の4件(タイムゾーン1件+「未モックの /api/ の検出」describe 3件)は `git mv` で `infrastructure/smoke.spec.ts`。SPA 描画確認1件は新規 `admin/smoke/smoke.spec.ts` |
| `mockApi.spec.ts` | `infrastructure/mockApi.spec.ts` |
| `shell.spec.ts` | `admin/shell/shell.spec.ts` |
| `dashboard.spec.ts` | `admin/dashboard/dashboard.spec.ts` |
| `opensearch.spec.ts`・`opensearchRequest.spec.ts` | `admin/opensearch/` |
| `crossCutting.spec.ts` | `admin/cross-cutting/crossCutting.spec.ts` |
| `apiClient.spec.ts` | `admin/api-client/apiClient.spec.ts` |
| `sourceForm.spec.ts` | `admin/sources/sourceForm.spec.ts` |
| `documentsFetching.spec.ts` | `admin/documents/documentsFetching.spec.ts` |

import の深さ: `admin/<機能>/` は `../../../support/…`、`infrastructure/` は `../../support/…`。

### 4.3 jobs / sources / documents の分割案(describe 単位。件数は静的に数えた値で、P0 の `--list` で確定)

**jobs.spec.ts(13 describe・139件)→ `admin/jobs/`**

| 新ファイル | 含める describe | 件数 |
| --- | --- | --- |
| `jobsList.spec.ts` | J1 ジョブ一覧(24)/ J1 の列の省略(15) | 39 |
| `jobsListCancel.spec.ts` | DLG-3 取消(J1 の行) | 11 |
| `jobDetail.spec.ts` | J2 ジョブ詳細: 状態ごとの見え方(21)/ J2: 失敗アラートの次の行動は…(6) | 27 |
| `jobDetailPolling.spec.ts` | J2 のポーリング | 6 |
| `jobPathNormalization.spec.ts` | FARC-U-2・FMOD-U-9: `.`・`..` のパス値の正規化 | 10 |
| `jobDetailCancelRerun.spec.ts` | DLG-3 取消(J2 の見出し)(7)/ DLG-4 再実行(12) | 19 |
| `jobDetailLockAndDeleteRerun.spec.ts` | J2 からの DLG-5 と削除の再実行(5)/ J2: ソース削除ジョブの「削除を再実行」は EP-02 で確かめる(7) | 12 |
| `jobDetailPrecheck.spec.ts` | J2: 操作の実行直前に最新の状態を確かめる(入れ子 describe 2つ含む) | 10 |
| `jobsResponsive.spec.ts` | J2・ダイアログのレスポンシブ | 5 |
| `jobsHelpers.ts`(新規) | トップレベルの `LIST`・`CANCEL_JOB_3`・`openJobs`・`jobDetailKey`・`SOURCE_KEY`・`openJob`・`dialog`・`snackbar`・`cancelButton`・`actions`・`queryOf`・`lastListQuery`・`crawl`・`withId`・`headerAction`・`heading2` のうち2ファイル以上が使うもの | — |

**sources.spec.ts(8 describe・88件)→ `admin/sources/`**

| 新ファイル | 含める describe | 件数 |
| --- | --- | --- |
| `sourcesList.spec.ts` | S1 データソース一覧 | 8 |
| `sourcesCrawlStart.spec.ts` | DLG-1 クロール起動 | 17 |
| `sourcesDialogFocus.spec.ts` | ダイアログのフォーカスと閉じ方 | 5 |
| `sourcesDelete.spec.ts` | DLG-2 データソースの削除と削除の再実行 | 10 |
| `sourceDetail.spec.ts` | S2 データソース詳細 | 12 |
| `sourceDetailRefresh.spec.ts` | S2 の「最終更新+更新」(`slowResponse` はこのファイルだけが使うならファイル内) | 18 |
| `sourceDetailLock.spec.ts` | S2 ロック状態と DLG-5 ロック解放 | 12 |
| `sourcesResponsive.spec.ts` | stale・レスポンシブ | 6 |
| `sourcesHelpers.ts`(新規) | `CRAWL_JOBS`・`DELETE_JOBS`・`RELEASE_LOCK`・`DETAIL`・`openSources`・`openDetail`・`crawlButton`・`rowMenuButton`・`dialog`・`snackbar`・`chooseForceDelete` のうち2ファイル以上が使うもの | — |

**documents.spec.ts(10 describe・60件)→ `admin/documents/`**

| 新ファイル | 含める describe | 件数 |
| --- | --- | --- |
| `documentsDisplay.spec.ts` | X1: スキップ・登録文書数(6)/ X1: 抽出失敗・原本サイズ超過・要約未生成(4) | 10 |
| `documentsUrlSync.spec.ts` | X1: タブ・条件と URL の同期(11)/ X1: タブ移動時のスクロール(2) | 13 |
| `documentsTabState.spec.ts` | X1: タブごとに独立した状態 | 8 |
| `documentsSourceSelect.spec.ts` | X1: データソースの選択(8)/ X1: 見つかりません(3) | 11 |
| `documentsFromJobDetail.spec.ts` | J2 から X1 への遷移 | 4 |
| `documentsResponsive.spec.ts` | X1: 幅ごとの見え方 | 11 |
| `documentsReadOnly.spec.ts` | X1: 読み取り専用 | 3 |
| `documentsHelpers.ts`(新規) | `DOCS`・`byTab`・`openDocuments`・`tab`・`sourceSelect`・`sourceField`・`queryOf`・`lastQuery`・`documentRequests` のうち2ファイル以上が使うもの | — |

**分割の規則**
- describe はまるごと移す。名前・入れ子・ローカル定数・テストの順序と本文は変えない。
- 1ファイルだけが使うトップレベルのヘルパーはそのファイルに置く。2ファイル以上が使うものだけ `<機能>Helpers.ts` に置いて export する。定義の中身は変えない。
- 各ファイルの冒頭コメントは、元のヘッダーのうちそのファイルの分担部分を残す。
- 元のファイルは、件数が最大の分割先(`jobsList`・`sourceDetailRefresh`・`documentsUrlSync`)へ `git mv` してから削る。

**共有状態がないことの確認**
- 3ファイルとも、トップレベルの `let`、`test.beforeEach/All`・`afterEach/All`、`test.use`、`describe.configure`、`describe.serial` がない(grep 確認済み)。
- P3 で分割後の各ファイルとヘルパーを `^(let|var) |beforeAll|beforeEach|afterAll|afterEach|test\.use|describe\.(configure|serial)` で grep して0件を確認する。ヘルパーがモジュールレベルの可変状態を持たないこともコードで確かめる。

## 5. 実装フェーズ

全フェーズ共通の注意:
- E2E は dev サーバーをポート 15173 で起動する(`reuseExistingServer: false`)。同時に2つ動かすと衝突するので、E2E の実行は常に1本だけ。
- E2E は Docker を使わず、9200・8000・8001 も使わない。他のコンテナ(別プロジェクトの Fess 等)は止めない。
- 実行前に `lsof -i :15173` でポートが空いているか確かめる。使用中なら勝手に止めずユーザーへ報告する。
- サブエージェントへの依頼文: 削除・コピーは `/bin/rm -f`・`/bin/cp -f`。移動は `git mv`。終了時に dev サーバー・playwright のプロセスが残っていないか `ps` で確認。作業記録と STATUS.md は書かない。

### P0: 再編前の基準を取る(メイン)
1. `git rev-parse HEAD` を基準 SHA(BASE)として作業記録に残す。`apps/web` に未コミット変更がないことを確認。
2. `cd apps/web && npx playwright test --list > $SCRATCH/e2e-list-before.txt`。末尾の `Total: N tests in M files` を記録。正規化: `grep ' › ' … | sed -E 's/^.*\.spec\.ts:[0-9]+:[0-9]+ › //' | sort > $SCRATCH/e2e-titles-before.txt`(`sort -u` は使わない)。ファイルごとの件数も取り 4.3 の静的件数(139・88・60)と照合。`--list` が webServer を起動した場合は 15173 が空いていることを確認。
3. Vitest: `npm run test` の `Tests N passed (M files)` を記録。
4. `npm run typecheck`・`npm run lint`・`npm run format:check` が通ることを確認(通らなければ既存の問題として記録)。
5. 作業記録に件数・`sha256sum e2e-titles-before.txt`・ファイルごとの件数を書く。生データは scratchpad。セッションをまたぐ場合は BASE の `git worktree` で取り直せる。
- 全 E2E の基準実行(18分)はしない(R5)。

### P1: support の振り分け(code-implementer)
1. 4.1 の表のとおり `git mv`(`admin/fixtures/` 含む)。
2. support 内部の相対 import を直す(`fixtures.test.ts`、`environment.test.ts`)。
3. 機械的置換: 対照表(ファイル名 → admin/shared)をスクリプト(scratchpad に置き、リポジトリに残さない)で持ち、`apps/web/src/**/*.ts`・`apps/web/tests/**/*.ts`・`playwright.config.ts` に適用。`tests/support/<名前>` → `tests/support/admin|shared/<名前>`、`tests/support/fixtures/` → `tests/support/admin/fixtures/`。E2E spec(移動前)の `'../support/<名前>'` も同じ対照表で置換。
4. `dependencyRules.test.ts:658`・`:996` のパスを直す。`setupVuetify.ts:12` と support 内コメントのパスも直す。
5. 検証: `npm run typecheck`、`lint`、`format:check`、`npm run test` の件数が P0 と同じ、`--list` の正規化済み一覧が P0 と同一(`diff` 空)、古いパスの grep が0件、shared の独立性 grep(`from '(\.\./admin|@/admin)|/api/admin/v1`)が0件。
- 依存: P0。

### P2: spec の移動(分割なし)と smoke の分離(code-implementer)
1. 4.2 の表のとおり `git mv` し import の深さを直す。`smoke.spec.ts` は2ファイルに分ける。
2. `dependencyRules.test.ts:997` を `tests/e2e/admin/shell/shell.spec.ts` に直す。
3. jobs / sources / documents はこの時点では `admin/<機能>/` へ `git mv` だけ。
4. 検証: typecheck・lint・format:check・Vitest 件数・`--list` 一覧が P0 と同一。`tests/e2e/` 直下に残るのは `globalSetup.ts` のみ。
- 依存: P1。

### P3: jobs / sources / documents の分割(code-implementer)
1. 4.3 のとおり分割し `<機能>Helpers.ts` を作る。
2. 共有状態がないことを grep で確認。
3. 検証: typecheck・lint・format:check、`--list` 一覧が P0 と同一、ファイルごとの件数が 4.3 と一致、分割元が残っていない。
4. 分割した3機能から spec を1つずつ単独実行(例: `admin/jobs/jobDetailPolling.spec.ts`)。順番に、同時には動かさない。
- 依存: P2。P1〜P3 は同じ code-implementer に続けて依頼してよい(フェーズごとに検証報告)。メインはフェーズごとに作業記録。

### P4: パス参照の追従と残りの確認(メイン)
1. 3章の src コメント9ファイル、`shell.spec.ts:301`・`smoke` ヘッダー・`screenCases.ts:1` を直す(`tests/e2e/jobs.spec.ts` などは分割後ディレクトリ `tests/e2e/admin/jobs/` を指す)。
2. 旧 spec パスの残りを grep で確認(README は P6)。
3. lint・format:check・typecheck。
- 依存: P3。

### P5: 部分実行と全件の確認(メイン)
1. 件数の最終比較: `--list` 一覧が P0 と `diff` 同一・Total 同じ、Vitest 件数同じ。
2. 選択の確認(`--list`): `admin/` = 全件 − `infrastructure/`、`admin/jobs/` = 139、`sources/` = 88 + sourceForm、`documents/` = 60 + documentsFetching、`-g` の件数。
3. 部分実行の動作確認(順番に): ① `tests/e2e/infrastructure/` ② `tests/e2e/admin/jobs/` ③ `tests/e2e/admin/sources/sourceDetailLock.spec.ts` ④ `tests/e2e/admin/documents/ -g "読み取り専用"`。`admin/` 全体は `--list` の確認のみで、実行は次の全件に含める(確認点4)。
4. 全件を1回: `npm run test:e2e`。所要時間を記録。
5. 失敗時の切り分け: 失敗テストを `--repeat-each=3` で再実行。再現しない時間依存の失敗は既存の不安定さ(#40 範囲)として記録。再現する失敗は BASE の worktree で比較し、再編が原因なら P1〜P3 に差し戻す。
6. 後始末: 15173 の dev サーバー・playwright のプロセスが残っていないことを `ps`・`lsof` で確認。
- 依存: P4。test-reviewer の変異確認と同時に実行しない。

### P6: 文書(document-writer)
1. `apps/web/README.md`: 品質ゲートの実行順(最後を「変更範囲に応じた E2E」、全件の所要時間と CI(#56)の役割)、「テスト」の Playwright 説明と新パスの例(全件・アプリ・機能・spec・`-g`・`file:line`)、support の説明(admin/shared/直下の役割と振り分け基準 P-3)、ディレクトリ構成、「E2E の実行範囲」節の新設(README を正本とし、rules は手順と要約)。72行目の設計書 v0.2 参照の古さは範囲外(申し送り)。
2. `.claude/rules/e2e-testing.md`(新規。5.1)。
3. `docs/v0.x/system-design/ui-admin/frontend/ui-admin-frontend-module-structure-v0.5.md`(新規): v0.4 を `/bin/cp -f` で複製して差分改訂(v0.4 は変更しない)。冒頭の版記述と改訂履歴、7.1 のツリー、7.3 の fixtures の置き場、7.2 の `tests/e2e/opensearchRequest.spec.ts`、8章 FMOD-P-19 の行への v0.5 追記(確認点5)。新しい FMOD-P の ID は作らない。
- 依存: P5。P7 の code/test レビューとは並行してよい。

#### 5.1 `.claude/rules/e2e-testing.md` の骨子

```markdown
---
paths:
  - "apps/web/**"
---
# E2E テストの実行ルール(Admin View)

## 方針
- 全件(約18分)は通常作業では実行しない。変更範囲に対応する部分だけを実行する。
- マージ前の全件実行は CI(GitHub Actions。Issue #56)の責務。task-workflow の完了チェックリストの対象ではない。
- 影響範囲を限定できない変更(共通基盤)は、エージェントも全件を実行する(下の表)。
- CI の導入前の、マージ前の全件実行の扱い: (確認点 3 の回答を反映)

## 構成
- tests/e2e/admin/<機能>/ … 画面・機能ごと(smoke・shell・dashboard・sources・jobs・documents・opensearch・cross-cutting・api-client)
- tests/e2e/infrastructure/ … E2E の基盤そのもの(モック・未モックのガード・タイムゾーン)
- tests/support/admin/ … Admin 固有。shared/ … アプリ共通(admin・@/admin・/api/admin/v1 に依存しない)。直下 … Vitest の setup・依存ルールのテスト

## コマンド(apps/web で実行)
- 機能: npx playwright test tests/e2e/admin/jobs/
- spec: npx playwright test tests/e2e/admin/jobs/jobDetail.spec.ts
- 1テスト: npx playwright test tests/e2e/admin/jobs/jobDetail.spec.ts:LINE / -g "題名の一部"
- アプリ全体: npx playwright test tests/e2e/admin/
- 全件: npm run test:e2e
- 実行前に件数だけ確かめる: 上の各コマンドに --list

## 変更箇所 → 実行範囲
| 変更箇所 | 実行する E2E |
| src/admin/features/<機能>/** | tests/e2e/admin/<機能>/(jobs の J2 登録結果のリンクを変えたら documents/documentsFromJobDetail.spec.ts も) |
| src/admin/dialogs/** | 使う機能: admin/sources/・admin/jobs/ |
| src/admin/components/**・templates/**・composables/** | 使っている機能のディレクトリ + admin/cross-cutting/。特定できなければ admin/ 全体 |
| src/admin/shell/**・router/** | admin/shell/・admin/cross-cutting/・admin/smoke/ |
| src/admin/queries/** | その query を使う機能。invalidation・polling・queryClient なら admin/ 全体 |
| src/admin/api/**(client・errors・pathParams) | admin/api-client/ + 影響する機能。client・errors なら admin/ 全体 |
| tests/e2e/admin/<機能>/ の spec・Helpers だけ | その spec(Helpers なら機能ディレクトリ) |
| tests/support/admin/fixtures/**・mockApi.ts・apiErrors.ts・screenCases.ts | admin/ 全体 + infrastructure/(fixtures は Vitest も) |
| src/shared/**・src/main.ts・src/admin/app/**・tests/support/shared/**・playwright.config.ts・tests/e2e/globalSetup.ts・vite.config.ts・package.json(依存) | 全件 |
| Vitest だけの変更(*.test.ts・Vitest 用 support) | E2E は不要(npm run test) |
| 迷ったら | 1段広い範囲(機能 → admin/ → 全件) |

## 実行上の注意
- 同時に1本だけ実行する(15173 固定・再利用なし)。15173 が使用中なら止めずに報告する。
- E2E は Docker を使わない。結合テスト(9200・8000・8001)とは別物で、他のコンテナは止めない。
- test-reviewer の変異確認中は E2E・結合テストを回さない。
- 作業記録には、実行した範囲・コマンド・件数・結果と、範囲を選んだ理由(全件を省いた理由)を書く。

## 置き場の規則
- 新しい spec は tests/e2e/admin/<機能>/ に置く。画面をまたぐ確認は cross-cutting/、E2E の基盤の確認は infrastructure/ に置く。
- 機能内の複数の spec が使うヘルパーは <機能>Helpers.ts に置く。機能をまたぐものは tests/support/admin/、アプリに依存しないものは tests/support/shared/ に置く。
```

### P7: レビュー(メインが依頼) → 6章
### P8: タスクレビュー(メインが依頼) → 7章

## 6. レビューフェーズ

| レビュアー | 要否 | 対象 | 理由 |
| --- | --- | --- | --- |
| code-reviewer | 要 | P1〜P4 のコード・設定の変更 | playwright.config・dependencyRules.test.ts、src 約120ファイルの import。誤接続防止(unmockedApi・e2eServer・`LORELEY_DEV_API_TARGET`)の配置変更で安全装置が壊れていないか |
| test-reviewer | 要 | 同上(特に P3 の分割と P5 の件数比較) | 網羅性の維持・独立性・部分実行の正しさ。テストの削除・弱化がないか |
| document-reviewer | 要 | README・`.claude/rules/e2e-testing.md`・module-structure v0.5 | 実体の構成・対応表・設計書の整合 |
| web-ui-reviewer | 不要 | — | 画面の見た目・挙動を変えない(プロダクトコードの変更はコメント1か所のみ)。E2E 全件成功で回帰も確認 |

- 比較基準: P0 の BASE SHA から作業ツリーまでの差分(`agent_tasks/` を除く)。
- 依頼文に入れること: タスク名・`0000`・`0001`・本プラン・各フェーズの作業記録、対象ファイル一覧(`git diff --name-status -M BASE -- apps/web .claude/rules docs`)、rename として読み中身の変更が P-4 の範囲に収まっているかを見ること。
- code-reviewer と test-reviewer は並列に実行可。document-reviewer は P6 完了後(code/test と並行可)。
- E2E 実行の取り決め: 同時に1本、かつメインが E2E を回していないときのみ。test-reviewer の変異確認中はメインも他のレビュアーも E2E・結合テストを回さない。レビュアーは原則 P5 の結果を使い、自分で回すのは spec 単位まで。変異で書き換えたファイルはレビュアーが元に戻し、メインが `git status` で確認。
- 完了条件: 実施したレビューがすべて「指摘なし」か、Critical / Important がすべて解消。
- 指摘への対応: Critical / Important は担当(コード・テストは code-implementer、文書は document-writer、軽微ならメイン)が直し、影響範囲の検証をやり直して同じレビュアーで再レビュー。Suggestion / Nitpick は判断と理由を作業記録に残し、範囲外は申し送り。

## 7. タスクレビューフェーズ(必要)

- 理由: 実装フェーズが複数(P0〜P6)でセッションをまたぐ見込み。要件とプランの乖離、テスト数・網羅性の維持、実行ルールの方針(Q2)を工程全体で確認する。
- 順序: P7 のレビューが完了し(Critical / Important 解消)、作業記録と STATUS.md が最新になってから。
- 渡す文脈: `agent_tasks/20261204_improve_e2e/` 配下すべてと BASE SHA。コード・テスト単体のレビューは前段と重ねない。
- 観点: 完了条件 A1〜A8 が証跡で裏づけられているか、0001 との乖離、範囲外の変更、申し送りの整理。
- 指摘への対応: Critical / Important は差し戻して直し、再度 task-reviewer。「指摘なし」か Critical / Important 解消までタスクを完了としない。

## 8. テスト方針

- 網羅性: `--list` の「describe 階層 › テスト名」多重集合が BASE と一致(P1・P2・P3・P5)。Total・ファイルごとの件数も比較。Vitest 件数一致。本文が変わっていないことはレビューで rename 差分を見て確認。
- 独立性: 共有状態がないことを grep で確認。`fullyParallel` のまま実行。spec 単位・機能単位の単独実行と全件の両方が通る。
- 静的検査: 各フェーズで `npm run typecheck`・`lint`・`format:check`。
- 部分実行: P5 の4ケースを実行し、`admin/` を含む全粒度の選択を `--list` で確認。
- 全件: 1回(P5)。
- `build`・`gen:api:check` は対象外(プロダクトコードと生成物を変えないため。typecheck で代える)。

## 9. リスクと対策

| # | リスク | 対策 |
| --- | --- | --- |
| R1 | 約400か所の import 置換の漏れ・誤置換 | 対照表でスクリプト置換。`vue-tsc -p tsconfig.test.json` で検査。古いパスの grep が0件 |
| R2 | 分割でテストが消える・増える、describe 名が変わる | `--list` 正規化済み一覧の `diff`(多重集合)、ファイルごとの件数と 4.3 を照合 |
| R3 | ヘルパー移動による未使用 import・差異 | lint・typecheck。ヘルパーの中身は変えない(P-4) |
| R4 | shared が admin に依存 | P1 の grep。規則を明文化(P-3) |
| R5 | 全件実行で既存の不安定テストが落ち、再編原因か判断できない | 失敗テストを `--repeat-each` で再実行。再現するものは BASE の worktree で比較。既存の不安定さは記録のみ(#40 対象外)。全件の基準実行(18分)は省く |
| R6 | E2E 同時実行・残プロセスによるポート 15173 の衝突 | 1本ずつ。実行前 `lsof`、後 `ps` で確認。他のプロセス・コンテナは止めない |
| R7 | 変異確認と E2E の同時実行 | P7 の取り決め |
| R8 | git 履歴を追いにくくなる | `git mv`。分割は最大の分割先へ mv してから削る。レビューで `-M` |
| R9 | 他の文書(旧版)に古いパスが残る | 旧版は変更しない慣例。最新版 v0.5 のみ直し、他は申し送り |

- ロールバック: 変更は `apps/web/tests`・`src/**/*.test.ts` の import とコメント・`playwright.config.ts`・文書に限られる。BASE SHA に `git checkout BASE -- apps/web` で戻せる。新規文書は削除。

## 10. 完了チェックリストとの対応

| task-workflow の完了チェックリスト | 本タスクでの対応 |
| --- | --- |
| プランが作業記録として残り、承認を得ている | 0002(本プラン)。承認後に P0 へ |
| すべての作業に作業記録がある | P0〜P6、レビュー、タスクレビュー、指摘対応ごとにメインが作成 |
| 指定されたレビューを実施している | code-reviewer・test-reviewer・document-reviewer・task-reviewer。web-ui-reviewer を省く理由は6章 |
| 未対応事項を最新の作業記録に書いている | 申し送り(README 72行目の v0.2 参照、旧版文書のパス、既存の不安定テスト、`fetchStub` → `apiErrors` の型依存) |
| STATUS.md が最新の作業記録と一致している | 各フェーズ終了時にメインが更新 |
| (追加しない)全件実行 | Q2 によりチェックリストには加えない。本タスクの P5 で1回だけ実行 |

## 11. 未解決事項

- 4.3 の件数は静的に数えた値。P0 の `--list` で確定する(ずれたら P0 の作業記録で表を補正)。
- `--list` が webServer を起動するかは未確認(起動してもポート確認で足りる)。
- 確認点 1〜5 の回答によって、P-1・P-2・ルール文言・P5 の手順・v0.5 の範囲を差し替える。

## ユーザーに確認したい点(承認時。推奨案つき)

1. **実行ルールの置き場**: 推奨は README(正本)+ `.claude/rules/e2e-testing.md`(`paths: apps/web/**`)。代替: (b) README のみ+CLAUDE.md の参照先から指す、(c) rules のみ。
2. **分割後の機能内ヘルパーの置き場**: 推奨は `tests/e2e/admin/<機能>/<機能>Helpers.ts`。代替: `tests/support/admin/<機能>Pages.ts`。
3. **CI(#56)導入までのマージ前の全件実行**: 推奨は、ルールに「マージ前の全件は CI の責務」と書き、CI 導入前は共通基盤の変更(対応表の「全件」の行)のときだけエージェントも全件を実行、それ以外は人の判断。代替: (b) CI 導入まで人が必ず全件を実行と明記、(c) 全件には言及しない。
4. **P5 の `admin/` 全体の確認**: 推奨は選択を `--list` で確認し、実行は全件1回に含める(約17分節約)。代替: `admin/` も別に実行(合計約35分)。
5. **設計書 v0.5 の範囲**: 推奨は 7.1・7.3 に加え、移動で古くなるパス言及(7.2 の1か所と FMOD-P-19 の行の追記)も最小限直す。代替: 7.1・7.3 のみで残りは申し送り。

## 申し送り(範囲外)

README 72行目の設計書 v0.2 参照、旧版設計書に残る古いパス、既存の不安定テスト(#40)、`fetchStub` → `apiErrors` の型の依存。
