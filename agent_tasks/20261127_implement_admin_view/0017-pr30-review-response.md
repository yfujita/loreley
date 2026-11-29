# 0017 PR #30 のレビューへの対応

作成日: 2026-11-29 / 工程: 実施(ユーザーのレビュー指摘への対応)
ブランチ: `feature/implement-admin-view-jobs` / 対象 PR: https://github.com/yfujita/loreley/pull/30(HEAD `670258b` のレビュー)

## 1. 指摘の評価と対応

ユーザーのレビュー(Request Changes 推奨。Critical 0・Important 2・Minor 1・Suggestion 1)を、コード・設計書で事実確認した。1〜3 は妥当と判断し対応、4 は予定どおりフェーズ 10。

| # | 指摘 | 事実確認 | 対応 |
| --- | --- | --- | --- |
| Important-1 | J2 の「削除を再実行」がソース削除ジョブが `failed` なら常に出る。削除完了後に同じ ID で再登録されたデータソースを、古い削除ジョブの J2 から削除できる | **事実**。Admin API の `decide_rerun` はソース削除ジョブを常に `NOT_CRAWL` とし、EP-05 は ID だけで受け付ける。S2 は `deleting && delete_job.status=failed` を条件にするが、J2 は種別と状態だけ。**設計判断を伴うため、ユーザーに選択肢を示して確認**(下記) | 2 章 |
| Important-2 | DLG-4 の実行前に最新ジョブであることを再確認していない | **事実**。`rerunnable` は画面の出し分け用の導出で、サーバーは強制しない(`rerun.py` の docstring)。失敗ジョブはポーリング対象外 | 3 章 |
| Minor-1 | 失敗アラートの次の行動と再実行可否の表示が矛盾する | **事実**。`jobAlertView` は `rerunnable`・`rerun_blocked_reason` を見ない | 4 章 |
| Suggestion-1 | リース切れ時の自動更新の表示・更新ボタン | 既知の不整合(0016 4 章 2)。レビューもフェーズ 10 で可 | **対応しない**。S2 の「更新」ボタンの設計見直し(0014 4 章 3)と合わせてフェーズ 10 |

## 2. Important-1: ユーザー決定(2026-11-29)と実装

選択肢: ① J2 で現在の状態を確認(推奨)/ ② J2 から外して S2 へ誘導 / ③ Admin API で導出(スコープ外)。**ユーザーは ① を選択**。

- J2 のソース削除ジョブ(`status=failed`)で EP-02 を取得し、「削除を再実行」は `status=deleting && delete_job.job_id === このジョブ && delete_job.status=failed` のときだけ出す(`lib/deleteRerun.ts` の `isFailedDeleteJobOfSource`。J2 とダイアログで共有)。
- `jobActions` は純関数のまま、入力に `deleteRerun: 'checking' | 'allowed' | 'not-current' | 'source-missing' | 'unavailable'` を足した(取得中・404・取得失敗を分けるため `boolean|null` にしなかった)。取得中は出さず補足も出さない。
- 補足の文言(新規。既存の補足と文体を揃えた): 取得失敗「データソースの状態を確認できないため、削除の再実行を表示できません。」/ 404「データソースは既に削除されています。」/ 削除中でない・別のジョブ「現在のデータソースの状態では再実行できません。データソースの詳細で確認してください。」
- **実行直前の再確認**: `SourceDeleteRerunDialog.open(sourceId, verify?)`。J2 だけが `verify`(`{ jobId, fetchLatestSource }`)を渡し、S1・S2 の挙動は変えない。実行ボタンの時点で EP-02 をキャッシュなしで取り直し、条件を満たさなければ EP-05 を送らずダイアログ内アラートで理由を出す(実行ボタンは「閉じる」に置き換え。取得失敗は「再試行」)。

## 3. Important-2: DLG-4 の実行前の再確認

- `JobRerunDialog` の `fetchLatestJob` プロップ(必須。J2 が渡す)。実行ボタンの時点で EP-10 をキャッシュなしで取り直し(`useFetchLatestJob`: `fetchQuery`・`staleTime: 0`・`retry: false`)、`rerunnable === true` でなければ EP-06 を送らない。理由の文言は `lib/rerunBlockedReason.ts`(`jobActions` と共有。`superseded`・`stalled`・`source_deleting`・`source_missing`、それ以外・null は「再実行できない状態になっています。最新の状態を確認してください。」)。
- 取得に失敗したときも送らない(再試行できるエラー)。404 は再試行なしで「閉じる」だけ。表示中の `force_delete`・`rewrite_mode` と取り直した記録が食い違うときも送らない(同じ `job_id` なら不変なので通常は起きない。費用が小さいので実装)。
- 結果不明・既存の拒否・`executeLabelFor`・二重送信防止は既存のまま。**確認と送信の間の競合はサーバー側でしか防げない**(現行設計。ダイアログのコメントに明記)。

## 4. Minor-1: アラートの次の行動を操作と整合

