# D3 残りの設計書と既存設計書の改訂

## 実施した作業

`system-designer` が作成・改訂した。当初の改訂版が差分版だったため、直前版が全文版の 4 文書は全文版に作り直した。

- 新規: `system-design/ui-chat/ui-chat-frontend-v0.1.md`、`system-design/api/chat/chat-api-module-structure-v0.1.md`
- 改訂(全文版): `product-design-v0.26.md`、`system-design-v0.12.md`、`api-base-design-v0.11.md`、`mcp-server-architecture-v0.3.md`
- 改訂(差分版の系列): `ui-search-functions-v0.3.md`、`ui-search-frontend-v0.3.md`
- D2 の 3 文書も修正(0015 の R-1・R-2、0016 の契約の不足)

## G2 で確認する案

1. LLM の配信 1 イベントの上限を 1 MiB → 20 MiB(確定値の変更)
2. ロゴ・画像・リンク判定などを `search/` から `shared/` へ移す(確定済みの置き場の変更)
3. Chat View を MVP の範囲と受け入れ基準に入れる
4. CSP の確認を `admin-real-backend` に相乗りさせる
5. API の型を手書きにする
6. 契約の不足 4 点の扱い(`0016`)
7. 動作を保証する接続先は OpenAI だけ
8. `mcp` の許可リストに固定値 `mcp:8003`
9. 画面の 7 案(`0016`)
10. `CLAUDE.md`・`.claude/rules/e2e-testing.md` の文面案

## 未解決事項

- Admin View の機能設計の古い版に「Chat View は将来拡張」が残る(対象外。CF 7 章に優先関係を記載)。

## 次にやること

document-reviewer のレビュー → G2 → D4。
