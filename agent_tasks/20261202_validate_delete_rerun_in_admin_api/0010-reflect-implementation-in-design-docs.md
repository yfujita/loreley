# 0010 実装結果の設計書への反映(フェーズ5)

日付: 2026-12-04

## 実施した作業

document-writer が、実装・結合テスト・実機確認で確定した細部を、新版 2 文書に反映した。承認済み仕様(0002 の 2・3 章)は変えていない。

## 変更したファイル

- `docs/v0.x/system-design/api/admin/admin-api-v0.4.md`(B): 冒頭の版を「実装済み。実装・結合テスト・Web UI の実機確認を反映」に変更(「実装で確定」は実装または実機で確認した事実で、ユーザーの確認ではない旨を明記)。改訂履歴に「実装結果の反映(2026-12-04)」を新設。3.5 EP-05 に `fields=["status"]`・`source_condition_of`(読めない値は `active` 扱いで 409)・`is_rerunnable_delete_job`(`derivation/delete_rerun.py`。`derivation/rerun.py` は変更なし)・`rerun_of` なしは Reader を読まない旨を追記。409 `message` を固定文 `"the delete job cannot be rerun in the current state"` に確定し、409・400(`rerun_of`/`format`)・未知クエリ 400 の応答例を追加。11.3 AAPI-P-48 を「実装で確定」に更新
- `docs/v0.x/system-design/api/api-base-design-v0.3.md`(A): 冒頭の版、改訂履歴、9.2.13 の出典(0005〜0010)、HO-70 に「実装結果」を追記(API の確定事項、UI の事実、注意点(409 後に「再読み込み」を押してもダイアログは開いたまま 409 が残る。拒否後も本文「削除ジョブが失敗しました。削除を最初から再開します。」が残る。どちらも E・F・画面仕様の改訂(Issue #39)で扱う)、確認内容)。状態は「一部対応(A・B は実装結果まで反映済み。C・D・E・F・画面仕様・機能設計は未対応。Issue #39)」

## 確認

- メインエージェントが grep で確認: HO-70・AAPI-P-48 は各 1 行、「実装前の設計」「実装後に反映」の古い記述なし、`git status` で docs の変更は新版 2 文書(未追跡)のみ(旧版は未変更)
- B に「確認していないこと」を 1 点明記: `rerun_of` 指定時の検証の読み取り失敗(503 `unavailable`)は単体テストのみで、実機(OpenSearch 停止)では未確認(結合テストにその試験がないことを grep で確認済み)
- 未知クエリの 400 の応答は、`details` 以外は空の `rerun_of` の例と同じ形(コードの定数で確認。実機の応答本文は、メインエージェントが 2026-12-04 に実機で取得済み: `details.errors=[{"field":"foo","reason":"unknown_field"}]`)
- document-writer は 7.3 の結果を依頼文のとおり反映した。0009 に記録済み

## 未対応事項・次にやること

- C・D・E・F・画面仕様・機能設計の追従は Issue #39(HO-70 に記録済み)
- `tests/integration/api/README.md` 冒頭の確認状況(23 passed の記述)と `docs/v0.x/test-results/admin-api-integration.md` は未更新。本タスクの範囲(要件・プラン)外のため触れない。task-reviewer で扱いを確認
- task-reviewer によるタスク全体の確認
