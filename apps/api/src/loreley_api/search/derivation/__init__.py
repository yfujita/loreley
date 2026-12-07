"""導出(純粋関数。SC 5.4・6.2・7.1・8.1)。

`infrastructure` の型を import せず、`str`・`Mapping`・数値などの素の値を受ける(`services` が
`ScoredHit`・`StoredRecord` から取り出して渡す)。**I/O・時計・乱数・環境変数・pydantic に依存
しない**(R-S2。`tests/architecture` が import を検査する)。入口は、各モジュールを直接 import
する(まとめて再公開しない)。

`source_summary` は、`admin/derivation` と同じ定義を Search 内に持つ(`admin` を import しない。
SC 8.2 (a))。食い違いは `tests/contract/test_search_admin_consistency.py` が検出する。
"""
