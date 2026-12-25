# Responses API と mcp 許可リストの反映

## 実施した作業

- 調査 `research/responses-api.md`(web-researcher。RESEARCH_COMPLETED)。
- `system-designer` が D2 の 3 文書に反映した。

## G2 で確認する案

1. 動作を保証する接続先(推奨: OpenAI だけ。Ollama・vLLM は未確認と README に書く)
2. `mcp` の許可リストへの足し方(推奨: 固定値 `mcp:8003` を 1 つ足す。代案: 環境変数で追加)

## 影響

- `apps/mcp` の変更(定数・コメント・単体テスト・結合テスト)が I2 に加わる。
- Responses API の実際の挙動は I6 まで確かめられない(`0005`)。
- D3 で MCP の設計書を改訂する。

## 次にやること

document-reviewer の確認と、D3 の画面設計(web-ui-designer)を並行する。
