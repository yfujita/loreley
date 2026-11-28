# 0011 フェーズ 5: S1 データソース一覧・S2 詳細と DLG-1・DLG-2(削除の再実行を含む)・DLG-5

作成日: 2026-11-28 / 工程: 実施(フェーズ 5 完了)
ブランチ: `feature/implement-admin-view-sources`(PR #27 マージ後の `main` = `d57b269` から作成)/ 比較基準: `d57b269` / 終了時 HEAD: `bfbe4f2`(本記録のコミットは含まない)

## 1. 実施した作業の概要

0002 フェーズ 5 に従い、S1・S2 のスタブを本実装に差し替え、DLG-1(クロール起動)・DLG-2(削除。削除の再実行を含む)・DLG-5(ロック解放。`orphan` / `lease-expired` の variant。J2 側の呼び出しはフェーズ 7)を実装した。`code-implementer` が実装し、`code-reviewer`・`test-reviewer` を並列に実施して Important 4 件(コード 1・テスト 3)を修正し、再レビューで Critical・Important なしを確認した。S3・S4(`SourceCreatePage`・`SourceEditPage`)はフェーズ 6 のためスタブのまま。ユーザー確認が必要な方式変更は発生しなかった(下 6 章に確認事項 1 件)。

## 2. コミット

| コミット | 内容 |
| --- | --- |
| `c3a6832` | 実装(S1・S2・DLG-1/2/5・共通部品の拡張・テスト) |
| `bfbe4f2` | コード・テストレビューの修正(失敗時の再取得・実行ガード・期限表示・テストの追加と重複の削減) |

## 3. 変更ファイル(`apps/web/` 配下。68 ファイル、テスト 18 ファイルを含む)

- **S1・S2**: `src/admin/features/sources/`(`pages/{SourcesListPage,SourceDetailPage}.vue`、`components/{SourcesTable,SourceRowActions,LastCrawlCell,SourceSettingsCard,LockStateCard,LastJobCard,IndexCard}.vue`、`composables/{useSourcesListPage,useSourceDetailPage,useCronTimezone}.ts`、`models/{sourceRow,lastCrawl,settingsView}.ts`、`sourceActions.ts`)
- **ダイアログ**: `src/admin/dialogs/`(`crawl-start/{CrawlStartDialog.vue,CrawlOption.vue,crawlOptions.ts,refusal.ts}`、`source-delete/{SourceDeleteDialog.vue,SourceDeleteRerunDialog.vue,refusal.ts}`、`lock-release/{LockReleaseDialog.vue,refusal.ts}`、`operationFailure.ts`、`OperationFailureAlert.vue`、`useOperationDialog.ts`)
- **共通部品・既存の変更**: `components/confirm-dialog/{ConfirmDialog,TypeToConfirm,ConsequenceBox}.vue`(`ConsequenceBox` は新規)、`components/detail-card/DetailCard.vue`(新規。J2 でも使う)、`components/data-table/RowActions.vue`、`templates/{PageActions,PageHeader}.vue`・`types.ts`・4 テンプレート、`lib/{failureReasons,leaseExpiry}.ts`、`api/errors/describeError.ts`・`api/index.ts`、`queries/invalidation.ts`
- **テスト**: 各 `*.test.ts`、`tests/e2e/sources.spec.ts`(新規)・`shell.spec.ts`(変更)、`tests/support/routeStubs.ts`(新規)・`fixtures/{sources,jobs}.ts`(変更)

## 4. 検証(メインエージェントが再実行。`apps/web`)

| コマンド | 結果 |
| --- | --- |
| `gen:api:check`・`typecheck`・`lint`・`format:check`・`build` | 成功(build は JS 658.08KB・CSS 380.32KB 未圧縮。FMOD-U-11 の測定値) |
| `npm run test` | 128 ファイル・**2061 件**成功(フェーズ 4 後: 1948 件) |
| `npm run test:e2e` | **222 件**成功(フェーズ 4 後: 178 件) |

途中の経緯(正直に記録): 実装担当は初回に「E2E 全成功」と報告したが、メインエージェントの再実行で `shell.spec.ts` の横スクロールテストが再現して落ちた。原因は実装ではなくテストの測り方(1280px → 375px へ変えた直後、サイドバーの切り替え前に測っていた)で、切り替わりを待ってから測る形に直した。なお `opensearch.spec.ts` の「Tab の順」が負荷時に 1 回だけ落ちたと実装担当が報告している(単独の反復では成功。今回の変更と無関係とみなす)。

## 5. レビュー結果

- **初回(`d57b269..c3a6832`)**: code-reviewer は Critical 0・Important 1(結果不明と拒否のあと S2・S1 が再取得されず、同じルートへの導線が効かない)。test-reviewer は Critical 0・Important 3(削除の再実行ダイアログの失敗系、S2 から再実行ダイアログを開く導線、`status=null` でロック解放を出さない配線)。変異 17 件のうち生存 4 件(M12・M13・M17・M19)。
- **再レビュー(`c3a6832..bfbe4f2`)**: 両者とも **Critical・Important なし**。生存していた 4 件は検出に変わった。新規の変異試験 13 件のうち生存は 4 件(下表の Suggestion)。

指摘への対応(見送りの判断):

| 指摘 | 判断 |
| --- | --- |
| `status=null` で「ロックを解放…」を出さない(Suggestion。設計の読み方) | **現状維持。ユーザー確認事項**(6 章) |
| 削除受付スナックバーの文言「削除中と表示されます」(Suggestion) | 画面仕様 7.8 のまま。S1 の行は直後に「削除中」にならないことがあるため、設計書追従の申し送りに入れる |
| 4 ダイアログの重複(`onUpdate`・`isRefused`・アラートの結線、`RowActions`・`PageActions` の `onMenuAction`) | フェーズ 7(DLG-3・DLG-4 を足す)の前に共通化を検討する |
| `LockStateCard` の `queued` の渡し方が未検証(N6)、実行時ガードの回帰テスト(N7〜N9) | 見送り(ボタン無効のため実害小。ガードはコードで意図を残す)。N6 は余裕があればフェーズ 7 で S2 の `held_crawl` に 1 件 |
| `moveToDelete` の `expect.poll` 内でキー入力(Suggestion) | 見送り(103 件成功・実害なし)。不安定になったら `menuItem.focus()` に置き換える |
| `LastJobCard` の「まだクロールしていません」の文言が未検証(Nitpick) | 見送り(文言の優先度が低い) |
| 取消の 404 `job_not_found` が再取得対象外(Nitpick) | 見送り(J2 は表示時に 404 で notfound になる) |
| **S4 との相互作用(Suggestion)**: 失敗時の invalidate(`['sources']` prefix)が、アクティブな編集用クエリ `['sources','edit',id]` を `staleTime: Infinity` を無視して再取得する。S4 の保存が 409 `source_deleting`・404 `source_config_not_found`・結果不明になると、編集中に EP-02 が取り直され、404 なら「見つかりません」に切り替わって入力が失われうる | **フェーズ 6 の開始前に決める**(a: 失敗時の invalidate から `keys.sources.edit` を除外する `predicate` / b: `registerSource`・`updateSource` の失敗時は対象にしない)。フェーズ 6 の依頼文に含める |

## 6. 設計との差異・判断(設計書は改訂しない。Q2。追従は別タスクへ申し送り)

1. **ダイアログは `open()` を expose する形**(F 3.8 は props・イベント)。1 画面に 1 インスタンスで行ごとに対象が変わるため。遷移はダイアログ内で `useRouter`(R9 は vue-router を禁止していない)。DLG-4(フェーズ 7)の成功後の遷移は `emit` を足す。
2. **`describeError` に `existingJob` を追加**。`lock_held`・`lock_in_use` の既存ジョブ(ID・種別・状態・リース期限)を取るため。サーバーの値は型ガード後だけ使い、`message` は表示しない。
3. **`useOperationDialog.holdOpen`・`heldResult`**: EP-08 の `released=false` はダイアログを閉じず、成功文言・スナックバーも出さず、info のアラートにする(E 6.3)。
4. **失敗理由の日本語表記を `lib/failureReasons.ts` に置いた**(F は `features/jobs/catalogs/`)。S2 の直近のジョブも使うが features 同士は import できない(R8)ため。J2(フェーズ 7)が再利用・拡張する。
5. **`PageActions` に「要入力確認の操作は `⋮` メニュー」の規則**(sources 1.8)。`RowActions` と同じ。メニュー項目を選んだらメニューを閉じて `⋮` にフォーカスしてから通知する(ダイアログ閉鎖後のフォーカス復帰先を確保)。
6. **結果不明は E 6.5 の文言「操作が実行されたか確認できません」**。起動・削除・解放のいずれも再試行を出さない。導線は「ジョブ一覧で確認」「データソースの詳細で確認」。
7. **失敗時の再取得(E 5.8 の拡張。レビュー対応)**: 結果不明(`outcomeUnknown`)と、409 `lock_held`・`lock_in_use`・`source_deleting`、404 `source_config_not_found` のときも、成功時と同じ prefix を invalidate する(`shouldRefreshAfterFailure`)。E 6.5 の「S2 を再取得して確認する」導線のため。400・`maintenance_enabled`・`crawler_error` などでは再取得しない。
8. **`formatLeaseExpiry` に `queued` を追加**(F 3.5 の `expired` のみの形からの拡張)。実行待ち以外で期限が null・読めないときは「期限を確認できません」。既存ジョブの種別・状態が未知の値のときは生の文字列を出さず「…を確認できません」。
9. **`status=null` の S2**: 「削除中」判定も、編集・起動・削除も、「ロックを解放…」も出さない(`canReleaseLock`)。F は「操作(クロール起動・編集・削除など)」と書き、解放は明記がない。削除中でもロックが止まっていれば解放は出す。**ユーザー確認事項**: 設定が読めないデータソースで止まったロックが残ると、DLG-1 の `orphan`・`lease_expired` のアラートが「S2 で解放」を案内するのに S2 に入口がなく、行き止まりになりうる(EP-08 は設定なしでも解放できる)。出す方針なら `canReleaseLock` の `status` 条件を外すだけ。
10. **削除受付のスナックバーに「ジョブを表示」を追加**(sources 7.8 は文言のみ、E 5.8 は `job_id`)。
11. 「インデックス」カードの補足を具体化(B 3.1 の数え方が確定済みのため)。実行待ちのジョブは最終クロールの日時を出さない。
12. **S1 の 840px 未満の並べ替え**は、仕様の「ツールバーの並べ替えセレクト」ではなく Vuetify の `mobile` 標準のセレクト(ラベルは「ソート方式」)。自前のものと二重になったため。
13. 行の主操作の名前は `aria-label`「クロール起動(demo-handbook)」。
14. **ConfirmDialog の既存不具合を修正**: カードが `overflow: hidden` で最大高さがなく、画面より高いダイアログ(DLG-1 の両オプション展開・拒否アラートつき)で操作ボタンが画面外に切れていた。本文だけスクロールし、見出しとボタンは常に見えるようにした(E2E が修正なしで落ちることを確認)。
15. **E2E の幅テスト**: S1・S2 は 5 幅、ダイアログを開くのは 375・1280px の 2 点。`shell.spec.ts` の横スクロール検査は 404 ページで測る(S1・S2 は `sources.spec.ts` が担当)。

## 7. 実装時確認事項の結果

- **FMOD-U-5**(確認ダイアログ・行の操作の実ブラウザ確認。Chromium の E2E で確認): 初期フォーカスは要確認・標準=見出し、要入力確認(DLG-2)=入力欄、警告つき(DLG-5)=最初の入力。focus trap は Tab 20 回でも外へ出ない。警告つき・要入力確認は Esc・背面クリックで閉じない(`persistent`)、標準は Esc で閉じる。閉じると開いたボタン、`⋮` のメニュー項目から開いた場合は `⋮` へ戻る。失敗時のダイアログ内アラートへフォーカスが移る。`⋮` メニューは `aria-haspopup="menu"`・Enter で開く・↓ で項目へ・Esc で `⋮` へ戻る。**メニュー項目の DOM role は `listitem`**(Vuetify 標準。`menuitem` ではない。admin-view 7.4 の要求のうち `aria-haspopup`・矢印キー・Esc は満たす。`menuitem` にするなら `v-list-item` に `role="menuitem"` を足す。未対応=フェーズ 10 の a11y 確認で判断)。
- **`VInput` の `role="alert"`(0007 の共通決定事項)**: `hide-details="auto"` でも空の `role="alert"` の要素が DOM に残る。決定は「自前でヘルプ・エラーを出す入力欄は `hide-details` を付ける」。`TypeToConfirm` に反映済み(DLG-2 に `role=alert` が 0 件になることを E2E で確認)。**S3・S4 の入力欄(フェーズ 6)にも付ける**。
- **Detail テンプレートの stale アラートと次の要素の間隔**: S2 で実測 16px(実装時に確認。固定のテストは重複・CSS 固定のため削除)。Form は未実測(フェーズ 6)。
- **FARC-U-19(cron のタイムゾーン表示。UC-19)**: S1 の説明文と S2「実行周期」の補足に EP-14 の `cron_timezone` を表示(「Asia/Tokyo(Crawler の設定)で解釈」)。取得できないとき(`null`・EP-14 の失敗)は「適用されるタイムゾーンを取得できません」(操作は止めない)。応答待ちの間は何も出さない。実 API では未確認(フェーズ 10)。

## 8. 後続フェーズへの申し送り

- **フェーズ 6**(S3・S4): 開始前に 5 章の最終行(失敗時の invalidate と編集用クエリ)を決める。入力欄に `hide-details` を付ける。Form テンプレートの stale アラートと次の要素の間隔(16px)を実測する。S1・S2 の「編集」は `source-edit` へ遷移する(いまスタブ)。中間 UI レビュー 2 は、フェーズ 5 で作った S1・S2・ダイアログを初めて UI として確認する対象に含める(0003 7 章)。`status=null` のロック解放はユーザーの回答に従う。
- **フェーズ 7**: `LockReleaseDialog.open({ variant: 'lease-expired', job })` と `SourceDeleteRerunDialog.open(sourceId)` をそのまま J2 から使える。`DetailCard` を J2 のカードに再利用できる。`lib/failureReasons.ts` を J2 の見出しに使う。DLG-4 の成功後の遷移は `emit` を足す。DLG-3・DLG-4 を足す前に、4 ダイアログの重複(`onUpdate`・`isRefused`・アラートの結線、`onMenuAction`)の共通化を検討する。表の見出しの Space キー、`/jobs/%2e%2e` の復号(FMOD-U-9)は 0007 のとおり。
- **フェーズ 9**: ビルドサイズ(FMOD-U-11。JS 658.08KB・CSS 380.32KB 未圧縮。VDataTable・VMenu・VSelect・VCheckbox が入った分)。S1 のスキーマ・結果不明の扱いの網羅表。
- **フェーズ 10**: 実機(専用 compose)で S1・S2・DLG の通し操作、実 API の EP-02 の `cron_timezone`、実機のスクリーンリーダー、Firefox・Safari、320px のダイアログ(E2E は 375px まで)、`⋮` メニューの role(`listitem` vs `menuitem`)、幅を変えた直後の一瞬(Vuetify の `mobile` 更新前)に「データソースを登録」ボタンが本文からはみ出す件(最終状態には影響なし。気になれば折り返しを許す)。
- **設計書の追従改訂の申し送り候補**(別タスク。フェーズ 11 でまとめる): 上記 6 章の 1〜5・7・8・10〜15、`ErrorDescription.existingJob`、`describeError` の `diagnostic.code` を `refusal.ts` が読む運用、`hide-details` の決定、削除受付後に S1 の行が「削除中」にならない場合の文言。

## 9. 未対応事項

- 上記 5 章の見送り、6 章 9(ユーザー確認事項)、8 章のとおり。
- 実 API(専用 compose 環境)での確認、Firefox・Safari・スクリーンリーダーでの確認は未実施(フェーズ 10)。
- 作業ツリーに、停止した対話コマンド・dev サーバー・変異試験の復元漏れがないことを確認済み(5173・15173 は空き)。

## 10. 次のアクション

- ユーザー: `status=null` のロック解放(6 章 9)の方針と、PR の作成・base(0008 2 章。PR #27 はマージ済みなので base は `main`)を指示する。push・PR 作成は指示を受けてから。
- フェーズ 6(S3・S4。中間 UI レビュー 2 を含む)を `code-implementer` に依頼する。比較基準は本記録のコミットの SHA。
