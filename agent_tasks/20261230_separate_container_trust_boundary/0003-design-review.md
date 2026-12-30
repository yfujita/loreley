# 0003 設計レビュー(document-reviewer)と対応

| 指摘 | 対応 |
| --- | --- |
| Critical: 公開している `mcp` にブラウザがアクセスすると Cookie が届く(ポートは区別されない) | 文書で対応。9.4 に「公開時の MCP は別ホスト名、同じならプロキシで Cookie を落とし Set-Cookie を隠して CSP sandbox」、ローカル構成は残るリスク、9.3 は「通常の経路では通らない」に限定。MCP の公開方式の変更はアーキテクチャ変更なので行わず、PR に書く |
| Important: `frontend` 内の能動的な中間者攻撃 | `chat`・`mcp` に `cap_drop: [NET_RAW]` と `security_opt: no-new-privileges:true` を追加(P10 の例外)。静的検査を足す |
| Suggestion: `@chat_unavailable` の `default_type` と `add_header ... always` | 反映 |
| Suggestion: 「Cookie に載せるとどの API でも 401」が不正確 | 反映 |

- 再レビューはしない: 追加はレビュー指摘の提案そのもので、最後の文書レビューで実装との一致を確認する。
- 実装は、契約が変わらないので設計書の反映と並行して進める。
