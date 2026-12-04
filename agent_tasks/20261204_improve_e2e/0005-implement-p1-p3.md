# 0005 P1〜P3: support の振り分け・spec の移動・spec の分割

日付: 2026-12-04
担当: code-implementer(実施)、メイン(報告に頼らず検証を再実行)
ブランチ: `improve-e2e-structure`(BASE `d2681dca964a06f8c2833eb319388694b62a0ef1`)。コミットなし。

## 実施内容

- **P1**: `tests/support` を 0002 の 4.1 の表どおりに `git mv`。`admin/`(11ファイル+`admin/fixtures/`)、`shared/`(8ファイル。`unmockedApi.test.ts` を含む)、直下に `setup.ts`・`dependencyRules.test.ts`・`dependencyMatrix.test.ts`・`eslintInstance.ts`・`environment.test.ts` を残した。`src/**`・`tests/e2e/**`・`playwright.config.ts` の import を、対照表によるスクリプト(scratchpad の `p1_replace.py`。リポジトリには残していない)で機械的に置換(131ファイル)。手で直したのは `fixtures.test.ts` の相対パス(`../../../../src`)、`environment.test.ts` の import、`dependencyRules.test.ts` の :658・:996 の文字列。折り返しが生じた6ファイルは prettier で整形。
- **P2**: spec を 0002 の 4.2 と 0003 の訂正どおりに移動。`smoke.spec.ts` は `infrastructure/smoke.spec.ts`(5件)と新規 `admin/smoke/smoke.spec.ts`(1件)に分離(不要になった import は削除、ヘッダーコメントを分担に合わせて更新)。`dependencyRules.test.ts:997` を `tests/e2e/admin/shell/shell.spec.ts` に直した。
- **P3**: jobs(9ファイル)・sources(8)・documents(7)を describe 単位で分割(scratchpad の `split.cjs` で、TypeScript の AST からトップレベルの文を取り出して機械的に振り分け)。元ファイルは、件数が最大の分割先へ `git mv` してから書き直した(`jobs.spec.ts` → `jobsList.spec.ts`、`sources.spec.ts` → `sourceDetailRefresh.spec.ts`、`documents.spec.ts` → `documentsUrlSync.spec.ts`)。2ファイル以上が使うヘルパーだけを `jobsHelpers.ts`・`sourcesHelpers.ts`・`documentsHelpers.ts` に置いた。

## 判断・設計上の理由(プランから外れた点)

1. **Helpers に置いた定数7つを `satisfies` に変更**(`LIST`・`CANCEL_JOB_3`・`SOURCE_KEY`・`CRAWL_JOBS`・`DELETE_JOBS`・`DETAIL`・`DOCS`)。元の `const DOCS: ApiRouteKey = '…'` は同一ファイル内では代入時の型の絞り込みが効き、`[DOCS]: (request) => …` の `request` の型が推論されていた。import すると宣言型(`ApiRouteKey` 全体)に広がり、`implicitly has an 'any' type` の型エラーになる。`export const X = '…' satisfies ApiRouteKey` にすると、リテラル型を保って同じ推論になる。値・テスト本文は変えていない。P-4(中身を変えない)の厳密な読みからは外れるが、型検査に必要な最小の変更として承認する。各 Helpers のヘッダーに理由を記載済み。
2. **`// ── J2 ──…` などの区切り線コメントを削除**(分割後は意味を持たないため)。
3. **ヘルパーの置き場**: 0002 の 4.3 では Helpers 候補だった jobs の `queryOf`・`lastListQuery`、documents の `sourceField` は、2ファイル以上から使われていなかったため、使うファイル内に置いた(分割の規則どおり)。
4. **shared の独立性**: `from '(\.\./admin|@/admin)'` は0件。`/api/admin/v1` は `shared/unmockedApi.test.ts` のサンプル URL のみ、`/admin/` は `shared/e2eServer.ts` の `E2E_BASE_URL`(実行環境の設定値)のみ。0003 の P-3 の緩和どおり許容。
5. サブエージェントが新規ファイルに `git add -N .`(intent-to-add)を実行した。インデックスに空の追加エントリが入るだけで、コミットはしていない。

## 検証(メインが再実行して確認)

- E2E `--list`: **729 tests in 35 files**。正規化済み一覧は P0 と `diff` が空で、`sha256` も同一(`0a8d8c66…a7586`)。
- ファイルごとの件数は 0002 の 4.3 の表と一致: jobs 39/11/27/6/10/19/12/10/5(計139)、sources 8/17/5/10/12/18/12/6(計88)+sourceForm 28、documents 10/13/8/11/4/11/3(計60)+documentsFetching 16、`admin/smoke` 1、`infrastructure` smoke 5 + mockApi 9。
- `npm run typecheck`・`lint`・`format:check`: 成功。
- Vitest: **190 files / 3151 tests passed**(基準と同じ)。
- 分割元のファイルは残っていない。元の describe(jobs 13・sources 8・documents 10)は、分割後ファイルに完全一致で含まれる(実施者が prettier 後の元ファイルと比較)。共有状態の grep(`let`・`var`・各種 hook・`test.use`・`describe.configure/serial`)は分割後の spec・Helpers で0件。
- 実施者が分割した3機能から spec を1本ずつ単独実行(`jobDetailPolling` 6、`sourcesList` 8、`documentsReadOnly` 3、smoke 2ファイル 計6)し、すべて成功。終了後にプロセス残りなし。

## 変更ファイル

- `apps/web/tests/support/`(`admin/`・`admin/fixtures/`・`shared/` への移動と、`environment.test.ts`・`dependencyRules.test.ts` の編集)
- `apps/web/tests/e2e/`(13 spec の移動・分割、新規 `admin/smoke/smoke.spec.ts` と Helpers 3本)
- `apps/web/src/**/*.test.ts` ほか(support の import の置換)、`apps/web/playwright.config.ts`
- `git diff --stat -M HEAD -- apps/web`: 187 files changed(rename 検出あり)

## 未対応事項・次のアクション

- P4(コメント中のパスの追従)・P5(部分実行・件数比較)はメインが実施(0006)
- 分割後の spec の import 順は、元の順(admin と shared の混在)のまま。lint 違反なし。整理はスコープ外
