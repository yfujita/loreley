// ページの移動と「再試行」の後に、フォーカスを件数行の見出しへ移す(UI 5.7・8 章、SFE 8 章)。
// 検索の実行・データソースの変更では動かさない。
import { nextTick, ref, watch, type Ref } from 'vue'

import { conditionsKey } from '@/search/composables/useConditionNotice'
import type { SearchConditions } from '@/search/lib/searchParams'

export function useResultFocus(options: {
  conditions: Readonly<Ref<SearchConditions>>
  /** 取得が終わり、結果かエラーを表示している */
  isSettled: Readonly<Ref<boolean>>
  /** `page` を、履歴を積んで変える(`useSearchConditions` の `setPage`) */
  setPage: (page: number) => Promise<void>
  /** 今の条件の SEP-01 を取り直す */
  refetchSearch: () => Promise<{ isSuccess: boolean }>
  focusCountRow: () => void
}) {
  const { conditions, isSettled, setPage, refetchSearch, focusCountRow } = options
  const isPageMovePending = ref(false)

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

  async function changePage(page: number): Promise<void> {
    await setPage(page)
    // Query が移動先の条件に切り替わるのを待つ。前のページの「取得済み」で、すぐに移さないため。
    await nextTick()
    isPageMovePending.value = true
  }

  /** 成功したら見出しへ移す。失敗したら、フォーカスは「再試行」のボタンに残る。 */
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
