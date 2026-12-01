# 0013 PR #28 のレビューへの対応

作成日: 2026-11-29 / 工程: 実施(ユーザーのレビュー指摘への対応)
ブランチ: `feature/implement-admin-view-sources` / 対象 PR: https://github.com/yfujita/loreley/pull/28(HEAD `08841f5` のレビュー)

## 1. 指摘の評価と対応

ユーザーのレビュー(Request Changes 相当。Critical 0・Important 1・Minor 3)を、コードで事実確認した。すべて妥当と判断し対応した。

| # | 指摘 | 事実確認 | 対応 |
| --- | --- | --- | --- |
| Important-1 | S2 の再取得が 404 のとき、前回データに基づく操作・状態タグが見出しに残る | **事実**。`resolveViewState` は 404 で、データがあっても `notfound` を返す。一方 `detail` は `query.data` をそのまま返し、`PageHeader` は `ViewStateBody` の外にあるため、本文は「見つかりません」・見出しは操作つきになる | `useSourceDetailPage` の `detail` を、`viewState.kind` が `ready`・`stale` のときだけ返す。`stale` の操作維持は変えない。見出し・`document title` は route の `sourceId`、パンくずは `meta.parent` から出る |
| Minor-1 | `PageActions` のメニュー項目が `disabledReason` を見ていない | 事実 | `:subtitle`・`:disabled` を追加。実測で、無効項目でもプログラムからの `click()` は通知されたため、`onMenuAction` に早期 return を追加(`RowActions` にも同じガード。指摘への追加) |
| Minor-2 | 再試行可能な失敗のあとも実行ボタンの文言が変わらない | 事実。設計 E 6.1・6.3 は「実行ボタンを再試行として残す」 | `operationFailure.ts` に `executeLabelFor(failure, defaultLabel)` を追加し、DLG-1・DLG-2・削除の再実行・DLG-5 で使う。`canRetry=true` のとき「再試行」 |
| Minor-3 | `status=null` の旧仕様のコメント | 事実(`sourceActions.ts`・`LockStateCard.vue`。さらに `fixtures/sources.ts` にも) | コメントを現行方針(ロック解放の可否はロック状態だけで決まり、`status` に依存しない)に修正。`grep` で他に残っていないことを確認 |

PR 本文の確認事項への回答(レビューより): 削除・ロック解放の操作可能条件、結果不明時の再試行防止、二重送信防止は問題なし。失敗時の invalidate の分類は妥当。メニューの DOM role(`listitem`)は修正推奨だが、フェーズ 10 での対応でよい。

## 2. 変更ファイル(`apps/web/` 配下)

- ソース: `src/admin/features/sources/composables/useSourceDetailPage.ts`、`templates/PageActions.vue`、`components/data-table/RowActions.vue`、`dialogs/operationFailure.ts`・`crawl-start/CrawlStartDialog.vue`・`lock-release/LockReleaseDialog.vue`・`source-delete/{SourceDeleteDialog,SourceDeleteRerunDialog}.vue`、`features/sources/sourceActions.ts`・`components/LockStateCard.vue`(コメントのみ)
- テスト: 新規 `useSourceDetailPage.test.ts`(3 件: `ready`・`stale` で操作が残る・`ready` → `notfound` で `detail`・`actions`・`lockView` が空)。変更 `PageActions.test.ts`(無効項目)・`CrawlStartDialog.test.ts`(既存の 503 のテストを拡張。ボタンが「再試行」になり再度 EP-06 を呼ぶ)・`tests/e2e/sources.spec.ts`(初回 200 → DLG-1 が `lock_held` 拒否 → invalidate → 再取得 404 で、「見つかりません」・`h1` は識別子のみ・操作・ロック解放・ロック状態カードが出ない)・`tests/support/fixtures/sources.ts`(コメント)・`tests/support/routeStubs.ts`(`EMPTY_ROUTE_STUBS`)
- 変異確認(実装担当): `ready`・`stale` 以外でも `detail` を返すと、Vitest と E2E の両方が落ちる(確認後に復元)。

## 3. 検証(メインエージェントが再実行。`apps/web`)

`gen:api:check`・`typecheck`・`lint`・`format:check`・`build` 成功。`npm run test` 129 ファイル・2064 件成功(0012 の 2060 件から +4)。`npm run test:e2e` 223 件成功(222 から +1)。5173・15173 は空き。レビュー(code・test)は、指摘がレビュー済みの小さな修正で、追加テストが変異で守られているため再依頼しなかった。

## 4. 他画面の同種の問題(実装担当の確認)

- S1・D1・O1: 同種の問題なし(EP が 404 にならない、または見出しの操作がデータに依存しない)。
- **J2(フェーズ 7)**: 見出しの操作(取消・再実行・ロック解放)と状態タグが本文の外に出る構造で、`job_not_found` の再取得 404 が起きうる。`useJobDetailPage` の `detail` も `ready`・`stale` のときだけ使い、Vitest で `ready` → `notfound` を 1 件確認する。
- **X1(フェーズ 8)**: `source_config_not_found` の再取得で、タブ・件数が残らないか確認する。
- S4(フェーズ 6): `useSourceEditQuery` の `gcTime: 0` と、404 でフォームを出さない仕様で、同種の問題は起きにくい(ただし 0011 の 5 章の invalidate の件は別途フェーズ 6 の開始前に決める)。

## 5. 見送り・未対応事項

- メニュー項目の DOM role(`listitem` → `menuitem`): フェーズ 10(a11y の確認とあわせて)。
- ダイアログの共通化: フェーズ 7 の DLG-3・DLG-4 を足す前に検討(レビューも同意見)。
- 編集用クエリの invalidate(0011 の 5 章): フェーズ 6 の開始前。案 a(失敗時の invalidate から `keys.sources.edit` を除外)を想定。
- 実 API による確認: フェーズ 10。
- 設計書追従の申し送り候補に追加: 見出しの操作・状態タグは `ready`・`stale` のときだけ出す(`notfound` の再取得 404 の扱い)。

## 6. 次のアクション

- 本対応を PR #28 に push する(ユーザーの指示「レビュー指摘に対応」の範囲。同じ PR への修正)。ユーザーが再レビューする。
- マージ後、フェーズ 6(S3・S4)を開始する。
