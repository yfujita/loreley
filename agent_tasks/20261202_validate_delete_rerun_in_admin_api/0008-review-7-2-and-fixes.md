# 0008 実装レビュー(7.2)と指摘対応

日付: 2026-12-04

## 実施した作業

code-reviewer と test-reviewer(並列)が実装を、7.2 の観点でレビューした。どちらも Critical・Important なし。Suggestion・Nitpick に対応・見送りを判断した。

## code-reviewer の結果

- マージ可。P4 の検証順序、失敗時に Crawler へ送らないこと、`rerun_of` なしの不変、形式不正の扱い、3 入口(S1・S2・J2)の削除ジョブ ID、U4 の 409 表示、DLG-2 への影響なしを確認。関連の単体テスト 947 件が通過
- [Nitpick] `derivation/delete_rerun.py` の引数 `latest_delete_job_id: str | None` は、サービス側で先に None を弾くため実際は None にならない → **見送り**(どちらでも拒否側(fail-closed)に倒れ、判定は誤らない。変更しない)
- [参考] 0006 の「S1 の `active` の行にも過去の削除ジョブ ID が入る」は事実と違う。API の `delete_job_of`(`source_summary.py:29-34`)は `deleting` 以外で常に None を返すため、`active` の行の `delete_job`・`deleteJobId` は null。実装への影響なし → **ここで訂正**(0006 は書き換えない)。S1 の `deleteJobId` が過去の削除ジョブを指す心配は起きない

## test-reviewer の結果

- 信頼度は十分。変異確認: API 9 種(M1〜M9。deleting 確認・ID 照合・failed 判定の削除、409 の握りつぶし、読み取り失敗の 409 化、rerun_of なしでも検証、404→409、404 化、ジョブなしの 409 削除)と Web 3 種(rerun_of クエリ削除、409 専用表示の無効化、deleteJobId を常に null)をすべて既存テストが検出。変異は元に戻し diff 一致を確認済み。要件カバレッジ表はすべて○(競合のみ△)
- [Suggestion] J2 の「precheck 通過後に 409」が単体テストにない → **対応**: `SourceDeleteDialog.test.ts` に 1 本追加(`fetchLatestSource` 1 回、送信 1 回、U4 の 409 表示、「再読み込み」だけ、「何も送っていません」は出ない)。`src/admin/dialogs/source-delete` の 24 件通過、prettier・eslint・typecheck OK
- [Suggestion] ページ層(S1・S2・J2)の ID 取り違えとガードの単体テストがない → **見送り**: E2E(sources.spec.ts・jobs.spec.ts)の `rerun_of` 値のアサートで守る。ページの結線テストはプランの範囲外。E2E 依存であることをここに明記
- [Suggestion] 結合テストに「`deleting` で別の削除ジョブの ID」「再登録→再削除失敗→古い ID」の実機シナリオがない → **見送り**: プランは小規模(U5)。本線(再登録で 409)は AIT-61、`deleting` の不一致は AIT-91 で確認済み
- [Nitpick] OpenAPI のスキーマ全体一致(`test_openapi.py`)が壊れやすい → **見送り**(既存テストの流儀)
- [Nitpick] `refusal.test.ts` の DLG-2 の弱いアサーション → **見送り**(見出しが共通処理 `commonFailure` 由来で期待値を確定できず、実害が小さい)
- [Nitpick] 設定読み取りを `status` に絞ったことが検証されない → **見送り**(絞らなくても結果は変わらない)

## 変更したファイル

- `apps/web/src/admin/dialogs/source-delete/SourceDeleteDialog.test.ts`(J2 の「precheck 通過後に 409」のテスト追加)

## E2E の再確認

- `npx playwright test tests/e2e/sources.spec.ts tests/e2e/jobs.spec.ts`: 227 passed(6.8 分)。0006 で失敗した `sources.spec.ts:1165` も通過。729 件並列実行時の負荷による既存の不安定さと判断(今回の変更とは無関係)。全 729 件の再実行はしていない
- 終了後に playwright・vite のプロセスは残っていない

## 未対応事項・次にやること

- 7.3 web-ui-reviewer(メインエージェントが先にスタックとデータを用意)
- フェーズ5(実装結果の設計書反映)
- task-reviewer
