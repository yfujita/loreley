// 範囲外の `page`(URL の直接編集・件数が減った後の再読み込み)を、応答の件数で直す(SFE 5.6)。
// Admin の `useLastPageRedirect` と同じ考え方で、最新の取得が成功して完了した件数だけを使う。
import { computed, watch, type Ref } from 'vue'

import { conditionsKey, useConditionNotice } from '@/search/composables/useConditionNotice'
import { correctOutOfRangePage } from '@/search/lib/pagination'
import type { SearchConditions } from '@/search/lib/searchParams'

/** 「指定のページはないため…」の案内に出すページ番号(UI 5.8)。 */
export type PageCorrectionNotice = { requestedPage: number; lastPage: number }

export function useOutOfRangeRedirect(options: {
  conditions: Readonly<Ref<SearchConditions>>
  /** `useSearchDocuments` の `settledTotal` */
  settledTotal: Readonly<Ref<number | null>>
  /** `page` を履歴を積まずに変える(`useSearchConditions` の `replacePage`) */
  replacePage: (page: number) => Promise<void>
}) {
  const { conditions, settledTotal, replacePage } = options
  const currentKey = computed(() => conditionsKey(conditions.value))
  const notice = useConditionNotice<PageCorrectionNotice>(currentKey)

  watch(
    [settledTotal, () => conditions.value.page],
    ([total, page]) => {
      if (total === null) return
      const correction = correctOutOfRangePage(page, total)
      if (correction === null) return
      if (correction.isNoticeNeeded) {
        notice.showFor(conditionsKey({ ...conditions.value, page: correction.page }), {
          requestedPage: page,
          lastPage: correction.page,
        })
      }
      void replacePage(correction.page)
    },
    // `post`: URL が変わった直後は、Query がまだ前の条件の件数を返す。Query が新しい条件に切り替わった後で
    // 判定しないと、前の条件の件数で新しい `page` を直してしまう。
    { immediate: true, flush: 'post' },
  )

  return {
    /** 出していないときは null */
    pageCorrectionNotice: notice.content,
  }
}
