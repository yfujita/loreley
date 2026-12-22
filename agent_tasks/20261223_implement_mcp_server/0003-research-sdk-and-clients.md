# 0003 P1 調査(SDK・仕様とクライアント)

## 根拠ファイル

- `research/sdk-and-spec-update.md`
- `research/clients-verification.md`

## 要約

- `mcp` の最新は 2.4.0、仕様は 2026-07-28。設計の前提は変わらないので、ユーザー確認は不要。
- U-1: `mcp>=2.4,<3`。U-2: `ttlMs=0`・`cacheScope="private"` の SDK 既定値をそのまま使う(P2 の応答で確定)。
- 未知の引数は SDK の既定で黙って無視される。第一候補は `MCPServer.call_tool` の上書きで `ToolError`(P2 で実測)。
- `mcp.*` を ERROR に固定しても `logger.exception` のトレースバックは出る。`sse_starlette.sse` は DEBUG で SSE の中身を出すので、固定の対象に足す方向(設計書レビューの結果と合わせて反映)。
- Claude Code は `--strict-mcp-config --mcp-config`、`ENABLE_CLAUDEAI_MCP_SERVERS=false`、`--tools ""`、`--setting-sources project,local`、`--settings '{"disableAllHooks": true}'`、空ディレクトリを使う案(未実行。`system/init` で確認する)。
- Inspector 2.20.0 は `--protocol-era legacy|modern`。手元の Node 25.2.1 は要件外なので、常用の版を切り替えずに要件を満たす版を一時的に使う。
- V-6 は「ファイル保存に回らない」と「25,000 トークン以内」を分けて測る。指示文の確認の「別の Tool」は、3 Tool のどれかにする。

## 次にやること

MA v0.2 のレビュー結果を反映し、P2 の検証に進む。
