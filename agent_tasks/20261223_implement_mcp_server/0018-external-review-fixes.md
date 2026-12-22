# 0018 PR #141 の外部レビューの指摘対応

ユーザーが示したレビュー(95 点。Important 1・Suggestion 1)は、どちらも妥当なので対応した(2026-12-23)。

- I-01: `LORELEY_MCP_HOST` が空・空白だけのときは起動失敗にする(`host_empty`)。テストを足し、MA 6 章に書いた。
- S-01: 結合テストの後片付けの対象には、データソースの作成に成功した ID だけを登録する。

検証: `apps/mcp` の ruff と pytest(275 passed)、`scripts/run-mcp-integration-test.sh`(21 passed)。数行の修正なので、サブエージェントのレビューは省いた。

## 対象外で気づいた点

`apps/api`・`apps/crawler` の設定にも同じ `host: str = "127.0.0.1"` がある(空の値の扱いは未確認)。本タスクでは変えていない。
