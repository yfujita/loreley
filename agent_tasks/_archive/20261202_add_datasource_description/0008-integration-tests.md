# 0008 フェーズ 5: 結合テスト

作成日: 2026-12-02 / 担当: code-implementer(メインエージェントが再実行して確認)

## 実施内容

`description` の結合テストを追加・更新して実行した。実装コード・設計書は変更していない。不具合は見つからなかった。

## 変更ファイル

- `tests/integration/crawler/test_01_startup.py`: `loreley-sources` のマッピング(`text`・`index: false`)の検査を追加。新規 `test_init_adds_the_description_field_to_an_existing_sources_index`(`description` なし・strict のテスト専用索引で、(1) 説明つき書き込みが 400 で拒否される、(2) `init-indices.sh` を再実行、(3) `description` が `text`・`index: false` で足され strict のまま・既存項目の型不変・説明つき書き込みが 201・未定義項目は 400・旧文書が読める、を確認。後始末で索引を削除)
- `tests/integration/crawler/test_10_source_registration.py`: 説明つきの登録・再送(同内容 200、説明だけ違う/省略は 409)、更新(足す・同じなら Unchanged・変える・null・省略=全置換)
- `tests/integration/crawler/support.py`: `CrawlerApi.update_source`・`update_settings` を追加
- `tests/integration/api/test_10_sources.py`: 正規化(全角空白・改行の前後を除去、中の改行は保持)と EP-03・EP-02・保存値の一致、空白だけ/空/省略/null は null、EP-01 に `description` なし、絵文字 1,001 文字は EP-03・EP-04 とも 400 `range`、1,000 文字は通る
- `tests/integration/crawler/README.md`・`tests/integration/api/README.md`: シナリオ表とテスト数を更新

## 検証

- implementer 報告: Crawler 結合 17 passed(38.08s)、API 結合 26 passed(456.44s)
- メインエージェントの再実行(2026-12-02): `scripts/run-crawler-integration-test.sh` 17 passed(40.24s)、`scripts/run-api-integration-test.sh` 26 passed(580.41s)。いずれも終了コード 0。実行後に `loreley-it` のコンテナ・ボリュームは残っていない
- 環境の注意: implementer の初回起動は、別プロセスの Playwright E2E による過負荷(ロードアベレージ 400〜500)で OpenSearch が healthy にならず 2 回失敗した。負荷が下がってから成功した。テストの不具合ではない

## 判断・設計上の理由

- 旧定義への init 再実行は、本物の `loreley-sources` に触れずテスト専用索引で行った(jobs の既存テストに倣う)
- 上限の境界には UTF-16 で 2 単位の絵文字(U+1F600)を使い、コードポイントで数えることを確認した

## 未対応事項

- 孤立サロゲートを Admin API → 実 Crawler で通す結合テストは追加していない(test-reviewer の Suggestion。優先度低として見送り。単体で Crawler の `format` と Admin の写像を個別に確認済み。0009)
- 旧文書(キー無し)を Crawler・EP-02 経路で読む結合テストは追加していない(単体で補完。任意として見送り。0009)
- `docs/v0.x/test-results/` の結合テスト実行結果文書は更新していない(今回の依頼範囲外。必要ならユーザー判断)
