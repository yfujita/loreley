// 範囲外の `page`(ブックマーク後に件数が減った・URL の直接編集)を、最終ページへ直す(E 5.6・F 3.5)。
// `parsePage` は URL だけで判断できる不正値(桁あふれ・窓の上限超え)しか正せない。件数は取得して初めて分かるので、
// 取得結果の件数が `page` に届かないとき、履歴を積まずに(`replace`)最終ページへ置き換える。
// 置換後の `page` は範囲内なので、再び置換しない(ループしない)。
//
// 注意: `VDataTableServer`(Vuetify)も、`page` が `pageCount` を超えると自分で `update:page`(`pageCount` へ)を発火する。
// その件数はキャッシュ・仮表示の古い件数のことがあるので、`AdminDataTableServer` が、範囲外の `page` のときの通知を止める
// (この補正だけが URL を直す。単体テスト・E2E で担保)。念のため、`useListParams.update` も、反映待ちの `replace` と
// 同じ条件への `push` を無視し、順序によらず履歴を積まない。
//
// 補正するのは、最新の取得が成功して完了した件数だけ(`settledItemsLength`)。キャッシュの表示中の件数では直さない。
import { computed, watch, type Ref } from 'vue'

/** 最終ページ。件数が 0 のときは 1 ページ目。 */
export function lastPageOf(itemsLength: number, itemsPerPage: number): number {
  return Math.max(1, Math.ceil(itemsLength / itemsPerPage))
}

export function useLastPageRedirect(options: {
  /**
   * ページングが数える件数。最新の取得が成功して完了していないとき(取得中・キャッシュの再取得中・仮表示・失敗・404)は `null`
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
