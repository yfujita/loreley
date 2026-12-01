// 範囲外の `page`(ブックマーク後に件数が減った・URL の直接編集)を、最終ページへ直す(E 5.6・F 3.5)。
// `parsePage` は URL だけで判断できる不正値(桁あふれ・窓の上限超え)しか正せない。件数は取得して初めて分かるので、
// 取得結果の件数が `page` に届かないとき、履歴を積まずに(`replace`)最終ページへ置き換える。
// 置換後の `page` は範囲内なので、再び置換しない(ループしない)。
//
// 注意: `VDataTableServer`(Vuetify)も、`page` が `pageCount` を超えると自分で `update:page`(`pageCount` へ)を発火する。
// 履歴を積まない `replace` になるのは、この composable の `watch` が先に走り、`update()` の `pending` 経由で
// 後続(Vuetify の `update:page`)が置き換わる、という順序に依存している。
// この順序は E2E(範囲外の `page` で `goBack` しても `page=9` に戻らない)で担保している。
import { computed, watch, type Ref } from 'vue'

/** 最終ページ。件数が 0 のときは 1 ページ目。 */
export function lastPageOf(itemsLength: number, itemsPerPage: number): number {
  return Math.max(1, Math.ceil(itemsLength / itemsPerPage))
}

export function useLastPageRedirect(options: {
  /**
   * ページングが数える件数。確定した取得結果がないとき(取得中・仮表示・失敗・404)は `null`
   * (前回の別条件の件数で、現在の `page` を誤って直さない)。
   */
  settledItemsLength: Readonly<Ref<number | null>>
  page: Readonly<Ref<number>>
  itemsPerPage: Readonly<Ref<number>>
  /** `page` を履歴を積まずに変える */
  replacePage: (page: number) => Promise<void>
}): void {
  const { settledItemsLength, page, itemsPerPage, replacePage } = options

  const lastPage = computed(() =>
    settledItemsLength.value === null
      ? null
      : lastPageOf(settledItemsLength.value, itemsPerPage.value),
  )

  watch(
    [lastPage, page],
    () => {
      if (lastPage.value === null || page.value <= lastPage.value) return
      void replacePage(lastPage.value)
    },
    { immediate: true },
  )
}
