# 差分確認と agent-dev-workflow のレビュー

## 実施した作業

- loreley(`12804d3`)と agent-dev-workflow(`f98b0af`、VERSION 0.1.0)の配布対象を比較した。
- agent-dev-workflow の定義・インストーラー・監査 Hook・テストを読んでレビューした。
- scratchpad に作った loreley の clone で、インストールを試した(元のリポジトリは変えていない)。
- agent-dev-workflow のテストを実行した: `python3 -B -m unittest discover -s tests` → 20 件成功。

## 差分

| 区分 | ファイル |
| --- | --- |
| 同一 | `.claude/settings.json`、agents のうち requirements-clarifier / planner / task-reviewer / test-reviewer / tech-advisor / web-researcher / document-reviewer、human-readable-writing の `SKILL.md` |
| 内容が違う(11) | agents の code-implementer / code-reviewer / document-writer / system-designer / web-ui-designer / web-ui-reviewer、`hooks/audit.py`、`rules/task-workflow.md`、skill の `examples.md`、`scripts/new-task.sh`、`scripts/archive_task.sh` |
| loreley だけ(固有。残す) | `rules/e2e-testing.md`、skills の playwright-cli / frontend-design / web-design-guidelines、`scripts/run-*-test.sh`、`scripts/lib/` |

違いの中身:

- 固有の記述を汎用化した(`docs/v0.x/`、`apps/web/`、ポート 9203、`ci-result`、「認証なし」、製品の用語)。これらは `CLAUDE_PROJECT.md` へ移す必要がある。loreley の「MVP は認証なし」は現状と合わず、汎用版で消えるのは正しい。
- `audit.py`: プロンプト本文を既定で保存しなくなった(`AGENT_DEV_WORKFLOW_LOG_PROMPTS=1` で保存)。`_` で始まるディレクトリと symlink をタスクとして扱わない。
- スクリプト: `new-task.sh` が引数を受ける。`archive_task.sh` が symlink と空ディレクトリに対応する。

## レビュー結果

導入を止める不具合は見つからなかった。

| 重要度 | 指摘 | 場所(agent-dev-workflow) |
| --- | --- | --- |
| Important | テストが `"0.1.0"` を直接書いている。README の手順どおり VERSION を上げるとテストが失敗する | `tests/test_workflow.py` の `test_dry_run_and_idempotent_install` |
| Important | 配布していない `readable-code` スキルを参照している。`~/.claude/skills` にも無い(loreley の現行版にも同じ参照がある) | `.claude/agents/code-reviewer.md:21` |
| Suggestion | 機械的な置換で、バッククォートの中が「プロジェクトが指定した…」「プロジェクトのフロントエンド実装ディレクトリ」という実在しないパスのように見える | `system-designer.md`・`web-ui-designer.md`(description、書き込み範囲の表、進め方) |
| Suggestion | 書き込み範囲の表が `docs/ui-design/` を「可」と固定して書いている。冒頭の「プロジェクトの指定を優先」で読み替える必要がある | `web-ui-designer.md`・`system-designer.md` |
| 情報 | 管理ファイルをプロジェクト側で変えると `update.sh` が止まる。上書きや除外の手段はない(設計どおり) | `scripts/deploy.py` |

## 導入の試行結果

- そのまま実行すると、上の 11 ファイルが競合して何も書かずに止まる。
- 11 ファイルを削除してから実行すると成功する。追加で `.gitignore` に 3 行、`CLAUDE.md` に `@CLAUDE_PROJECT.md`、雛形の `CLAUDE_PROJECT.md`、`.agent-dev-workflow.lock.json` ができる。
- loreley の CI は、`.agent-dev-workflow.lock.json` と `.gitignore` を「表にないファイル」と判定し、全件を実行する。

## 未対応事項

- 実際のリポジトリへの導入は未実施(プランの承認待ち)。
