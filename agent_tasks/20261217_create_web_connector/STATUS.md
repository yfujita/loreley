# タスク状態

## 基本情報

- 状態: in_progress
- 現在工程: 実装(0027)の PR-1(Crawler・Indexer)は PR #123(https://github.com/yfujita/loreley/pull/123)を作成し、CI は全ジョブ成功(2026-12-18)。ユーザーのレビューとマージ待ち。ブランチ `feat/web-connector`
- 最終更新: 2026-12-18
- 最新作業記録: 0034-pr123-external-review.md(外部レビューの指摘 4 件に対応)

## 現在の状況

- 要件・調査・設計は完了(設計 PR #122 は 2026-12-18 にマージ済み)。実装の再プラン 0027 はユーザー承認済み。G0・R7 のゲートは通過(0028)
- PR-1 の範囲(P1-1〜P1-11、V1a、V1)は完了(0029〜0033)。Crawler 単体 5706 passed、Crawler IT 40 passed
- 実装中のユーザー回答は 0031・0032

## 次のアクション

1. ユーザーが PR-1 をレビューしてマージする(マージの前に、下の「ユーザー判断待ち」を確認する)
2. main から `feat/web-connector-admin` を切り、P2-1(Admin View)→ P2-2(Admin API のテストと Playwright)→ V1(code・test・web-ui reviewer)→ V2(PR-2)(0027)
3. T1(task-reviewer)→ 完了チェックリスト

## 未解決事項

- 完了報告で伝える: 依存の版のずれ(Crawler は urllib3 2.8.1・lxml 6.2.1、Indexer・api は 2.8.0・6.1.3。上げる場合は別 Issue)、I-49(登録されていない connector_type の PUT が 500。別 Issue の候補)
- PR-2 で直す: `apps/web/src/admin/features/sources/form/fromSettings.test.ts:256`、README の「Admin View は Web に未対応」
- デプロイの順序: Indexer を先に、戻すときは Crawler を先に
- 既存の compose 環境は、更新時に `docker compose down` が必要(ユーザーの手元の停止中の開発スタックも)
- 未確認事項は 0033 の「検証」と追補 18 章

## ユーザー判断待ち

- 追補 `connector-web-v0.5.md` 17.3 の CW-P-62〜78(実装で決めた細部)の承認。以前の回答が対象にするのは URL の細部だけで、ほかは「PR-1 のマージで承認する」方法の提案(未回答)
- 追補の形(v0.4 を書き換えず v0.5 を組で読む)でよいか
