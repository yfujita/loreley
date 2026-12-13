// ページの移動と「再試行」の後に、フォーカスを件数行の見出しへ移す(UI 5.7・8 章、SFE 8 章)。
// 検索の実行・データソースの変更では動かさない。
import { computed, nextTick, ref, watch, type Ref } from 'vue'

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
}) {
  const { conditions, result, setPage, refetchSearch, focusCountRow, focusKeyword } = options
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

  // 移動先の取得が終わってから移す(取得中は、前のページの結果が残っている)。
  watch(
    [isPageMovePending, isSettled],
    ([isPending, isNowSettled]) => {
      if (!isPending || !isNowSettled) return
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
