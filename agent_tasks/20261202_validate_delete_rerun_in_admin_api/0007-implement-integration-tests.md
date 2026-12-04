# 0007 結合テストの追加(フェーズ4)

日付: 2026-12-04

## 実施した作業

code-implementer が結合テストを実装し(実行はしない)、メインエージェントが実行して結果を確認した(U5 承認済み)。

## 変更したファイル(`tests/integration/api/`)

- `support.py`: `AdminApi.start_source_delete(source_id, rerun_of=None)`(指定なしは従来どおり)
- `test_60_source_deletion.py`: AIT-61(新規。実在する最大が AIT-93 のため AIT-60 系列の空き番号 AIT-61)。md 1 件をクロール→削除完了→同じ `source_id` を再登録(201)→古い削除ジョブ ID を `rerun_of` に付けて EP-05 → 409 `delete_rerun_not_allowed`(retryable=false、details なし)。EP-02 が `active`・`lock.state=none`、`loreley-sources` が `active` で残る、ロック文書なし、`source_delete` のジョブ記録が増えない(Crawler に送られない)ことを確認
- `test_90_component_failures.py`: AIT-91 の復旧後の再実行を変更。誤った ID(最初のクロールのジョブ ID)で 409 となり `deleting`・ロックなし・`source_delete` が失敗した 1 件のままであることを確認 → 失敗した削除ジョブ ID を `rerun_of` に付けて 202 で再実行
- `README.md`: AIT-61 の行追加、AIT-91 の更新、テスト数 40→41(2 か所)、データ分離の記述

## 判断・設計上の理由

- AIT-61 は再登録後にクロールまでは回さない(「409 で `active` のまま残る」ことが範囲)。正しい ID の再実行 202 は AIT-91 で確認
- AIT-91 は失敗した削除ジョブが EP-01 に反映されるのを待った後に正しい ID を送るため、最新の削除ジョブの検索反映遅れ(最大約 1 秒)による不安定さは出ない

## 検証

- code-implementer: `py_compile`、`ruff check`・`ruff format --check`(tests/integration/api)OK、`pytest --collect-only` で 41 件
- メインエージェントが実行(ポート 9200・8000・8001 は空き、他コンテナなし):
  - `scripts/run-api-integration-test.sh -k "test_60 or test_90"`: 6 passed(237.87s)。AIT-61・AIT-91 を含む
  - `scripts/run-api-integration-test.sh`(全体): 41 passed(467.40s)
  - 終了後にコンテナ・ポートの残りなし

## 未対応事項・次にやること

- README 冒頭の確認状況(23 passed の記述)と `docs/v0.x/test-results/admin-api-integration.md`(結果文書)は更新していない。更新するかは task-reviewer 前に判断(要件・プランの範囲外のため、原則触れない)
- 7.2 の code-reviewer・test-reviewer(test-reviewer の変異確認中は結合テスト・E2E を実行しない)
