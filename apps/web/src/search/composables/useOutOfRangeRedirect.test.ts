// 範囲外のページの補正(SFE 5.6・9.1)。ページと同じつなぎ方(条件の同期・SEP-01 の Query・補正)で動かし、
// ルーターの `push`・`replace` を記録して確かめる。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import { effectScope, nextTick, ref, watch } from 'vue'

import { useSearchDocuments } from '@/search/queries/documents'

import {
  apiErrorResponse,
  deferredResponse,
  jsonResponse,
  useSearchFetchStub,
  type Responder,
} from '../../../tests/support/search/fetchStub'
import { searchResults } from '../../../tests/support/search/fixtures/searchResults'
import { runComposable } from '../../../tests/support/search/runComposable'
import { useOutOfRangeRedirect } from './useOutOfRangeRedirect'
import { useSearchConditions } from './useSearchConditions'

const stub = useSearchFetchStub()

const resultsOf = (total: number) => ({ ...searchResults.mixed(), total })
const totalOf = (total: number): Responder => jsonResponse(resultsOf(total))

async function mountAt(initialPath: string) {
  const mounted = await runComposable(
    () => {
      const conditions = useSearchConditions({ refetchSearch: () => void search.refetch() })
      const search = useSearchDocuments(conditions.conditions)
      const redirect = useOutOfRangeRedirect({
        conditions: conditions.conditions,
        settledTotal: search.settledTotal,
        replacePage: conditions.replacePage,
      })
      return { ...conditions, ...redirect, search }
    },
    { previousPath: '/?q=previous', initialPath },
  )
  await flushPromises()
  return { ...mounted, page: mounted.result }
}

describe('補正する場合', () => {
  it('最後のページに履歴を積まずに置き換えて取り直し、指定と最後のページの案内を出す', async () => {
    stub.respondWith(totalOf(25))

    const { page, router, push, replace } = await mountAt('/?q=経費&page=9')

    await vi.waitFor(() => expect(stub.requests).toHaveLength(2))
    await flushPromises()
    expect(replace).toHaveBeenCalledExactlyOnceWith({ query: { q: '経費', page: '3' } })
    expect(push).not.toHaveBeenCalled()
    expect(stub.searchParamsOf(1).get('offset')).toBe('20')
    expect(page.pageCorrectionNotice.value).toEqual({ requestedPage: 9, lastPage: 3 })

    router.go(-1)
    await flushPromises()
    expect(router.currentRoute.value.query).toEqual({ q: 'previous' })
  })

  it('10,000 件を超えるときの最後のページは 1000', async () => {
    stub.respondWith(totalOf(5))
    const { replace } = await mountAt('/?q=経費&page=1000')
    await flushPromises()

    expect(replace).toHaveBeenCalledExactlyOnceWith({ query: { q: '経費' } })
  })

  it('0 件で 2 ページ目以降なら、案内を出さずに 1 ページ目にする', async () => {
    stub.respondWith(totalOf(0))

    const { page, replace } = await mountAt('/?q=経費&page=2')
    await flushPromises()

    expect(replace).toHaveBeenCalledExactlyOnceWith({ query: { q: '経費' } })
    expect(page.pageCorrectionNotice.value).toBeNull()
  })

  it('案内は、次のページの移動で消し、「戻る」でも出し直さない', async () => {
    stub.respondWith(totalOf(25))
    const { page, router } = await mountAt('/?q=経費&page=9')
    await vi.waitFor(() => expect(page.pageCorrectionNotice.value).not.toBeNull())

    await page.setPage(2)
    await flushPromises()
    expect(page.pageCorrectionNotice.value).toBeNull()

    router.go(-1)
    await flushPromises()
    expect(page.conditions.value.page).toBe(3)
    expect(page.pageCorrectionNotice.value).toBeNull()
  })

  it('同じ条件の取り直しで件数が減ったら、補正する', async () => {
    stub.respondWith(totalOf(25))
    const { page, replace } = await mountAt('/?source=a&page=3')
    expect(replace).not.toHaveBeenCalled()
    stub.respondWith(totalOf(12))

    await page.search.refetch()

    await vi.waitFor(() =>
      expect(replace).toHaveBeenCalledExactlyOnceWith({ query: { source: ['a'], page: '2' } }),
    )
  })
})

