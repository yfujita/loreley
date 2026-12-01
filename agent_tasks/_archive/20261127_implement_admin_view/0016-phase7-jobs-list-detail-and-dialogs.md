# 0016 フェーズ 7: J1 ジョブ一覧・J2 詳細と DLG-3(取消)・DLG-4(再実行)

作成日: 2026-11-29 / 工程: 実施(フェーズ 7 完了)
ブランチ: `feature/implement-admin-view-jobs`(PR #29 マージ後の `main` = `1edcc2c` から作成)/ 比較基準: `1edcc2c` / 終了時 HEAD: `95cbf27`(本記録のコミットは含まない)

## 1. 実施した作業の概要

0002 フェーズ 7 に従い、J1・J2 のスタブを本実装に差し替え、DLG-3(取消)・DLG-4(再実行)を実装した。J2 から DLG-5(リース切れ版)と削除の再実行を呼ぶ。着手前に、0011・0013 で「DLG-3・DLG-4 を足す前に検討する」とされた 4 ダイアログの重複を共通化した(コミット A)。`code-implementer` が実装し、`code-reviewer`・`test-reviewer`(変異 52 件)を並列に実施。Critical なし、Important 2 件(いずれもテスト不足)と Suggestion・Nitpick を修正した。ユーザー確認が必要な方式変更は発生しなかった。

## 2. コミット

| コミット | 内容 |
| --- | --- |
| `a4912b1` | A: 共通化(`useActionMenu`、`useOperationDialog.onUpdateOpen`、`isRefusedFailure`) |
| `0a8a71e` | B: J1・J2・DLG-3・DLG-4 の実装とテスト |
| `95cbf27` | コード・テストレビューの修正 |

## 3. 主な変更ファイル(`apps/web/` 配下)

- **共通化(A)**: `src/admin/composables/useActionMenu.ts`、`components/data-table/RowActions.vue`、`templates/PageActions.vue`、`dialogs/{useOperationDialog,operationFailure}.ts`、4 ダイアログの `.vue`(`CrawlStartDialog` は B)
- **jobs**: `src/admin/features/jobs/`(`jobsParams`・`jobActions`・`catalogs/`・`models/`・`composables/{useJobsListPage,useJobDetailPage}`・`components/{JobsTable,JobStatusCell,OptionTags,FailureAlert,JobSummaryCard,RegistrationCard,DeletionCard,LockCard}`・`pages/{JobsListPage,JobDetailPage}`)
- **ダイアログ**: `dialogs/job-cancel/{JobCancelDialog.vue,refusal.ts}`、`dialogs/job-rerun/{JobRerunDialog.vue,rerunOptions.ts,refusal.ts}`、`crawl-start/crawlOptions.ts`(`CRAWL_OPTION_TEXTS`。DLG-1 と DLG-4 で共有)
- **共有部品・データ層**: `DetailCard`(`title-aside` スロット)、`WarningList`(`link`)、`templates/ListPage.vue`(`filters` スロット)、`api/errors/describeError.ts`(`finishedJobStatus`)、`queries/invalidation.ts`(失敗時の再取得に `job_not_cancellable`・`job_not_found`)
- **テスト**: 各 `*.test.ts`、`tests/e2e/jobs.spec.ts`(新規 109 件)、`shell.spec.ts`・`sources.spec.ts`(J2 の API モック追加・J1 のクエリ正規化への追従)、`tests/support/fixtures/jobs.ts`(`overWindow()`)

## 4. 判断・設計との差異(設計書は改訂しない。Q2。追従は別タスクへ申し送り)

1. **警告カードの位置**: 仕様 2.2 の図は「概要 → 警告」だが、2.7 の明文とモックは「警告は概要の上」。後者に従った(2.2 の図が古い)。
2. **J2 の「更新」・自動更新の表示**: 実行待ち・実行中でリース切れでないときに出す。リース切れは保存上 `running` なのでポーリングは続くが、表示は出さない(仕様 2.3 のとおり)。**表示とポーリングが食い違う**(コードレビュー指摘)。仕様どおりなので現状維持とし、設計書追従で判断を残す。
3. **補足文の新規文言**: `source_missing`・`source_deleting` の失敗の「再実行できません」、`status`・`job_type` が null のときに操作を出さない理由、導出値が null のとき。E 6.7 の範囲。
4. **再実行の無効理由**: 仕様 2.3 は「新しいジョブ(ジョブ ID)があるため」だが、EP-10 に新しいジョブの ID がないため ID を除いた。
5. **取消の成功文言**: 応答の `status` で分ける(200 `cancelled`=「取消しました」、202=「取消を要求しました…」)。409 `job_already_finished` は `details.status` の日本語表記を添えて成功扱い。
6. **DLG-4**: 実行ボタンは常に「同じ指定で再実行」(失敗後の再試行可のときだけ「再試行」)。成功時はスナックバーなしで新ジョブの J2 へ。
7. **J1 の窓上限**: `page × size > 10,000` の `page` は 1 に正規化。`total` が `window_limit` を超えるときは件数を切り詰め「表示できるのは先頭 N 件までです」を出す(jobs 仕様に記述なし。documents 仕様 199 行が Admin API 設計へ委ねる件で、E 5.6「画面が守る」に従った)。
8. **J1 の絞り込み 0 件**: ViewState `empty` ではなく `ready` のまま表の位置に専用ブロック(`j1-state-filtered-empty`)。
9. **J1 の列の省略**: カード幅は `useContainerWidth`。全列表示の下限は設計の 920px(実測 1145〜1250px の 10 点で表内スクロールなし。Chromium 実機での最小幅の再測定は未)。
10. **jobAlerts**: リース切れのソース削除ジョブは「削除は進みません…『削除を再実行』でやり直せます」。`job_type=null` は操作を案内しない中立文(仕様 2.6 は種別を区別しない小さな差)。
11. **DLG-3 の拒否**: EP-07 に来ない拒否(`maintenance_enabled` など)用の文面を持たず、`crawlerCallFailure`(結果不明・crawler_*・想定外)だけを共有。再取得の導線は「最新の状態を取得」。
12. **J2 の登録結果リンク**: スキップ・サイズ超過・エラーの値から X1(`documents?source=…&tab=skipped|oversize|extract-failed`)へ。X1 はフェーズ 8 で実装し一致を確認する。
13. **ビルドサイズ(FMOD-U-11)**: JS 775.70KB・CSS 399.28KB(未圧縮)。フェーズ 6 の 718.92KB・395.06KB から +56.78KB・+4.22KB。

## 5. 検証(メインエージェントが再実行。`apps/web`。HEAD `95cbf27`)

`gen:api:check`・`typecheck`・`lint`・`format:check`・`build` 成功。`npm run test` 161 ファイル・**2561 件**(フェーズ 6: 2382 件)、`npm run test:e2e` **354 件**(245 件)成功。5173・15173 は空き、残プロセスなし。

途中の記録(正直に): 実装担当の初回の E2E 実行(344/345)では `sources.spec` の 1 件が負荷時に落ちた。メインエージェントの再実行では別の `opensearch.spec`(フォーカスリング)が落ちた(単独 3 回成功)。毎回別のテストが負荷時だけ落ちる既存のばらつき(0011 にも記録)。最終の再実行では全件成功。修正対応では `JobRerunDialog.test.ts` に、前のテストの閉じたダイアログを拾う不安定さがあり、`dialog()` を最後の要素に、遷移確認を `vi.waitFor` に直した。

## 6. レビュー結果

- **`code-reviewer`**(`1edcc2c..0a8a71e`): Critical・Important なし。Suggestion 5(EP-07 に来ない拒否の文面、取消アラートの「一覧を更新」、リース切れ判定の 3 重複、ポーリングと表示の食い違い、設計との差異の確認)、Nitpick 4。ポーリングの件と `<dt>` に `<dd>` 2 つの件以外を修正。A の共通化は挙動を変えていないと確認。
- **`test-reviewer`**: Critical なし、Important 2(I-1 J1 の窓上限が未検証、I-2 画面→ダイアログの結線(`sourceId`・DLG-4 の指定)が未検証)。変異 52 件のうち 41 検出・11 生存。I-1・I-2、S-1(J2 の queued 取消)、S-2(`resetPageOn`)、S-3、S-4(名前と内容の不一致。実態は「フォーカスが戻る」)、N-3(`%2e` の混在表記)を修正。追加テストが変異で落ちることを確認(I-1: 2 件、S-2、I-2: 4 件)。見送り: N-1(到達しない実行ガード)、N-2(等価変異)、`jobs.spec.ts` の分割。
- **再レビューは省略**: Important はテスト不足のみで、追加テストが変異で守られている。コード側は Suggestion レベルの小修正(0013・0014 と同じ判断)。ただし `jobAlerts` の `job_type=null` の中立化は指示より一歩広い(実装担当の申告。戻す箇所は `staleConsequence`・`lockReleasedRetry`)。

## 7. 実装時確認事項の結果

- **FARC-U-2**(`VDataTableServer`): 初期表示で二重取得しない、`th[aria-sort]` が 1 つで「開始」が降順、並べ替えで昇順・降順が切り替わる、単一ソートは `must-sort`。E2E で確認。
- **FMOD-U-9**: `/jobs/.`・`/jobs/%2e` はブラウザが `/jobs/` に正規化して J1、`/jobs/..`・`%2e%2e`・`.%2e`・`%2e.` は `/admin/` に正規化されて D1。どれも `jobs` 配下の EP は呼ばれない。アプリ内リンクで `job_id=..` の J2 へ移ると取得せず「見つかりません」。`my.job` は取得できる。
- **0013 4 章(J2 の `notfound`)**: `detail` は `ready`・`stale` のときだけ。`ready` → `notfound` で見出しの操作・状態タグ・ロックカードが消えることを Vitest と E2E で確認。
- **`status=null`**: タグ・操作を出さず、J1 は「—」、J2 は読めない件数を「—」。**`stalled=true` かつ `lease_expires_at=null`**: 「期限を確認できません(期限切れ)」。

## 8. 未対応・申し送り

- **フェーズ 8**: X1 の `documentTabs` の kebab ID と J2 のリンク(`tab=skipped|oversize|extract-failed`)の一致。X1 の `notfound` 再取得 404 でタブ・件数が残らないか(0013 4 章)。
- **フェーズ 10(実機)**: 実 API の `job_already_finished` の `details.status`・`warnings[]` の実形、`released=false`、リース切れ表示、J1 全列表示の最小幅の実測、`⋮` メニューの role(0013)、0014 10 章の項目。S2 の「更新」ボタンと最終更新日時(0014 4 章 3)は引き続き**フェーズ 10 まで**。
- **UI レビュー**(`web-ui-reviewer`)はフェーズ 10 でまとめる(0002 6 章)。J1・J2・DLG-3・DLG-4 は E2E のスクリーンショットでのみ実装担当が目視確認済み。
- **残る重複**: `lib/failureReasons.ts` と jobs の `jobStatus.ts`・sources の `lastCrawl.ts` のタグ導出(R8 により features 間で import 不可。`lib/` へ寄せる案)。
- **見送り**: `<dt>` に `<dd>` 2 つ(DLG-4。a11y 上許容)、テストの N-1・N-2、`jobs.spec.ts`(約 2000 行)の分割、J1 の窓上限の E2E(単体のみ)。
- **設計書追従の申し送り候補(フェーズ 11)**: 上記 4 章の 1〜13、`ErrorDescription.finishedJobStatus`、jobs 仕様 2.2 の図(警告の位置)、リース切れ時のポーリングと表示の方針(4 章 2)。
- 0011・0013・0014 の見送りは引き続き有効。

## 9. 次のアクション

- ユーザー: 本ブランチの push と PR の作成・base(`main`)を指示する(指示を受けるまで行わない)。
- フェーズ 8(X1 文書確認ビュー)。比較基準は本記録のコミットの SHA。
