# 0011 P7 文書

## 実施

- README(`apps/mcp`・`tests/integration/mcp` は新規。ルート・`deploy/compose`・`apps/api` は更新)、`CLAUDE.md` の「未実装」、`tests/integration/api/README.md` の「3 つの結合テスト」。
- `apps/api` の「MCP が同居する」前提の記述(HO-102 の (1)(2))。`ruff check` とアーキテクチャのテストをメインで再実行。全件(5193 passed)は実装担当の報告。
- 設計書: 実装との差分、U-1〜U-5、HO-92(対応済み)・HO-102(一部対応)、MCP の「未実装」の記述、参照の v0.2 化。

## ユーザー未確認の「案」(P8 の対話確認のときに確認する。推奨は現状のまま)

1. 400・404 は `code` まで見て分け、想定と違うものは「想定外のエラー」にする。
2. `details` のない 400 のエラー文は `Invalid arguments.`。
3. 未知の引数のエラー文は `Invalid arguments: unknown argument.`。

## 未対応

- `admin-api-module-structure-v0.4.md` の同居前提の記述(HO-102 の (3)。次の改訂で直す)。
- README に残る古い版の参照(`deploy/compose/README.md` の `api-base-design-v0.7.md`、`apps/api/README.md` の Admin・Search API の設計書)。本タスクの範囲外。
- README の「クライアントの版は試作で確認」「`up -d --build` は未実施」は、P8 の後に直す。
