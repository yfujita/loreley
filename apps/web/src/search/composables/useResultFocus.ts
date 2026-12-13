// ページの移動と「再試行」の後に、フォーカスを件数行の見出しへ移す(UI 5.7・8 章、SFE 8 章)。
// 検索の実行・データソースの変更では動かさない。
import { computed, nextTick, onBeforeUnmount, ref, watch, type Ref } from 'vue'
import { useRouter } from 'vue-router'

import { conditionsKey } from '@/search/composables/useConditionNotice'
import type { ResultState } from '@/search/lib/resultState'
import type { SearchConditions } from '@/search/lib/searchParams'

const hasRetryButton = (result: ResultState): boolean =>
  result.status === 'error' && result.error.isRetryable

/** 同じ要求の再送では直らない失敗。 */
const isRejected = (result: ResultState): boolean =>
  result.status === 'keyword_rejected' || (result.status === 'error' && !result.error.isRetryable)

export function useResultFocus(options: {
  conditions: Readonly<Ref<SearchConditions>>
  result: Readonly<Ref<ResultState>>
  /** `page` を、履歴を積んで変える(`useSearchConditions` の `setPage`) */
  setPage: (page: number) => Promise<void>
  /** 今の条件の SEP-01 を取り直す */
  refetchSearch: () => Promise<{ isSuccess: boolean }>
  focusCountRow: () => void
  focusKeyword: () => void
  /** 本文プレビューを表示している(閉じる動きが終わるまで) */
  isPreviewShown: Readonly<Ref<boolean>>
}) {
  const { conditions, result, setPage, refetchSearch, focusCountRow, focusKeyword } = options
  const { isPreviewShown } = options
  const isPageMovePending = ref(false)
  // 取得が終わり、結果かエラーを表示している。
  const isSettled = computed(() => {
    const current = result.value
    if (current.status === 'ready') return !current.isRefetching
    return current.status === 'error' && !current.isRetrying
  })

  // ページの取得中に別の検索をしたら、移さない。
  watch(
    () => conditionsKey({ ...conditions.value, page: 1 }),
    () => {
      isPageMovePending.value = false
    },
    { flush: 'sync' },
  )

  // ページの取得中に「戻る」「進む」をしたら、移さない。Router の履歴の通知は、この操作だけで届き(`push`・`replace` では
  // 届かない)、登録の順序によらず、画面の切り替えより先に呼ばれる。
  const stopHistoryListening = useRouter().options.history.listen(() => {
    isPageMovePending.value = false
  })
  onBeforeUnmount(stopHistoryListening)

  // 移動先の取得が終わってから移す(取得中は、前のページの結果が残っている)。
  // その行からプレビューを開いていたら、背後へフォーカスを移さず、閉じ終わるまで待つ。
  watch(
    [isPageMovePending, isSettled, isPreviewShown],
    ([isPending, isNowSettled, isPreviewStillShown]) => {
      if (!isPending || !isNowSettled || isPreviewStillShown) return
      isPageMovePending.value = false
      focusCountRow()
    },
    { flush: 'post' },
  )

  // 再試行できない失敗に変わると「再試行」のボタンが消えて、フォーカスが body に落ちる。
  // `refetch()` が終わった時点では画面がまだ変わっていないので、`retry` ではなく表示の変化で見る。
  watch(
    [() => conditionsKey(conditions.value), result],
    ([key, current], [previousKey, previous]) => {
      const isRetryRejected = key === previousKey && hasRetryButton(previous) && isRejected(current)
      // 利用者が他の要素に移っていたら奪わない。
      if (!isRetryRejected || document.activeElement !== document.body) return
      // キーワードを断られたときは件数行の見出しがなく、エラーは入力欄に出る。
      if (current.status === 'keyword_rejected') focusKeyword()
      else focusCountRow()
    },
    { flush: 'post' },
  )

  async function changePage(page: number): Promise<void> {
    await setPage(page)
    // Query が移動先の条件に切り替わるのを待つ。前のページの「取得済み」で、すぐに移さないため。
    await nextTick()
    isPageMovePending.value = true
  }

  /** 成功したら見出しへ移す。再試行できる失敗なら、フォーカスは「再試行」のボタンに残る。 */
  async function retry(): Promise<void> {
    const keyBeforeRetry = conditionsKey(conditions.value)
    const { isSuccess } = await refetchSearch()
    // 送っている間に条件が変わったら、結果は別の検索のものになる。
    if (!isSuccess || conditionsKey(conditions.value) !== keyBeforeRetry) return
    await nextTick()
    focusCountRow()
  }

  return { changePage, retry }
}
