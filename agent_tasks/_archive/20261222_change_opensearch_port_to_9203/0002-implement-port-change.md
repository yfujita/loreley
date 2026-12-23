# 0002 実装: OpenSearch のホスト側ポートを 9203 に変更(フェーズ 1)

## 実施した作業

code-implementer がプラン 3.1・3.3 のとおり変更した(基準 887445f、22 ファイル)。未コミット。設計書は直していない(案 A。ユーザー承認 2026-12-22)。

## 変更ファイル

プラン 3.1 の表と同じ。

## 判断

- 9200 のときの実測の記述(deploy/compose/README.md、crawler の README)は「以前の既定ポートで確認した」という書き方にした。
- Fess の例は「9203 を別のアプリが使用」の形にした。

## 検証結果(code-implementer の報告)

- compose config: 127.0.0.1・9203→9200。OPENSEARCH_HOST_PORT=9299 で 9299 に変わる
- test_05: 85 passed。bash -n、ruff check、web の format:check、git diff --check は成功
- ruff format --check は crawler・api が成功。indexer は samples/README.md(今回未変更)で失敗
- git grep: 残る 9200 はコンテナ側だけ

## 未対応事項・次にやること

- code-reviewer / test-reviewer のレビュー、結合テスト 4 本、PR
- indexer の samples/README.md の整形チェックの失敗は範囲外
- 127.0.0.1:9200 は実装時点で別の Docker コンテナが使用中(操作していない)
