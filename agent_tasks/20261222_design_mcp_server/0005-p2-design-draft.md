# P2: 新規設計書の起草

担当: system-designer。`docs/v0.x/system-design/api/mcp/` に `mcp-server-v0.1.md`(M)・`mcp-server-architecture-v0.1.md`(MA)・`mcp-server-module-structure-v0.1.md`(MM)を新規作成した(未承認の案を含む)。0000 の項目は 3 本に割り当て済み。Issue 本文は未確認。SDK の最新版は調査 2 件で食い違い(2.4.0 を採用し実装開始時に再確認)。

## G1 で確認する案(ID は設計書)

1. Search API を HTTP で呼ぶ(P-20)
2. `apps/mcp` を新設(P-40)
3. `mcp` を 127.0.0.1:8002 に直接 publish、パス `/mcp`(P-23)
4. ステートレス・JSON 応答・公式 SDK `mcp` 2.x(P-21・22)
5. Origin の既定の許可は空、Host はループバック固定(P-24。SD の決定の変更)
6. `query` は必須、空文字は新着一覧(P-1)
7. `limit` 上限 20、`max_length` 上限 15,000(P-3・4)
8. 結果全体 30,000 文字。一覧は件数を減らし `next_offset`、`get_document` はエラー。`list_sources` に `offset`(P-5・6)
9. 業務エラーは `isError`。503 は再試行 1 回までと案内(P-10)
10. 接続 3・読み取り 35・全体 40 秒、再試行なし(P-25)
11. レート制限は同時 4 件のみ(仕様の MUST を厳密には満たさない可能性)、サニタイズ(P-26・9)
12. #111 は本タスク、#131 は実装の前か同時を推奨し必須条件にしない(P-33)
13. 既存設計書の改訂範囲と CLAUDE.md の文面

## 既存文書の改訂案(P4 用。未反映)

- **SD v0.11**: 冒頭・改訂履歴(改訂節と古い記述が残る節)、5.1〜5.4(旧仕様を削除し Search API・MCP 設計書を参照、別コンテナ化)、6.1・6.2(`LORELEY_MCP_ALLOWED_ORIGINS`、既定は空、Host 検証)、6.3・7.3(公開の実態、`mcp`→`api`)、6.5、7.1 の注記、7.2(`mcp` サービス)、11.2 E-16・E-17、11.7 S-1・S-3・S-6、12.1〜12.3 の該当行。7.5・6.4・6.6・14.2 は不変。
- **api-base v0.10**: MCP 同居の記述(位置づけ・0・1・2.1〜2.3・5.4・7・8 章)、9 章の HO-49・73(一部対応)・76・81・94、新規 HO-102 以降(`apps/api` の「将来の mcp」記述、Admin API 文書の同居前提)。
- **search-api v0.4(差分)**: 非信頼テキストに `url`・`path`(#111)、MCP は HTTP で呼ぶ、SAPI-U-8・15・16・18。契約は不変。
- **PD v0.25**: 3 章の図の注記、4 章の表、4.4、4.5、6.1・6.2、7 章、9.1。
- **CLAUDE.md**: アーキテクチャで `api` と `mcp` を分け、参照先に MCP 設計書を追加(実装前の注記の有無も確認)。
- **改訂しない**: Search API のアーキテクチャ・モジュール構成、Admin API の 3 本、indexer・crawler・schema・UI の文書、README・compose・CI(実装時)。

## 次にやること

P3(document-reviewer)。重点: Origin 既定の変更、応答上限と `next_offset`、Admin API への到達防止(MA 5.2)、レート制限の MUST(MA 4.3)。
