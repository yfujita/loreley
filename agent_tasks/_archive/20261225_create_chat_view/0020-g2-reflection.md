# G2 の回答の反映と確認レビュー

## 実施したこと

- `system-designer`: G2 の回答(`0019`)を設計書へ反映。許可する Host はアプリの `LORELEY_MCP_ALLOWED_HOSTS`(既定は空。固定のループバックに加える)と、compose の `MCP_ALLOWED_HOSTS`(既定 `mcp:8003`)
- `document-reviewer`: 差分の確認レビュー。Critical 0、Important 3、Suggestion 4
- 反映: I-1(応答の合計の数え方)、I-2(許可 Host に足してよい名前)、S-1〜S-3 は `system-designer`。I-3(画面の「案」の表記)、S-4 は `web-ui-designer`
- 反映後の再レビューはしていない

## 判断

- 応答の合計の上限は、受信した応答本文の合計バイト数(SSE・JSON の形式を含む)と定義した

## 未決(ユーザー判断待ち)

- 応答の合計の上限(D2-8 の確定値 20 MiB)。推定では 6〜7 万トークンで達する(実測ではない)。推奨は 64 MiB。1 イベントの上限 20 MiB は承認済みで変えない
