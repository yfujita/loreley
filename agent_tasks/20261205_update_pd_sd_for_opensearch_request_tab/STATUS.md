# タスク状態

## 基本情報

- 状態: done
- 現在工程: 完了(PR #90 のマージ待ち)
- 最終更新: 2026-12-06
- 最新作業記録: 0008-task-review-and-pr.md

## 現在の状況

プラン(0002)に沿って、PD v0.21・SD v0.10・API 基本設計 v0.7 を作成し、document-reviewer(再レビューで Critical・Important なし)と task-reviewer の指摘に対応した(0003〜0008)。ブランチ `docs/issue-49-pd-sd-opensearch-request`、PR #90(`closes #49`)を作成済み。開始時点の main は 498390a2f1a3173134f33449a06047e8da0b40c3。task-reviewer の指摘で、docs の外の `api-base-design-v0.6.md` 参照 5 か所(README・テストの docstring)を v0.7 に直した(ユーザー確認済み。0008)。PR #90 の `ci-result` は、v0.6 参照の追従を含む最新のコミット(b958d4b)でも成功した(2026-12-06)。ユーザーが内容に問題ないことを確認し、状態を `done` にしてこの PR に含めることを指示した(2026-12-06)。

## 次のアクション

1. ユーザーが PR #90 をマージする(エージェントはマージしない)

## 未解決事項

- docs 内の旧版参照(B・C・D・E・F・機能設計・画面仕様・crawler・indexer 系)は、各文書の次の改訂で追従する
- 機能設計 v0.4 の 6.1・AF-U-2 は古いまま。機能設計の次の改訂で追従する
- HO-6 の残り(AF-18 Loreley ダッシュボード、AF-3 `rewrite_mode` の画面指定)は別タスク
- SD §12.5 は未決のまま(中継経路の一覧、起動順・healthcheck の定義)。突合の旧方針(§3.6 ほか)と HO-2〜4 も SD v0.10 では変えていない
- `/healthz` の 2xx だけの判定(BAPI-P-13)は承認済みの案で、確定ではない

## ユーザー判断待ち

- PR #90 のマージ
