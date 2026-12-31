# 結合テスト用のサンプル文書

`tests/integration/api/` のテストが、検索対象のディレクトリ(`data/<source_id>/`)へコピーする固定の
ファイル。コピー先のファイル名はテストが決める。

| ファイル | 使うテスト | 内容 |
| --- | --- | --- |
| `sample.docx` | SIT-97 | 見出し・段落・2 行 2 列の表。本文に「出張旅費の精算」を含む |

`tests/integration/indexer/samples/sample.docx` の複製。生成方法は
`tests/integration/indexer/samples/README.md` を参照。モジュール間でファイルは共有しない(片方の変更が
他方のテストを壊さないため)。
