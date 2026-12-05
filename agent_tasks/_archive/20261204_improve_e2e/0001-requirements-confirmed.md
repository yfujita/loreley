# 0001 要件確認の結果(確定した要件)

日付: 2026-12-04

## 実施内容

- 要件の実体は GitHub Issue #59「E2Eテスト効率化」(`gh issue view 59` で本文確認)。requirements-clarifier で不明点を洗い出し、ユーザーに Q1〜Q3 を確認した。
- 関連 Issue: #40(not planned でクローズ。安定化・全件高速化は対象外)、#56(GitHub Actions 導入。全件実行・シャーディングは CI 側の役割)。

## ユーザー回答(確定)

- **Q1 tests/support の振り分け**: 全部品を `support/admin/` と `support/shared/` に振り分ける。`src/**/*.test.ts`(約150か所)の import も機械的に修正し、型検査で漏れがないことを確認する。Vitest の setup・依存ルール系テスト(`setup.ts`、`dependencyRules.test.ts`、`dependencyMatrix.test.ts`、`eslintInstance.ts`、`environment.test.ts`)は `tests/support/` 直下に残す(clarifier 案)。
- **Q2 実行ルール**: ユーザー回答「今回の目的は全件実行しないように出来るようにして開発を効率化すること。全件実行は GitHub Actions に任せようと思っている(Issue 56)」。
  - 解釈: ローカル・エージェントの通常作業は、変更の影響範囲に対応する部分実行を基本とする。task-workflow.md の完了チェックリストには「全件実行必須」を追加しない。マージ前の全件実行は CI(#56)の責務とし、ルールにはその旨を書く。
  - 本タスク自体は、再編の正しさ(完了条件「全件実行が成功する」「テスト数・網羅性の維持」)を確認するため、全件実行を1回行う。
  - 置き場(推奨案どおり、ユーザーの明示的な異論なし): 人向けは `apps/web/README.md`、エージェント向けは `.claude/rules/e2e-testing.md`(`paths: apps/web/**`)。**プランで再確認する**。
- **Q3 設計書**: `ui-admin-frontend-module-structure` を v0.5 として差分改訂する(テスト配置 FMOD-P-19 の 7.1 と 7.3 の fixtures 置き場のみ)。document-writer が作成、document-reviewer がレビュー。再編の後のフェーズで行う。

## 推奨案どおり進める事項(ユーザーから異論なし。プランで承認を得る)

1. 配置先: `tests/e2e/admin/{smoke,shell,dashboard,sources,jobs,documents,opensearch,cross-cutting,api-client}/`、`tests/e2e/infrastructure/`(mockApi.spec.ts と smoke.spec.ts のうち基盤確認の4件)、`tests/e2e/globalSetup.ts` は直下に残す。
   - sources: sources.spec.ts 分割分 + sourceForm.spec.ts / jobs: jobs.spec.ts 分割分 / documents: documents.spec.ts 分割分 + documentsFetching.spec.ts / opensearch: opensearch.spec.ts + opensearchRequest.spec.ts / cross-cutting: crossCutting.spec.ts / api-client: apiClient.spec.ts
2. 分割対象は Issue 記載の jobs / sources / documents のみ。dashboard / opensearch / shell は分割しない。分割の区切りは describe または画面単位(詳細はプラン)。
3. 部分実行は Playwright 標準(パス指定・`-g`)のみ。projects 分割・新規 npm script は足さない。globalSetup / webServer はそのまま。
4. テスト数の確認: 再編前後で `npx playwright test --list` の件数と「describe 階層+テスト名」の集合を比較。Vitest 件数(`npm run test`)も維持確認。
5. 部分実行の確認: admin/ 全体、機能ディレクトリ(分割した spec を含むもの)、infrastructure/、spec 単位、`-g` を各1回。その後に全件を1回。
6. パス参照の追従: `dependencyRules.test.ts:997`、`src/**/*.test.ts` のコメント、`screenCases.ts:1`、`playwright.config.ts`、README の該当箇所。
7. 移動は `git mv`。

## スコープ外・前提

- 将来アプリ用の空ディレクトリ・設定は作らない。全件高速化、不安定テスト修正、ビルド成果物配信、GitHub Actions 導入、シャーディングは対象外。
- 結合テスト(`tests/integration/`)は対象外。README 72行目の v0.2 参照の古さは範囲外(申し送りのみ)。
- プロダクト機能は変更しない。既存テストケースは削除しない。実行順序依存を作らない。並列実行(`fullyParallel`)を維持。API モック・実環境誤接続防止(`LORELEY_DEV_API_TARGET`、unmockedApi)を維持。

## 未対応事項・次のアクション

- planner で作業プランを作成し、ユーザー承認を得る(0002-work-plan.md)。プランには、レビュー計画(code-reviewer / test-reviewer / document-reviewer / task-reviewer の要否)と、Docker・ポート競合を伴わない旨の確認を含める。
