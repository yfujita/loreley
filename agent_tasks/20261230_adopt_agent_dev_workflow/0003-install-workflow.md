# agent-dev-workflow の導入

## ユーザーの回答(2026-12-30)

「agent-dev-workflowは修正した。プロンプト本文はログ保存する。lockファイルだけの変更はCIが実行しないようにする」。
0002 の案 1 はユーザーが実施し(`59b37b6`)、案 2・3 は推奨どおり。これを受けて 0002 を実施した。

## 実施した作業

- 配布元の修正を確認した(0001 の指摘 3 件が直っている。テスト 20 件成功)。
- ブランチ `chore/adopt-agent-dev-workflow` で、固有情報を `CLAUDE_PROJECT.md` に移し、共通の 19 ファイルと `CLAUDE.md` を削除して `install.sh` を実行した(導入元 `59b37b6`、VERSION 0.1.0)。
- `.claude/settings.json` の `env` に `AGENT_DEV_WORKFLOW_LOG_PROMPTS=1` を追加した。
- `.agent-dev-workflow.lock.json` を CI の「テストを実行しない」規則に追加した(`ci_changes.py`・テスト・README の表)。
- `.gitignore` の `audit/` を削除し、インストーラーが足した 2 つのパスにまとめた。

## 検証

- 配布対象は配布元と一致。`update.sh --dry-run` は変更なし。
- `python3 -B -m unittest discover -s .github/scripts`: 173 件成功。
- scratchpad のコピーで `new-task.sh`・`archive_task.sh -n`・監査 Hook(本文の保存)を確認した。

## レビュー

| レビュアー | 指摘 | 対応 |
| --- | --- | --- |
| code-reviewer | Nitpick: 規則の行が長い | 分割した |
| test-reviewer | Important: 除外しすぎを検出するテストがない | 負のケース 7 件を追加した(指摘の変異を検出できることはレビュアーがコピーで確認) |
| document-reviewer | Suggestion 2・Nitpick 1(固有情報の欠落はなし) | 3 件とも反映した |

task-reviewer は 0002 のとおり省略した。

## 未対応事項

- 新しいセッションで、エージェントと Hook が認識されること(`events.jsonl` に `prompt` が入ること)は未確認。
