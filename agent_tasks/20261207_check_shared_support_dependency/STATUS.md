# タスク状態

## 基本情報

- 状態: done
- 現在工程: 完了(PR #104 のマージ待ち)
- 最終更新: 2026-12-08
- 最新作業記録: 0008-pr-review-response.md

## 現在の状況

`apps/web/tests/support/shared/` から admin への依存を ESLint の専用ゾーン `tests-support-shared` と回帰テスト(`dependencyRules.test.ts`)で検査するようにした。設計書 module-structure v0.8 と `apps/web/README.md` に検査の内容と例外を記載した。要件確認(0001)・プラン(0002。2026-12-07 承認)・設計書(0003)・実装(0004)・コード/テストレビュー(0005)・タスクレビュー(0006)・PR と CI(0007)を完了した。PR #104 の外部レビュー(97/100・マージ可能)の Nitpick-1(設計書 2.4 の「未実装」の記述)を直し、Suggestion-1(正規表現の共通化)は Search View の依存ルールを足すときまで保留した(0008)。作業ブランチは `task/check-shared-support-dependency`。

## 次のアクション

1. PR #104(https://github.com/yfujita/loreley/pull/104)をマージする(ユーザー)

## 未解決事項

- Suggestion-1(admin への相対 import のパターンの共通化)は、Search View の依存ルールを足すときに検討する(0008)
- 対応しないと判断した Nitpick 2 件と、E・A の版参照を v0.7 のままにした判断は 0007 に記録

## ユーザー判断待ち

- PR #104 のマージ
