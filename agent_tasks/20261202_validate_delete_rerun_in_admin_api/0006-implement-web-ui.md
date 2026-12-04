# 0006 OpenAPI 再生成と Web UI 追従(フェーズ3)

日付: 2026-12-04

## 実施した作業

code-implementer が、プラン 0002 のフェーズ3として OpenAPI を再生成し、S1・S2・J2 の「削除を再実行」が `rerun_of` を送り、409 `delete_rerun_not_allowed` を U4 の文面で表示するよう Web UI を追従させた。

## 変更したファイル(`apps/web/`)

- 再生成物(手編集なし): `openapi/admin-v1.json`、`src/admin/api/generated/types.gen.ts`(差分は EP-05 の `query.rerun_of` と 409・503 の説明のみ)
- エラー表: `src/admin/api/errors/errorTable.ts`(15 種、`delete_rerun_not_allowed: {admin, 409, read:'unexpected', write: EXPECTED_ALERT}`)、`errorTable.test.ts`、`errorTable.contract.test.ts`(16→17、`delete_rerun_not_allowed → start_source_delete`)、`describeError.test.ts`
- ダイアログ: `dialogs/source-delete/SourceDeleteRerunDialog.vue`(`open({ sourceId, jobId }, fetchLatestSource | null)`、`query: { rerun_of: jobId }`。J2 の precheck は `fetchLatestSource` があるときのみ。`DeleteRerunVerify` 型を廃止)、`refusal.ts`(`deleteRerunFailure` 新設。409 は U4 文面・再読み込みのみ・`canRetry=false`、他は `sourceDeleteFailure` に委譲)、`operationFailure.ts`(汎用 `refusalFailure` 追加)
- 画面・モデル: `features/sources/models/sourceRow.ts`(`deleteJobId`)、`SourcesListPage.vue`(S1)、`SourceDetailPage.vue`(S2)、`features/jobs/pages/JobDetailPage.vue`(J2)。ID が null ならダイアログを開かない。`lib/deleteRerun.ts` はコメントのみ修正
- テスト: `SourceDeleteDialog.test.ts`、`refusal.test.ts`、`sourceRow.test.ts`、`tests/e2e/sources.spec.ts`(S1・S2)、`tests/e2e/jobs.spec.ts`(J2)

## 判断・設計上の理由

- `open` の引数は他ダイアログに合わせてオブジェクト化。jobId は S1・S2・J2 の全入口で必須
- 409 は `stateChangedFailure` を流用せず `refusalFailure` を新設(固定文「何も送っていません」は送信後の 409 では不正確なため。U4)
- S1 の `deleteJobId` は `deleteJob.kind==='value'` で判定(`active` の行にも過去の削除ジョブ ID が入るが「削除を再実行」は `deleting` かつ失敗のときだけ表示されるため実害なし)
- 「再読み込み」を押してもダイアログは開いたまま 409 が残る(既存 `reload` アクションと同じ挙動。プランの「操作は再読み込みのみ」)。web-ui レビューで確認する

## 検証

- code-implementer: `gen:api` 再生成、`gen:api:check`・`typecheck`・`lint`・`format:check`・`npm test`(190 files・3150 tests)・`build` OK。`npm run test:e2e` は 729 件中 728 件通過、1 件失敗(`sources.spec.ts:1165`「S2 の最終更新+更新 › 操作の後の再取得でも日時は新しくなる…」。クロール起動後の再取得 `expect.poll` が 5 秒でタイムアウト)。当該テストのみ `--repeat-each=3` で 3 件通過。今回の変更とは無関係の既存の負荷時の不安定さと判断(要確認)
- メインエージェントが再実行: `gen:api:check`・`typecheck`・`lint`・`format:check`・`build` OK、`npm test` 190 files・3150 tests passed。E2E は未再実行(7.2 のあとに変更した E2E と当該テストを再確認する)

## 未対応事項・次にやること

- E2E の再確認(上記 1 件の失敗が既存の不安定さか今回の変更かを、変更した E2E と合わせて切り分ける。7.2 後)
- 7.2 code/test レビュー、7.3 web-ui レビュー
