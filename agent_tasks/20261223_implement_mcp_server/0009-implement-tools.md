# 0009 P5 3 Tool の実装

## 実施

- `apps/mcp` に `tools.py`・`descriptions.py` を追加し、`server.py` に登録・`call_tool` の上書き・lifespan を追加した。
- メインで再実行: `uv sync --locked`、`ruff check`、`ruff format --check`、`pytest`(264 passed)。docker build・healthy・両仕様の `tools/list` は実装担当の報告。
- MA 9 章の「単体」の項目は、すべて対応するテストがある(実装担当の対応表)。

## 設計との差分(P7 で設計書に反映する)

1. クライアントの切断で呼び出しが取り消されるのは、仕様 2026-07-28 の要求だけ(SDK 2.4.0)。旧仕様の要求は完了か 40 秒の期限まで走り、そこで同時実行の枠が戻る。漏れはない(MA 3.2)。
2. クライアントのエラー文には SDK が `Error executing tool <name>: ` を付ける(未知の引数を除く)。
3. 戻り値の変換の失敗は SDK に任せる(エラー文は `Error executing tool <name>`。呼び出しログは先に `ok` が出る)。
4. 省略できる整数の入力スキーマは `integer | null`。明示の `null` は省略と同じ。
5. 取り消された呼び出しと未知の Tool は、呼び出しログを出さない。

## 次にやること

P6(compose・結合テスト・CI)。
