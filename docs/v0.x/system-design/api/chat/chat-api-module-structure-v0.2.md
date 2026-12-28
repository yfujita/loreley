# Chat API モジュール構成設計書 v0.2(v0.1 への追補: データソースの絞り込み)

- 版: v0.2
- 更新日: 2026-12-28
- 前版: `chat-api-module-structure-v0.1.md`(変更しない)
- 本書の形: **追補**。**v0.1 と本書を組で読む**。本書にない節は v0.1 のまま。見出しの番号は v0.1 の章番号を指す
- 状態: 実装済み(タスク `20261228_chat_source_filter`。GitHub Issue #168)
- 位置づけ: 仕様は CA の 2 章と CAA の 3.7 が正本で、本書は置き場だけを書く。区分・略称の凡例は CA(v0.2)の 0 章
- 改訂の要点: モジュールは足さない。依存の向きも変えない
- 変更した節: 2、3、7

## 2. モジュールへの追記(CHAT-P-94)

| モジュール | 足すもの |
| --- | --- |
| `contract.py` | `AnswerRequest` の `source_ids`。型に `None` を含めず、省略したときの既定値だけを `None` にする(`null` を 400 にするため) |
| `tools.py` | 範囲の強制(CAA 3.7)と、断るときの固定文。`ToolRunner` が範囲(`frozenset[str] \| None`)を受け取る |
| `answer.py` | 要求から範囲を 1 回だけ作り、`ToolRunner` に渡す |
| `prompt.py` | `selected_source_ids` と、指示の追加(CAA 3.4) |

## 3. 依存の規則の改め

- `tools` の行の「`mcp_client`(型だけ)」を、「`mcp_client`(型と例外 `McpFailureError`)」に改める。範囲の外の文書が混ざった結果を、`mcp` の異常として終えるため(CAA 3.7.1)。AST のテストが許す依存(`tools` → `mcp_client`)は変わらない。

## 7. 確認状況への追加

| ID | 内容 | 区分 | 章 |
| --- | --- | --- | --- |
| CHAT-P-94 | 範囲の強制を `tools.py` に置き、モジュールを足さない | 採用(#168-D1) | 2・3 |
