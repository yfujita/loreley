# I2: compose・Nginx・結合テスト・CI

## 実施したこと(`code-implementer`)

compose(`chat` は既定で無効)、`.env.example`、Nginx の `/api/chat/`、LLM スタブ、Chat の結合テスト、CI の定義、README、`CLAUDE.md`(承認済みの文面)、設計書の状態欄。

## 検証(`code-implementer` の実行結果。メインは再実行していない)

Chat の結合 17、mcp 21、indexer 40、crawler 43、api 188(skip 19)、スモーク 10、`.github/scripts` 169 件がすべて成功。shellcheck は未導入で未実行。

## CHAT-U-7(メモリ)

| 条件 | 最大使用量 |
| --- | --- |
| 通常の応答で 20 回(同時 1 / 3) | 79 / 83 MiB |
| 毎回約 60 MiB の出力項目(異常な接続先の想定) | 上限の 3000 MiB で OOM(同時 1 は 13 回目) |
| 同上、`LLM_MAX_CALLS=8` | 1813 MiB(`input` 419 MiB の約 4 倍) |

設計書の目安 1.2 GiB は蓄積量だけで、実使用量は約 4 倍になりうる(20 回で約 4.8 GiB は推定)。コンテナのメモリ上限の要否はユーザーに確認する。

## ずれ

- `chat` 停止時は 502 でなく 504 になることがある(CAA 8 章を修正)
- `/chat/` の配信と CSP は画面の PR(I4)

## 次にやること

code-reviewer / test-reviewer / document-reviewer。設計書のメモリの記述の訂正(回答の反映時)。
