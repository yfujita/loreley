# タスク状態

## 基本情報

- 状態: in_progress
- 現在工程: 実装(0027)の PR-2(Admin View と Admin API のテスト)の P2-1。PR-1(PR #123)は 2026-12-18 にマージ済み。ブランチ `feat/web-connector-admin`(main の `a8e556f` から)
- 最終更新: 2026-12-18
- 最新作業記録: 0035-pr1-merged-and-approval.md

## 現在の状況

- 要件・調査・設計・PR-1(Crawler・Indexer)は完了。設計 PR #122 と PR #123 はマージ済み
- 追補の CW-P-62〜78 と追補の形は、PR #123 のマージで承認された扱い(0035)
- PR-2 の比較基準は `a8e556f`

## 次のアクション

1. P2-1(Admin View)→ P2-2(Admin API のテストと Playwright)→ V1(code・test・web-ui reviewer)→ V2(PR-2)(0027)
2. T1(task-reviewer)→ 完了チェックリスト

## 未解決事項

- 完了報告で伝える: 依存の版のずれ(Crawler は urllib3 2.8.1・lxml 6.2.1、Indexer・api は 2.8.0・6.1.3。上げる場合は別 Issue)、I-49(登録されていない connector_type の PUT が 500。別 Issue の候補)
- PR-2 で直す: `apps/web/src/admin/features/sources/form/fromSettings.test.ts:256`、`README.md:57` と `apps/crawler/README.md:406` の「Admin View は Web に未対応」、追補 v0.5 の「承認待ち」の表記
- デプロイの順序: Indexer を先に、戻すときは Crawler を先に
- 既存の compose 環境は、更新時に `docker compose down` が必要(ユーザーの手元の停止中の開発スタックも)
- 未確認事項は 0033 の「検証」と追補 18 章

## ユーザー判断待ち

なし