describe('補正しない場合', () => {
  it('件数を持つ側の切り替えが、URL の変更より後から走っても、前の条件の件数で直さない', async () => {
    const conditions = ref({ keyword: '経費', isKeywordTooLong: false, sourceIds: [], page: 1 })
    const settledTotal = ref<number | null>(5)
    const replacePage = vi.fn(() => Promise.resolve())
    effectScope().run(() => {
      useOutOfRangeRedirect({ conditions, settledTotal, replacePage })
      // 補正より後に登録した監視が、条件の切り替えに合わせて件数を取り下げる。
      watch(conditions, () => {
        settledTotal.value = null
      })
    })

    conditions.value = { ...conditions.value, keyword: '出張', page: 3 }
    await nextTick()

    expect(replacePage).not.toHaveBeenCalled()
  })

  it.each([
    ['範囲内', '/?q=経費&page=3', 25],
    ['1 ページ目の 0 件', '/?q=経費', 0],
    ['10,000 件を超える検索の 1000 ページ目', '/?q=経費&page=1000', 20_000],
  ])('%s', async (_name, path, total) => {
    stub.respondWith(totalOf(total))

    const { replace } = await mountAt(path)
    await flushPromises()

    expect(replace).not.toHaveBeenCalled()
  })

  it('取得に失敗した', async () => {
    stub.respondWith(apiErrorResponse(503, 'unavailable', true))

    const { replace } = await mountAt('/?q=経費&page=9')

    expect(replace).not.toHaveBeenCalled()
  })

  it('URL が変わった直後は、前の条件の件数で、新しい条件の page を直さない', async () => {
    stub.respondWith(totalOf(5))
    const { router, replace } = await mountAt('/?q=経費')
    stub.respondWith(totalOf(100))

    await router.push('/?q=出張&page=3')
    await flushPromises()

    expect(replace).not.toHaveBeenCalled()
  })

  it('前の結果を仮に出している間は直さず、新しい件数が届いてから直す', async () => {
    stub.respondWith(totalOf(25))
    const { page, replace } = await mountAt('/?q=経費')
    const next = deferredResponse()
    stub.respondWith(next.responder)

    // 前の結果(25 件)では 9 ページ目は範囲外だが、この件数は 9 ページ目の取得のものではない。
    await page.setPage(9)
    await flushPromises()
    expect(page.search.isPlaceholderData.value).toBe(true)
    expect(replace).not.toHaveBeenCalled()

    stub.respondWith(totalOf(100))
    next.resolveJson(resultsOf(100))
    await flushPromises()
    expect(replace).not.toHaveBeenCalled()
  })

  it('キャッシュのある条件の取り直し中は、古い件数で直さない', async () => {
    stub.respondWith(totalOf(25))
    const { router, replace, queryClient } = await mountAt('/?q=経費&page=2')
    await router.push('/?q=出張')
    await flushPromises()
    // 2 ページ目が範囲外になる古い件数をキャッシュに置く。
    queryClient.setQueriesData<ReturnType<typeof resultsOf>>(
      { predicate: ({ queryKey }) => JSON.stringify(queryKey).includes('経費') },
      resultsOf(1),
    )
    const again = deferredResponse()
    stub.respondWith(again.responder)

    router.go(-1)
    await flushPromises()
    expect(replace).not.toHaveBeenCalled()

    again.resolveJson(resultsOf(25))
    await flushPromises()
    expect(replace).not.toHaveBeenCalled()
  })
})
