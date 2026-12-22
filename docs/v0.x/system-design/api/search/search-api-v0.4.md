# Search API 仕様書 v0.4(差分版: MCP Server の設計への追従と、非信頼テキストの対象の追加)

- 版: v0.4(**差分版**。v0.3 に対する変更だけを書く。記載のない事項・節・ID は `search-api-v0.3.md`、そこにもなければ `search-api-v0.2.md` のまま。読む順は v0.2 → v0.3 → v0.4)
- 更新日: 2026-12-23(同一 v0.4 内の更新。v0.4 の作成は 2026-12-22)
- 前版: `search-api-v0.3.md`(変更しない)
- 状態: 設計文書だけの改訂。改訂の範囲はユーザーが承認した(2026-12-22。タスク `20261222_design_mcp_server` の作業記録 0007 の 12・13)。MCP Server は実装済み(エージェントによる実機確認は実施済み。ユーザーの対話確認は未実施)
- 同一 v0.4 内の更新(2026-12-23。タスク `20261223_implement_mcp_server`): MCP Server の実装に合わせて、上の実装状態、略称の表の M・MA の版(v0.2)、8.4 の SAPI-U-8(実測の結果)を直した。外部契約は変えていない
- 改訂の要点:
  1. 非信頼のテキストとして扱う項目(SAPI-P-44)に **`url`・`path`** を足す(GitHub Issue #111)。
  2. MCP Server は `api` とは別のコンテナで、**Search API を HTTP で呼ぶ**(サービス層は使わない)。MCP Tool との対応表を、MCP Server の設計に合わせる。
  3. MCP の設計で決めるとしていた未決事項(SAPI-U-8・15・16・18)の状態を更新する。
- **変更した節**: 1.2(MCP Tool との対応)・1.3(MCP Server の箇条)・2.2(テキスト項目の扱い)・2.3(4 の注)・8.3(SAPI-P-44)・8.4(SAPI-U-8・15・16・18)・8.8(HO-73・HO-81)。
- **変えていないもの**: エンドポイント・パラメータ・応答項目・エラー code・上限・OpenAPI。**外部契約とコードの変更はない**。

本書で使う略称(v0.2・v0.3 への追加):

| 略称 | 文書 |
| --- | --- |
| M | `../mcp/mcp-server-v0.2.md`(MCP Tool の契約の正本) |
| MA | `../mcp/mcp-server-architecture-v0.2.md`(MCP Server の構成・接続方式・安全性) |
| A | `../api-base-design-v0.10.md`(v0.9 から差し替え) |

## 1. API 一覧(v0.4 の差分)

### 1.2 MCP Tool との対応(表の置き換え)

Tool の引数・上限・返却項目・Description の正本は M で、本書は値を複製しない。

| MCP Tool | Search API | 主な違い(詳細は M) |
| --- | --- | --- |
| `search_documents` | SEP-01 | 引数名は `query`(Search API の `q`)で、必須。`limit` に MCP 固有の上限がある(M 2.2)。`items[]` は一部の項目だけを返す(M 4.2) |
| `get_document` | SEP-02 | `max_length` に MCP 固有の上限がある(M 2.3) |
| `list_sources` | SEP-03 | SEP-03 は全件を返し、MCP が `offset` で分けて返す(M 2.4) |

- 応答は、Search API の項目から MCP が選んだものに、続きの位置などの MCP の項目を足したもの(M 4.2)。項目の絞り込みは MCP が行い、Search API の応答は変えない。応答全体の大きさにも MCP 固有の上限がある(M 3 章)。
- SD v0.10 §5.3 の Tool 案にあった `mime_types`・`updated_after`・`updated_before` は、Search API と同じく持たない(SAPI-K-10)。

### 1.3 利用の境界(MCP Server の箇条の置き換え)

- **MCP Server**: 3 つの Tool は 3 つの SEP に 1 対 1 で対応する。`api` とは別のコンテナ(`mcp`)で動き、**Search API を HTTP で呼ぶ**(MA 2 章)。入力の規則と正規化の正本は Search API で、MCP は引数の変換、応答の整形と大きさの制限、エラーの変換、呼び出し量の制限だけを行い、検索ロジックを持たない(M 1・2.1)。接続方式・Origin 検証は MA、Tool の Description は M が正本。

## 2. 共通事項(v0.4 の差分)

### 2.2 用語の定義(「テキスト項目の扱い」の置き換え)

- **テキスト項目の扱い**(SAPI-P-44): `title`・`digest`・`summary`・`content`・`description`・**`url`・`path`** はすべて HTML ではないプレーンテキストで、**非信頼の入力として扱う**。表示側でエスケープする。AI エージェント(MCP)には、これらを指示として扱わせない(Tool の Description は M 6 章)。
- `url`・`path` はコネクタが書く任意の文字列で、Indexer も Search API も形式を検査しない。**URL として正しいこと、`http`・`https` であること、安全に開けることは保証しない**。リンクにするクライアントは、スキームなどを自分で検査する(Search View の検査は `../../ui-search/ui-search-functions-v0.2.md` の 3.4.2)。
- SC(`search-api-architecture-v0.2.md`)の 11.1 と SAA-P-27 が挙げる非信頼の項目も、本節に従い `url`・`path` を含むものとして読む(SC は改訂しない)。

### 2.3 互換性と拡張の方針(4 の注)

- v0.2 の「サービス層を HTTP から分けて MCP が使える境界にする」は、サービス層の構成の説明として残るが、MCP Server はこの境界を使わない(1.3)。

## 8. 確認状況(v0.4 の差分)

### 8.3 設計判断(SAPI-P-44 の内容の差し替え)

| ID | 内容 | 区分 | 章 |
| --- | --- | --- | --- |
| SAPI-P-44 | `title`・`digest`・`summary`・`content`・`description`・`url`・`path` は HTML ではないプレーンテキストで、非信頼の入力として扱う(表示側でエスケープする。AI エージェントに指示として扱わせない) | 確定(`url`・`path` 以外はゲート3。0018 SG3-22。`url`・`path` の追加は `20261222_design_mcp_server` の 0007 の 12。Issue #111) | 2.2 |

### 8.4 未決・実装時確認(状態の更新)

| ID | 状態 |
| --- | --- |
| SAPI-U-8 | **一部解決**。Search API の `max_length` の既定・上限は変えず、MCP 側に固有の上限と応答全体の上限を設ける(M 2.3・3 章)。Claude Code の出力上限(25,000 トークン)に収まることは、試験用の Tool による実測で確認した(2026-12-23。MA 1.1 の MCP-V-6) |
| SAPI-U-15 | MCP の設計では変更を求めない(断片が抜粋であることを Description で伝える。M 4.2)。評価(別タスク)での検討は残る |
| SAPI-U-16 | MCP の設計では、印も項目も足すことを求めない(同上)。将来拡張の候補として残る |
| SAPI-U-18 | MCP の設計では、300 の変更を求めない(同上)。評価(別タスク)での検討は残る |

### 8.8 申し送り(状態。正本は A の 9 章)

| HO | 要点 |
| --- | --- |
| HO-73 | SD v0.11 で §5 などの Search API・MCP に関わる箇所を改訂した。§2.1・§3.6 は未対応で、「一部対応」にとどまる |
| HO-81 | MCP の接続方式・Origin 検証は、MA 2〜5 章で設計した |
