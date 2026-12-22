# 0008 P4 部品の実装

## 実施

- `apps/mcp` に `search_api.py`、`limits.py`、`errors.py`、`results.py` と単体テストを追加した。
- メインで再実行: `uv sync --locked`、`ruff check`、`ruff format --check`、`pytest`(190 passed)。

## 設計との差分(P7 で設計書に反映するか、レビューで確認する)

- `code` が `invalid_request` でない 400、`document_not_found` でない 404、本文が読めない 400・404 は「想定外の失敗」にする(MA 7.1 の「400・404 以外」より少し広い)。
- `details` のない 400 のエラー文は `Invalid arguments.`(M 5 章に定めがない)。
- 16 KiB・64 KiB を超える要求のログの分類は `too_large`。
- 返す項目の限定は `search_api` の応答の型が兼ねる(MM 4 章は `results`)。
- 超過の例外は `results` に置き、文面は `errors`(P5 の `tools` がつなぐ)。

## P5 に残るもの

失敗の記録(ERROR とトレースバック)、想定外の例外の捕捉、40 秒の期限と枠の解放のテスト、10,000 件の境界、呼び出しログ、lifespan での生成、未知の引数の拒否、Tool の登録、MA 9 章の実出力のログのテスト。
