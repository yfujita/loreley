# タスク状態

## 基本情報

- 状態: in_progress
- 現在工程: PR-2 の V1(レビュー)。P2-1・P2-2 は完了。code-reviewer の指摘(Critical・Important なし)は対応済み。test-reviewer と web-ui-reviewer を実施する。ブランチ `feat/web-connector-admin`(比較基準 `a8e556f`)
- 最終更新: 2026-12-19
- 最新作業記録: 0037-p2-2-tests-and-code-review.md

## 現在の状況

- 要件・調査・設計・PR-1(Crawler・Indexer)は完了。設計 PR #122 と PR #123 はマージ済み
- 追補の CW-P-62〜78 と追補の形は、PR #123 のマージで承認された扱い(0035)
- PR-2 の比較基準は `a8e556f`

## 次のアクション

1. V1(test・web-ui reviewer)→ 指摘への対応 → V2(PR-2)(0027)
2. T1(task-reviewer)→ 完了チェックリスト

## 未解決事項

- 完了報告で伝える: 依存の版のずれ(Crawler は urllib3 2.8.1・lxml 6.2.1、Indexer・api は 2.8.0・6.1.3。上げる場合は別 Issue)、I-49(登録されていない connector_type の PUT が 500。別 Issue の候補)
- PR-2 で直す: `apps/web/src/admin/features/sources/form/fromSettings.test.ts:256`、追補 v0.5 の「承認待ち」の表記
- デプロイの順序: Indexer を先に、戻すときは Crawler を先に
- 既存の compose 環境は、更新時に `docker compose down` が必要(ユーザーの手元の停止中の開発スタックも)
- 未確認事項は 0033 の「検証」と追補 18 章

## ユーザー判断待ち

なし
