# コードレビュー 2 回目の指摘と修正

再レビュー: Important 1(1 タグの大量の属性でメモリが数 GB)、Suggestion 2(ありふれた破損でトレースバック、文書の特定)。

修正: 名前空間宣言の値 1024→128 バイト。libxml2 は長いタグを属性を渡した後にエラーにするため、逐次に読む部品の「`<` から次の `<`」を 1MiB に制限(超過は `expanded_size_exceeded`)。壊れた ZIP・XML は `corrupt_document` に変換しトレースバックなし。

検証: indexer pytest 2783 passed、ruff、format、uv lock --check。

次: 設計書の反映、確認レビュー、indexer 結合テスト再実行、test-reviewer。
