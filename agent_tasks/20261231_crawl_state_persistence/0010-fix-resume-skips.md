# 再開時の連続スキップの修正

- 案 a を実装: 再開で戻した対象・文書に `is_retry` を保存し、その再失敗は連続スキップ数に数えない。
- 追加した安全策: 再試行を数えないと取得元が停止していても完了しうるため、`ensure_source_available()` を追加(再開準備時・再試行失敗が上限件数ごと・終了通知の前)。失敗は `enumeration_failed`、再開可。
- 残る限界(PR に記載): 起点は応答し配下の一部だけが停止している場合は検知できず、その先の未発見の文書は Indexer の割合・最小件数のしきい値でしか守られない(crawl-state 5.6)。
- 検証: crawler pytest 6411 passed / 3 skipped、ruff 成功、crawler 結合テスト 49 passed。
