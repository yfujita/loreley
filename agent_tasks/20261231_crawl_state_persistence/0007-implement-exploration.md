# P6 共通の列挙ループと両 Connector の移行

- Connector を `open_enumeration` / 1 対象ずつのセッションに移行し、共通ループ `crawl/exploration.py`、`crawl/run_record.py` を追加。
- 検証: crawler pytest 6294 passed / 3 skipped、ruff 成功、crawler 結合テスト 49 passed。
- 列挙の順序・件数・スキップの期待値は変えていない。
- 設計どおりの挙動変更: FS は途中がディレクトリリンクの対象を開く前に実パスを確認する(follow_symlinks=false では `fetch_not_found`)。衝突は `CrawlFailure` になる。
- 設計との差(P10 で設計書に反映): `EnumerationSession.finish_exploration(truncated=)` を追加、結果未保存のまま同じ文書を取り出したら `RuntimeError`、終了通知の ID は列挙順。
- 残り: P7(再開判定・last-seen 送り直し・掃除・API)。`Exploration.open(resumed=...)` と `prepare()` の間に差し込む。掃除が入るまで完了した実行の対象・文書の記録は残る。
