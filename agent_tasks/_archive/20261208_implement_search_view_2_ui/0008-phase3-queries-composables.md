# フェーズ 3: queries と composables(2026-12-13)

## 変更したファイル(`apps/web/`。すべて新規)

- `src/search/queries/{documents,placeholder,sources,document}.ts` と各テスト、`retry.test.ts`
- `src/search/composables/{useSearchConditions,useOutOfRangeRedirect,useConditionNotice}.ts` と各テスト(`useConditionNotice` はプランのファイル一覧にない追加。2 つの案内の「出す期間」を共通にする)
- `tests/support/search/{fetchStub,runComposable}.ts`(Vitest 専用)

## 使い方(フェーズ 4〜6 の実装者が読む)

```ts
const { conditions, submit, setSources, setPage, replacePage, isSourceLimitNoticeShown } =
  useSearchConditions({ refetchSearch: () => void search.refetch() })
const search = useSearchDocuments(conditions)
const { pageCorrectionNotice } = useOutOfRangeRedirect({ conditions, settledTotal: search.settledTotal, replacePage })
const sources = useSearchSources()
const preview = useDocumentPreview(documentId) // Ref<string | null>
```

- `submit(生の値)` は中で正規化する(長すぎれば何もしない)。`setSources([])` は「選択を外す」。`pageCorrectionNotice` は `{ requestedPage, lastPage } | null`。2 つの案内は条件の変更・ページ移動で自動で消える

## 呼び出し側(画面)の責任

1. **再試行中の表示(フェーズ 5・6)**: データのない失敗を `refetch()` すると、query-core は取得中に `error` を null、`status` を pending に戻す(ソースで確認。テストは未実施)。UI 5.9 の「再試行しています」とフォーカスの維持には、画面側で直前のエラーを保持する。対象は SEP-01・03 とプレビューの最初の読み込み
2. 検索の読み込み中は `isPending` でなく `isLoading`(未入力・長すぎるときも `isPending` は true)
3. 入力欄のエラーは `normalizeKeyword().isTooLong` と `conditions.isKeywordTooLong`(URL の復元)。入力欄の値は `conditions.keyword` の変化で上書きする(データソースの変更では上書きしない)
4. プレビュー: `useDocumentPreview` は pages で呼ぶ(SR-8)。閉じるときは `documentId` を null。分岐は `isFetchNextPageError` を `isError` より先。`isFetchingNextPage` の間は `fetchNextPage()` を呼ばない。`refetch()` は最初の読み込みの再試行にだけ使う
5. ページ移動後のフォーカス、`document.title`(`searchTitle`)、`data-view`(`viewOf`)は composables に含まれない

## 判断

- `refetch` は `useSearchConditions` に引数で渡す(composables は vue-query を import できない)
- 「今の key の最新の成功の件数」の判定は queries の `settledTotal` に置く。補正の監視は `flush: 'post'`
- 範囲外の補正(アプリの `replace`)では 50 件超の案内を消さない。直前の取得が失敗していたら前のデータを引き継がない

## 検証

メインエージェントが再実行: `typecheck`・`lint`・`format:check` 成功、`npm test` 215 ファイル・3850 件成功(+84)。E2E は実行していない(新しいモジュールはアプリの入口からまだ import されず、画面に影響しないため。プランのとおり)。

## 次にやること

フェーズ 3R(途中レビュー: code-reviewer → 対応 → test-reviewer)
