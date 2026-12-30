# Claude Code 開発ワークフロー

## プロジェクト固有情報

@CLAUDE_PROJECT.md

## 参照先

- タスク管理: `agent_tasks/`（`scripts/new-task.sh [タスク名]` で作成）
- 共通ワークフロー: `.claude/rules/task-workflow.md`

## ワークフローの運用

- 要件はユーザーが記載し、プランはユーザーの承認を得てから実施する。
- メインエージェントが工程を管理し、サブエージェントが専門作業を行う。
- 作業記録と STATUS.md の更新はメインエージェントが担当する。
- 監査ログは `.claude/audit/` または `agent_tasks/{タスク名}/audit/` に生成される。Git に追加しない。
- 人間向けの文書を明示的に求められた場合は `human-readable-writing` スキルを利用する。
