# 0010 PR #61 のレビュー指摘への対応

日付: 2026-12-04
担当: メイン

## レビュー結果(PR #61、コミット `d7a55a7`。条件付き承認 A−。Critical 0・Important 1・Suggestion 2・Nitpick 1)

| 指摘 | 判断・対応 |
| --- | --- |
| Important I-1: `src/admin/router/**` の変更時の実行範囲が `shell/`・`cross-cutting/`・`smoke/` だけで、狭い | **妥当。対応**。`router/` には `scroll.ts` などがあり、URL と表示の同期・遷移・スクロールの検査が、各機能の spec(`documents/documentsUrlSync.spec.ts`・`documentsFromJobDetail.spec.ts`、`jobs/jobPathNormalization.spec.ts`、`dashboard/dashboard.spec.ts`)にもある。README の `shell/**`・`router/**` の1行を分離し、`router/**` は `admin/` 全体にした。rules の抜粋には `shell/router` の行がなく(README を読む旨の注記のみ)、変更なし |
| Suggestion S-1: `package-lock.json` も全件の対象に | **妥当。対応**。README の「全件」の行と、rules の抜粋の依存の記述に `package-lock.json` を追加 |
| Suggestion S-2: `shared/` から `admin/` への依存を機械的に禁止する | 対応しない(レビューも今回は不要としている)。既存の申し送りのまま(0009) |
| Nitpick N-1: README:72 の「projects はない」が不正確(`chromium` の project がある) | **妥当。対応**。「機能単位の projects や専用の npm script は追加していない。`playwright.config.ts` の project は `chromium` のみ」に変更 |

- 全件実行の不安定・CI の実行戦略・依存ルールの機械的検査は、今回の PR で追加対応しない(レビューも同意)。

## 変更したファイル

- `apps/web/README.md`(表の行の分離、全件の行、「projects」の記述)
- `.claude/rules/e2e-testing.md`(全件の行の依存の記述)
- `agent_tasks/20261204_improve_e2e/0010-pr61-review-fixes.md`(本書)、`STATUS.md`
- 文書のみの変更。コード・テストは変更していない(`prettier --check` 成功。E2E・Vitest は、コードを変えていないため再実行しない)

## 未対応事項・次のアクション

- 申し送りは 0009 のとおり(変更なし)
- PR #61 への push 後は、ユーザーのマージ判断を待つ
