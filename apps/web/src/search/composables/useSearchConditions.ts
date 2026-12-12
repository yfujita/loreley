// URL と検索の条件の同期(SFE 5.6)。URL が条件の正で、利用者の操作は `push`(履歴を積む)、
// アプリによる正規化・補正は `replace`(履歴を積まない)。
import { computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { conditionsKey, useConditionNotice } from '@/search/composables/useConditionNotice'
import { normalizeKeyword } from '@/search/lib/keyword'
import {
  isSearchTarget,
  readConditions,
  toUrlQuery,
  type SearchConditions,
} from '@/search/lib/searchParams'

export function useSearchConditions(options: {
  /** 今の条件の SEP-01 を取り直す。条件を変えずに「検索」を押したときに呼ぶ */
  refetchSearch: () => void
}) {
  const route = useRoute()
  const router = useRouter()

  const readResult = computed(() => readConditions(route.query))
  const conditions = computed(() => readResult.value.conditions)
  const currentKey = computed(() => conditionsKey(conditions.value))
  const sourceLimitNotice = useConditionNotice<true>(currentKey)

  watch(
    readResult,
    ({ canonicalQuery, isCanonical, isSourceLimitExceeded }) => {
      // URL を置き換えた後の読み直しでは超過が分からなくなるので、置き換えの前に控える。
      if (isSourceLimitExceeded) sourceLimitNotice.showFor(currentKey.value, true)
      if (!isCanonical) void router.replace({ query: canonicalQuery })
    },
    { immediate: true },
  )

  async function pushConditions(
    next: Pick<SearchConditions, 'keyword' | 'sourceIds' | 'page'>,
  ): Promise<void> {
    await router.push({ query: toUrlQuery(next) })
  }

  /**
   * 「検索」の実行。入力が長すぎるときは何もしない(エラーは入力欄が出す)。
   * URL が変わらないときは、検索の対象なら取り直す(同じ場所への `push` では再描画されないため)。
   */
  async function submit(rawKeyword: string): Promise<void> {
    const keyword = normalizeKeyword(rawKeyword)
    if (keyword.isTooLong) return

    const next = { ...conditions.value, keyword: keyword.text, page: 1 }
    if (conditionsKey(next) !== currentKey.value) {
      await pushConditions(next)
      return
    }
    // `refetch()` は Query の `enabled: false` を無視するので、ここで判定する。
    if (isSearchTarget(conditions.value)) options.refetchSearch()
  }

  /** データソースの選択を反映する(空は選択を外す)。選択が変わらなければ、ページも変えない。 */
  async function setSources(sourceIds: readonly string[]): Promise<void> {
    const next = { ...conditions.value, sourceIds }
    if (conditionsKey(next) === currentKey.value) return
    await pushConditions({ ...next, page: 1 })
  }

  async function setPage(page: number): Promise<void> {
    await pushConditions({ ...conditions.value, page })
  }

  /** 応答によるページの補正(範囲外)。利用者の操作ではないので、表示中の案内は残す。 */
  async function replacePage(page: number): Promise<void> {
    const next = { ...conditions.value, page }
    if (sourceLimitNotice.content.value) sourceLimitNotice.showFor(conditionsKey(next), true)
    await router.replace({ query: toUrlQuery(next) })
  }

  return {
    conditions,
    /** 「先頭の 50 件で検索しています」の案内を出すか */
    isSourceLimitNoticeShown: computed(() => sourceLimitNotice.content.value === true),
    submit,
    setSources,
    setPage,
    replacePage,
  }
}
