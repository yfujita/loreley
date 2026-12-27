# 結合テストとレビュー対応

## 結合テスト(フェーズ6)
- `tests/integration/crawler/`: CIT-71・73 を継続の期待に変更、CIT-24(FS の権限エラー)・CIT-77(ガード内は削除/超過は skipped_by_ratio)・CIT-78(20件連続で failed)を追加。
- `scripts/run-crawler-integration-test.sh` 47 passed、`scripts/run-admin-real-backend-test.sh` 12 passed。
- admin 側の1回目は `docker-credential-desktop get` が返らず停止。そのテスト自身が起動したプロセスだけを止め、一時的な `DOCKER_CONFIG` で再実行。
- `fess-opensearch` コンテナがテスト実行の前後で `docker ps -a` から消えた。原因は不明(スクリプトの down は `-p loreley-it` のみ)。ユーザーに報告する。
- `docs/v0.x/test-results/crawler-integration.md` への追記はしていない。

## レビュー
- code-reviewer: Critical・Important なし。古いコメント2件と errors.py の docstring を修正。別オリジンの robots.txt 障害で max_pages が効かない点を README に追記。
  - 対応しない: `_log_text` の重複(1行の関数)。
  - PR に残存リスクとして記載: 応答しない DNS が1つでジョブ失敗しうる/残り20件未満でサイトが落ちると succeeded。
- test-reviewer: Important 1(FS の連続件数テストが一覧順に依存)と Suggestion を反映。変異10件の検出を確認。
- web-ui-reviewer: Critical・Important なし。README の余分な空白を修正。長い例で警告が縦に伸びる点は仕様(1段落)どおりで対応しない。開発サーバは停止済み。
- 再検証: crawler ruff 通過・pytest 6041 passed, 3 skipped。web 型検査・lint・format・Vitest(web の src はフェーズ5の E2E 498件成功時から変更なし)。
