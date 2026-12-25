# D2 の追加確認の回答

2026-12-25、`0011` の 7 件と `0012` の 8 件目への回答。

| # | 回答 |
|---|------|
| 1, 2, 5, 6, 7, 8 | 推奨通り(確定) |
| 3 | 推奨(Chat Completions)を不採用。「Responses API を使ってみよう」 |
| 4 | 推奨(Host の書き換え)を不採用。`mcp` の許可リストにコンテナ名を足す(MCP の設計とコードを変更する) |

## 影響

- 3: Responses API の仕様の追加調査が必要(出力先 `research/responses-api.md`)。調査後に設計へ反映する。
- 4: MCP の設計書の改訂(D3)と `apps/mcp`・Compose の変更(I2)がプランの対象に加わる(`0003` 3 章の「`mcp` は変えない」を置き換える)。

## 次にやること

調査 → system-designer の反映 → document-reviewer の確認 → D3。
