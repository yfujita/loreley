# P5 共通基盤の実装

- `crawl_state`(型・インターフェース)、`OpenSearchCrawlStateStore`、メモリ実装、索引定義・init・compose・設定、機械検査、契約テストと障害テストを追加。
- 検証: crawler の pytest 6262 passed / 3 skipped(macOS 由来)、ruff 成功、`.github/scripts` 177 件成功、実 OpenSearch 47 件成功、crawler 結合テスト 49 件成功。
- プランにない追加: `infra/opensearch/**` の変更で crawler の単体テストも走るよう CI の対応表を変更、例外 `DocumentRecordMissingError`、モジュール `crawl_state_records.py`。
- P7 への引き継ぎ: `DocumentRecordMissingError` は実行を `unresumable`(`state_count_mismatch`)にする。表示値は孤立サロゲートを除いて渡す。
