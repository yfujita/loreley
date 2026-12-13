// 条件についての案内(範囲外のページ・50 件超。UI 5.8)の表示の期間。
// 案内を出した条件を表示している間だけ出し、条件の変更・ページの移動で消す(戻っても出し直さない)。
// 案内はアプリが URL を置き換えるときに出すので、置き換え先の条件に結び付ける(置き換えで消えないように)。
import { computed, shallowRef, watch, type ComputedRef, type Ref } from 'vue'

import { toUrlQuery, type SearchConditions } from '@/search/lib/searchParams'

/** 正規の形の URL が同じになる条件を、同じ文字列にする。 */
export function conditionsKey(
  conditions: Pick<SearchConditions, 'keyword' | 'sourceIds' | 'page'>,
): string {
  return JSON.stringify(toUrlQuery(conditions))
}

export function useConditionNotice<TContent>(currentKey: Readonly<Ref<string>>): {
  /** 出していないときは null */
  content: ComputedRef<TContent | null>
  showFor: (key: string, content: TContent) => void
} {
  const notice = shallowRef<{ key: string; content: TContent } | null>(null)

  watch(currentKey, (key) => {
    if (notice.value?.key !== key) notice.value = null
  })

  return {
    content: computed(() => (notice.value?.key === currentKey.value ? notice.value.content : null)),
    showFor(key, content) {
      notice.value = { key, content }
    },
  }
}
