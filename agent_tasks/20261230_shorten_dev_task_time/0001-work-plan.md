# 作業プラン

ユーザーの指示(「本タスクはユーザー承認不要」)により、承認を待たずに実施する。planner は使わず、メインエージェントが作成した(変更は指示文書だけで、方針は Issue とレビューコメントで決まっているため)。

## 切り分け

| 項目 | 反映先 |
| --- | --- |
| E2E のローカル実行範囲、`src/shared` の扱い、`account/`・`users/` の記載漏れ、結合テストの範囲 | Loreley(`.claude/rules/e2e-testing.md`、`apps/web/README.md`、`CLAUDE_PROJECT.md`) |
| 再検証の基準、ユーザーに確認する判断、設計の確認の順序、タスク分割、軽微なタスクの簡易な進め方、回答待ち中の作業継続 | agent-dev-workflow(`task-workflow.md`、エージェント定義)→ `update.sh` で反映 |

## 対象外

- 効果の計測(レビューコメントの追加候補)。改善後の実タスクがないと測れない。
- CI の変更。Web の `.md` 以外の変更は、すでに E2E 全件が選ばれる(`.github/scripts/ci_changes.py` の `RULES`)。

## 検証とレビュー

- agent-dev-workflow の単体テスト、`update.sh --dry-run` と適用
- `apps/web` の `format:check`、E2E の指定パスが実在することを `--list` で確認
- `document-reviewer` で両リポジトリの差分をレビュー(コードの変更はないので code/test レビューと task-reviewer は省略)
- PR を2件作り、CI を確認する。マージはユーザー