- `jobAlertView(job, { rerunOffered })`。`rerunOffered` は `jobActions` の結果から導く(`isRerunOffered`: 「再実行」または「削除を再実行」が表示され、かつ無効理由なし)。失敗理由の見出し・詳細・設定や文書へのリンクは従来どおり。
- 操作が出ていないとき: クロール失敗は `failureReasons.ts` の各案内の `withoutRerun`(再実行の前に手順がある理由は手順だけ残す。例 `enumeration_failed`・`skip_limit_exceeded`。再実行しか案内がない理由は案内なし)/ ソース削除失敗は「削除を再実行で再開してください」を外し「ソース削除ジョブは取消できません。」だけ / `lock_released` は「ジョブは再起動されません。」だけ。
- **リース切れアラートの「解放後に削除を再実行でやり直せます」の約束を削除**(解放後に出るかは解放後の状態で決まるため。解放後の案内は `lock_released` のアラートが担う)。jobs 仕様 2.6 の文言からの差。

## 5. 設計・実装の判断

- **precheck**: `useOperationDialog` に `precheck?: (input) => Promise<OperationFailure | null>` を足した(null なら送る、`OperationFailure` なら送らず `blocked` に残す。ダイアログの `failure` は `blocked ?? 送信後のエラー`)。`precheck` も `isPending` の間に走るので二重送信防止がそのまま効く。
- **データ取得は引数で渡す**: ESLint の境界規則(R9)で `dialogs` は `queries/mutations` しか import できないため、J2(feature)が `useFetchLatestJob`・`useFetchLatestSource` を渡す。
- **invalidate は呼ばない**: `fetchQuery` が J2・S2 と同じ key のキャッシュを更新し、画面が最新に追従する(取り直し後に「再実行」が無効・「削除を再実行」が消えることを E2E で確認)。追加の invalidate は二重取得になる。
- 送信前に止めたときの文言: 状態が変わった場合は見出し「…できませんでした: 状態が変わっています」+理由+「実行前に最新の状態を確認したため、何も送っていません。」。取得失敗は「…最新の状態を確認できません」(再試行可)。

## 6. 変更ファイル(`apps/web/` 配下)

- 新規: `src/admin/lib/{deleteRerun,rerunBlockedReason}.ts`(+test)
- dialogs: `useOperationDialog.ts`(`precheck`・`blocked`)、`operationFailure.ts`(`stateChangedFailure`・`stateUnverifiedFailure`)、`job-rerun/{JobRerunDialog.vue,refusal.ts}`、`source-delete/{SourceDeleteRerunDialog.vue,refusal.ts}`
- queries: `jobs.ts`(`useFetchLatestJob`)、`sources.ts`(`useFetchLatestSource`、`useSourceDetailQuery` の任意引数 `enabled`)
- features/jobs: `jobActions.ts`、`catalogs/failureReasons.ts`、`models/jobAlerts.ts`、`composables/useJobDetailPage.ts`、`pages/JobDetailPage.vue`
- テスト: 各 `*.test.ts`、`tests/e2e/jobs.spec.ts`、`tests/support/fixtures/{jobs,sources}.ts`(`jobDetails.sourceDeleteFailed(jobId)` 追加、`sourceDetails.deletingFailed(deleteJobId)` に引数)

## 7. 検証(メインエージェントが再実行。`apps/web`)

`gen:api:check`・`typecheck`・`lint`・`format:check`・`build` 成功(JS 780.21KB・CSS 399.28KB 未圧縮。FMOD-U-11。0016 の 775.70KB から +4.51KB)。`npm run test` 163 ファイル・**2638 件**(0016: 2561 件)。`npm run test:e2e`: **376 件**成功(0016: 354 件。ばらつきによる失敗なし)。

変異(実装担当): 両ダイアログの `precheck` 削除 → Vitest 21 件・E2E 9 件が失敗 / `useJobDetailPage` の確認結果を常に `allowed` → Vitest 3 件・E2E 2 件が失敗 / `rerunOffered` を `true` 固定 → E2E 6 件が失敗。いずれも復元を確認。

再レビューは省略した。理由: 指摘対応で、ユーザーの決定どおりの変更であり、重要な分岐を変異で守っている。**ただし precheck と `jobActions` の入力は新規ロジックを含む**ため、フェーズ 10 の UI レビュー・フェーズ 12 のタスクレビューで見直す(ユーザーが再レビューする場合はその結果に従う)。

## 8. 未対応・申し送り

- 指摘 4(リース切れ時の自動更新の表示・更新ボタン): フェーズ 10。S2 の「更新」ボタンとあわせて扱う(0014 4 章 3)。
- **設計書追従の申し送り候補(フェーズ 11)**: 「削除を再実行」の条件(EP-02 での確認と `delete_job` がこのジョブであること)と、J2 の実行直前の再確認(DLG-4・削除の再実行)、失敗アラートの次の行動が操作の有無に連動すること、リース切れアラートの文言(「解放後に削除を再実行」の削除)、`jobActions` の入力 `deleteRerun`。**S1・S2 の「削除を再実行」には実行直前の再確認を入れていない**(現在の状態を表示している画面のため。同じ競合は残る)。
- **将来の課題**: Admin API で削除の再実行可否を導出する案(選択肢 ③)は、本タスクのスコープ外。別タスクの候補。
- 0016 8 章の未対応・申し送りは引き続き有効。
