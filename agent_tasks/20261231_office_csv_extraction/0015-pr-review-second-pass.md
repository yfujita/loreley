# PR #180 の指摘対応の確認レビューと仕上げ

code-reviewer(差分): Critical・Important なし(マージ可)。Suggestion 4。
- S1(短いセルの多い文書は 25MiB 前後で上限)、S3(シートを大量に並べた xlsx は約 1.4GiB): README と arch の記述を追記。コードは変えない(桁が変わらず上限も効く)
- S2(数え終える前の打ち切り): 最悪約 4 秒で許容範囲のため見送り
- S4: PR のコメントに実測と残るリスクを返信する
- README に 300 秒超の回避設定を追記(compose は渡していない旨も)
- 別プロセス化と文書単位の制限は Issue #181 を起票した(レビューの「別 Issue でもよい」に基づく)
- 設計の追記は system-designer が反映した。document-reviewer は通していない(方式の変更はなく、code-reviewer が該当箇所を実装と照合)

検証: indexer pytest 2826・ruff・結合テスト 47(0014)。以後は文書のみ。
