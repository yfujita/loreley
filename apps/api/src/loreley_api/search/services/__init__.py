"""SEP-01〜03 の 3 つの操作(HTTP に依存しない。MCP の Tool も同じサービスを使える。SC 2.4)。

入力は検証済みのドメインの型(`criteria` が作る)で、出力もドメインの型。`criteria` は import しない。
ブロッキングの呼び出しは、1 呼び出しごとに `BlockingRunner`(`search` 区分)を経由する(R9)。
読み取りの失敗(`Failed`)は `SearchUnavailableError` にし、部分結果は返さない(S 6.1)。
契約で非 null の項目が読めない行は、除外して ERROR ログを出す(項目名と ID だけ。S 2.6)。
`SearchCriteria`・`FetchCriteria`・`DocumentContent`・`ScoredHit` の repr には `q`・`document_id`・
本文が入るので、ログ・例外のメッセージ・文字列の埋め込みに渡さない(SAA-K-6)。入口は、各モジュールを
直接 import する。
"""
