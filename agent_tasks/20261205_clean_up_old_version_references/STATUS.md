# タスク状態

## 基本情報

- 状態: in_progress
- 現在工程: PR-2 の code-reviewer の指摘に対応済み。PR-2 作成
- 最終更新: 2026-12-06
- 最新作業記録: 0007-pr2-review-and-fixes.md

## 現在の状況

PR-1(#86。decisions v0.5 と test-results の追記)はマージ済み(main `81c4a62`)。PR-2 のブランチ `docs/issue-48-update-version-refs` で、旧版参照 32 ファイル・63 行を最新版に直し(code-reviewer の指摘で 1 行追加。0007)、機械検査(版の文字列だけの差分)とローカル検証(web の lint・format・依存ルールのテスト、indexer の ruff・pytest、IT の ruff・collect-only)が通った(0006)。比較基準 SHA は `81c4a62`。

## 次のアクション

1. PR-2 作成 → `ci-result`(E2E・IT が動く)→ ユーザーがマージ
3. task-reviewer(8 章)→ 完了記録・STATUS を done(0002 のフェーズ 7)

## 未解決事項

- **ユーザーへ報告**: `apps/indexer/README.md` L3・L159 は直していない(本文 L227・L245 が v0.9 の前提のため。0003 の 1 章)。README 全体の見直しは別途
- 範囲外の持ち越し: 0006 の 3 章、0007 の 4 章(`apps/crawler/README.md:248`・`:205`・`:397`、`apps/api/README.md:5`)、0002 の 10 章(docs 内の相互参照〔#39 の A-16〕、`setup.ts`・`playwright.config.ts:5`、`tests/integration/indexer/samples/README.md` の format など)

## ユーザー判断待ち

- なし
