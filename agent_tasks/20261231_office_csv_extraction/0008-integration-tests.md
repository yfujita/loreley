# 結合テスト(I4)

担当: code-implementer。indexer(IT-10・11・再登録)、crawler(CIT-20・60)、api(SIT-97)に追加。サンプルは 64KiB 未満の固定バイナリ。テスト結果文書を追記。

結果(ポート 9203): indexer 47 passed、crawler 49 passed(いずれもコードレビュー 1 回目の修正後のコードで再実行)、api は追加 1 件 passed(イメージが text_lines の修正前の可能性。全件は CI)。

以後の Indexer の修正があるため、最後に indexer の結合テストを再実行する。

対象外で気づいた点(直さない): `tests/integration/api/conftest.py:183` の E501、indexer samples README の format 差分、README の件数のずれ。
