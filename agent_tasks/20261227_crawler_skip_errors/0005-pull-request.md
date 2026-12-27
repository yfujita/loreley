# PR 作成・CI・タスクレビュー

- PR: https://github.com/yfujita/loreley/pull/167
- task-reviewer: Critical なし。Important 3(コンテナ消失の引き継ぎ、記録の追従、20件の制約を PR に記載)と README の件数・FS の説明を反映。
- 変更: `apps/crawler/README.md`、PR 本文、本記録、STATUS.md
- CI: 本記録の時点で push 前の版の ci-result を確認(最終の結果は PR を参照)。

## 未対応事項
- `indexer-architecture` の「スキップのみの partially_succeeded」は未改訂(Indexer の仕様は不変のため申し送り)。
- `docs/v0.x/test-results/crawler-integration.md` は未追記。
- 高負荷時に時間閾値テスト `test_many_separated_double_stars_do_not_blow_up` が2回失敗した(本タスクで未変更。単独と全体の再実行は成功)。
- `fess-opensearch` コンテナが結合テストの実行前後で `docker ps -a` から消えた。原因不明。ユーザーの確認が必要。
- 作業記録の「変更ファイル」は PR の差分を正とする。
