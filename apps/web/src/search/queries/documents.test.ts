// SEP-01 の Query(SFE 5.5〜5.7・9.1)。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import { shallowRef } from 'vue'

import { readConditions, type UrlQuery } from '@/search/lib/searchParams'

import {
  apiErrorResponse,
  deferredResponse,
  hang,
  jsonResponse,
  useSearchFetchStub,
} from '../../../tests/support/search/fetchStub'
import { searchResults } from '../../../tests/support/search/fixtures/searchResults'
import { runComposable } from '../../../tests/support/search/runComposable'
import { useSearchDocuments } from './documents'

const stub = useSearchFetchStub()

const conditionsFor = (query: UrlQuery) => readConditions(query).conditions

const resultsOf = (total: number) => ({ ...searchResults.mixed(), total })

async function mountSearch(query: UrlQuery) {
  const conditions = shallowRef(conditionsFor(query))
  const mounted = await runComposable(() => useSearchDocuments(conditions))
  await flushPromises()
  const moveTo = async (next: UrlQuery) => {
    conditions.value = conditionsFor(next)
    await flushPromises()
  }
  const cachedKeys = () =>
    mounted.queryClient
      .getQueryCache()
      .getAll()
      .map((cached) => cached.queryKey)
  return { ...mounted, search: mounted.result, moveTo, cachedKeys }
}

describe('要求と key', () => {
  it('キーワード・データソース・ページを q・source_ids・limit・offset にする', async () => {
    stub.respondWith(jsonResponse(searchResults.mixed()))

    await mountSearch({ q: ' 経費 ', source: ['b', 'a', 'b'], page: '3' })

    expect(new URL(stub.requests[0]?.url ?? '').pathname).toBe('/api/search/v1/documents')
    expect([...stub.searchParamsOf(0)]).toEqual([
      ['q', '経費'],
      ['source_ids', 'a'],
      ['source_ids', 'b'],
      ['limit', '10'],
      ['offset', '20'],
    ])
  })

  it('キーワードがなければ q を、データソースがなければ source_ids を送らない', async () => {
    stub.respondWith(jsonResponse(searchResults.mixed()))

    await mountSearch({ source: 'a' })
    await mountSearch({ q: '経費' })

    expect([...stub.searchParamsOf(0).keys()]).toEqual(['source_ids', 'limit', 'offset'])
    expect([...stub.searchParamsOf(1).keys()]).toEqual(['q', 'limit', 'offset'])
  })

  it('正規化して同じになる条件は、同じ key(取り直さず、キャッシュは 1 つ)', async () => {
    stub.respondWith(jsonResponse(searchResults.mixed()))
    const { moveTo, cachedKeys } = await mountSearch({ q: '経費', source: ['a', 'b'] })

    await moveTo({ q: ' 経費　', source: ['b', 'a', 'a', '!'], page: '1', foo: 'x' })

    expect(cachedKeys()).toHaveLength(1)
    expect(stub.requests).toHaveLength(1)
  })

  it('キーワード・データソース・ページが違えば、別の key', async () => {
    stub.respondWith(jsonResponse(searchResults.mixed()))
    const { moveTo, cachedKeys } = await mountSearch({ q: '経費' })

    await moveTo({ q: '出張' })
    await moveTo({ q: '経費', source: 'a' })
    await moveTo({ q: '経費', page: '2' })

    expect(cachedKeys()).toHaveLength(4)
    expect(stub.requests).toHaveLength(4)
  })

  it.each<[string, UrlQuery]>([
    ['未入力', {}],
    ['未入力(page だけ)', { page: '2' }],
    ['長すぎるキーワード', { q: 'あ'.repeat(101) }],
    ['長すぎるキーワードとデータソース', { q: 'あ'.repeat(101), source: 'a' }],
  ])('%sでは要求を送らない', async (_name, query) => {
    const { search } = await mountSearch(query)

    expect(stub.requests).toHaveLength(0)
    expect(search.data.value).toBeUndefined()
    expect(search.isFetching.value).toBe(false)
    expect(search.settledTotal.value).toBeNull()
  })
})

describe('前のデータを残す範囲(SFE 5.7)', () => {
  it('同じ条件のページの移動では、前のページの結果を仮に出す', async () => {
    stub.respondWith(jsonResponse(resultsOf(25)))
    const { search, moveTo } = await mountSearch({ q: '経費' })
    stub.respondWith(hang)

    await moveTo({ q: '経費', page: '2' })

    expect(search.data.value?.total).toBe(25)
    expect(search.isPlaceholderData.value).toBe(true)
    expect(search.isFetching.value).toBe(true)
  })

  it.each<[string, UrlQuery]>([
    ['キーワードを変えた', { q: '出張' }],
    ['データソースを変えた', { q: '経費', source: 'a' }],
  ])('%sときは、前の結果を出さない', async (_name, next) => {
    stub.respondWith(jsonResponse(resultsOf(25)))
    const { search, moveTo } = await mountSearch({ q: '経費' })
    stub.respondWith(hang)

    await moveTo(next)

    expect(search.data.value).toBeUndefined()
    expect(search.isPlaceholderData.value).toBe(false)
    expect(search.isLoading.value).toBe(true)
  })

  it('再取得に失敗した後のページの移動では、失敗したクエリの古い結果を出さない', async () => {
    stub.respondWith(jsonResponse(resultsOf(25)))
    const { search, moveTo } = await mountSearch({ q: '経費' })
    stub.respondWith(apiErrorResponse(500, 'internal_error'))
    await search.refetch()
    await flushPromises()
    expect(search.isError.value).toBe(true)
    stub.respondWith(hang)

    await moveTo({ q: '経費', page: '2' })

    expect(search.data.value).toBeUndefined()
  })

  // query-core が `placeholderData` に渡すのは「最後にデータを持っていた Query」で、直前の画面とは限らない。
  async function mountSearchFailedOnPage2() {
    stub.respondWith(jsonResponse(resultsOf(25)))
    const mounted = await mountSearch({ q: '経費' })
    stub.respondWith(apiErrorResponse(500, 'internal_error'))
    await mounted.moveTo({ q: '経費', page: '2' })
    expect(mounted.search.isError.value).toBe(true)
    return mounted
  }

  it('2 ページ目の失敗の再試行中は、1 ページ目の結果を 2 ページ目として出さない', async () => {
    const { search } = await mountSearchFailedOnPage2()
    stub.respondWith(hang)

    void search.refetch()
    await flushPromises()

    expect(search.data.value).toBeUndefined()
    expect(search.isPlaceholderData.value).toBe(false)
    expect(search.isLoading.value).toBe(true)
    expect(search.isRetrying.value).toBe(true)
  })

  it('失敗の表示からページを移動すると、前に成功したページの結果を出さない', async () => {
    const { search, moveTo } = await mountSearchFailedOnPage2()
    stub.respondWith(hang)

    await moveTo({ q: '経費', page: '3' })

    expect(search.data.value).toBeUndefined()
    expect(search.isPlaceholderData.value).toBe(false)

    await moveTo({ q: '経費', page: '4' })

    expect(search.data.value).toBeUndefined()
  })

  it('失敗の後でも、別のページが成功すれば、次のページの移動では結果を残す', async () => {
    const { search, moveTo } = await mountSearchFailedOnPage2()
    stub.respondWith(jsonResponse(resultsOf(31)))
    await moveTo({ q: '経費', page: '3' })
    stub.respondWith(hang)

    await moveTo({ q: '経費', page: '4' })

    expect(search.data.value?.total).toBe(31)
    expect(search.isPlaceholderData.value).toBe(true)
  })
})

describe('settledTotal(範囲外のページの補正に使う件数。SFE 5.6)', () => {
  it('最初の取得中は null、成功して完了したら件数', async () => {
    const first = deferredResponse()
    stub.respondWith(first.responder)
    const { search } = await mountSearch({ q: '経費' })
    expect(search.settledTotal.value).toBeNull()

    first.resolveJson(resultsOf(25))

    await vi.waitFor(() => expect(search.settledTotal.value).toBe(25))
  })

  it('前の結果を仮に出している間は null', async () => {
    stub.respondWith(jsonResponse(resultsOf(25)))
    const { search, moveTo } = await mountSearch({ q: '経費' })
    const next = deferredResponse()
    stub.respondWith(next.responder)

    await moveTo({ q: '経費', page: '2' })
    expect(search.data.value?.total).toBe(25)
    expect(search.settledTotal.value).toBeNull()

    next.resolveJson(resultsOf(12))
    await vi.waitFor(() => expect(search.settledTotal.value).toBe(12))
  })

  it('同じ条件の再取得中は null', async () => {
    stub.respondWith(jsonResponse(resultsOf(25)))
    const { search } = await mountSearch({ q: '経費' })
    stub.respondWith(hang)

    void search.refetch()
    await flushPromises()

    expect(search.data.value?.total).toBe(25)
    expect(search.settledTotal.value).toBeNull()
  })

  it('再取得に失敗したら、古い件数があっても null', async () => {
    stub.respondWith(jsonResponse(resultsOf(25)))
    const { search } = await mountSearch({ q: '経費' })
    stub.respondWith(apiErrorResponse(503, 'unavailable', true))

    await search.refetch()
    await flushPromises()

    expect(search.data.value?.total).toBe(25)
    expect(search.settledTotal.value).toBeNull()
  })

  it('キャッシュのある条件へ戻ったときは、取り直しが終わるまで null', async () => {
    stub.respondWith(jsonResponse(resultsOf(25)))
    const { search, moveTo } = await mountSearch({ q: '経費' })
    await moveTo({ q: '出張' })
    const again = deferredResponse()
    stub.respondWith(again.responder)

    await moveTo({ q: '経費' })
    expect(search.data.value?.total).toBe(25)
    expect(search.settledTotal.value).toBeNull()

    again.resolveJson(resultsOf(8))
    await vi.waitFor(() => expect(search.settledTotal.value).toBe(8))
  })
})

describe('中断と古い応答(SFE 5.7)', () => {
  it('条件が変わると、前の条件の要求の signal を中断する', async () => {
    stub.respondWith(hang)
    const { moveTo } = await mountSearch({ q: '経費' })
    expect(stub.requests[0]?.signal.aborted).toBe(false)

    await moveTo({ q: '出張' })

    expect(stub.requests[0]?.signal.aborted).toBe(true)
    expect(stub.requests[1]?.signal.aborted).toBe(false)
  })

  it('画面を外すと、取得中の要求の signal を中断する', async () => {
    stub.respondWith(hang)
    const { wrapper } = await mountSearch({ q: '経費' })

    wrapper.unmount()

    expect(stub.requests[0]?.signal.aborted).toBe(true)
  })

  it('前の条件の応答が後から届いても、今の条件の結果を上書きしない', async () => {
    const old = deferredResponse()
    stub.respondWith(old.responder)
    const { search, moveTo } = await mountSearch({ q: '経費' })
    stub.respondWith(jsonResponse(resultsOf(3)))
    await moveTo({ q: '出張' })

    old.resolveJson(resultsOf(99))
    await flushPromises()

    expect(search.data.value?.total).toBe(3)
    expect(search.isError.value).toBe(false)
  })
})
