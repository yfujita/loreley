// 利用者の「再試行」の間も、直前の失敗が 3 つの SEP の戻り値から分かること(UI 5.9・6.5)。
import { flushPromises } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { ref, shallowRef, watch, type Ref } from 'vue'

import { readConditions, type UrlQuery } from '@/search/lib/searchParams'

import {
  apiErrorResponse,
  deferredResponse,
  hang,
  jsonResponse,
  networkError,
  useSearchFetchStub,
} from '../../../tests/support/search/fetchStub'
import { documentContent } from '../../../tests/support/search/fixtures/documentContent'
import { searchResults } from '../../../tests/support/search/fixtures/searchResults'
import { sources } from '../../../tests/support/search/fixtures/sources'
import { runComposable } from '../../../tests/support/search/runComposable'
import { useDocumentPreview } from './document'
import { useSearchDocuments } from './documents'
import { createSearchQueryClient } from './queryClient'
import { useSearchSources } from './sources'

const stub = useSearchFetchStub()

const internalError = () => apiErrorResponse(500, 'internal_error')

/** 3 つの SEP の戻り値に共通する、このテストが使う部分。 */
type RetryableRead = {
  data: Readonly<Ref<unknown>>
  error: Readonly<Ref<unknown>>
  isError: Readonly<Ref<boolean>>
  isLoading: Readonly<Ref<boolean>>
  isRetrying: Readonly<Ref<boolean>>
  retryingError: Readonly<Ref<unknown>>
  refetch: () => Promise<unknown>
}

const READS: [name: string, read: () => RetryableRead, successBody: () => unknown][] = [
  [
    'SEP-01',
    () => useSearchDocuments(readConditions({ q: '経費' }).conditions),
    searchResults.mixed,
  ],
  ['SEP-02', () => useDocumentPreview('doc-expense'), documentContent.firstPage],
  ['SEP-03', () => useSearchSources(), sources.list],
]

describe.each(READS)('%s の再試行中', (_name, read, successBody) => {
  async function mountFailed() {
    stub.respondWith(internalError())
    const { result } = await runComposable(read)
    await flushPromises()
    expect(result.isError.value).toBe(true)
    return result
  }

  it('最初の読み込み中と、失敗して止まっている間は、再試行中ではない', async () => {
    stub.respondWith(hang)
    const { result } = await runComposable(read)
    await flushPromises()
    expect(result.isRetrying.value).toBe(false)

    const failed = await mountFailed()

    expect(failed.isRetrying.value).toBe(false)
    expect(failed.retryingError.value).toBeNull()
  })

  it('取り直している間は、直前のエラーを持つ(query-core の error は消える)', async () => {
    const query = await mountFailed()
    const error = query.error.value
    stub.respondWith(hang)

    void query.refetch()
    await flushPromises()

    expect(query.isError.value).toBe(false)
    expect(query.isLoading.value).toBe(true)
    expect(query.isRetrying.value).toBe(true)
    expect(query.retryingError.value).toBe(error)
  })

  it('画面から見て、エラーの表示が途切れない', async () => {
    const query = await mountFailed()
    const shownStates: boolean[] = []
    watch(
      () => query.isRetrying.value || query.isError.value,
      (isErrorShown) => shownStates.push(isErrorShown),
    )
    stub.respondWith(internalError())

    await query.refetch()
    await flushPromises()

    expect(shownStates).toEqual([])
  })

  it('成功したら消える', async () => {
    const query = await mountFailed()
    stub.respondWith(jsonResponse(successBody()))

    await query.refetch()
    await flushPromises()

    expect(query.isRetrying.value).toBe(false)
    expect(query.retryingError.value).toBeNull()
    expect(query.data.value).toBeDefined()

    stub.respondWith(hang)
    void query.refetch()
    await flushPromises()

    expect(query.isRetrying.value).toBe(false)
  })

  it('再び失敗したら、再試行中ではなくなり、新しいエラーが error に入る', async () => {
    const query = await mountFailed()
    const firstError = query.error.value
    stub.respondWith(apiErrorResponse(503, 'unavailable', true))

    await query.refetch()
    await flushPromises()

    expect(query.isRetrying.value).toBe(false)
    expect(query.isError.value).toBe(true)
    expect(query.error.value).not.toBe(firstError)
  })

  it('送信中にもう一度呼んでも、直前のエラーを保ち、要求は増やさない', async () => {
    const query = await mountFailed()
    const error = query.error.value
    stub.respondWith(hang)
    void query.refetch()
    await flushPromises()

    void query.refetch()
    await flushPromises()

    expect(query.retryingError.value).toBe(error)
    expect(stub.requests).toHaveLength(2)
  })
})

describe('自動の再試行を含む間(SFE 5.4)', () => {
  afterEach(() => {
    vi.useRealTimers()
  })

  it('1 秒後の送り直しが終わるまで、再試行中のまま', async () => {
    vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
    stub.respondWith(internalError())
    const { result } = await runComposable(() => useSearchSources(), {
      queryClient: createSearchQueryClient(),
    })
    await vi.advanceTimersByTimeAsync(0)
    stub.respondWith(networkError)

    void result.refetch()
    await vi.advanceTimersByTimeAsync(500)
    expect(result.isRetrying.value).toBe(true)

    await vi.advanceTimersByTimeAsync(1000)
    await flushPromises()
    expect(result.isRetrying.value).toBe(false)
    expect(result.isError.value).toBe(true)
  })
})

describe('SEP-01 の key が変わる', () => {
  const conditionsFor = (query: UrlQuery) => readConditions(query).conditions

  async function mountRetrying() {
    const conditions = shallowRef(conditionsFor({ q: '経費' }))
    stub.respondWith(internalError())
    const { result } = await runComposable(() => useSearchDocuments(conditions))
    await flushPromises()
    stub.respondWith(hang)
    void result.refetch()
    await flushPromises()
    expect(result.isRetrying.value).toBe(true)
    const moveTo = async (next: UrlQuery) => {
      conditions.value = conditionsFor(next)
      await flushPromises()
    }
    return { search: result, moveTo }
  }

  it.each<[string, UrlQuery]>([
    ['ページ', { q: '経費', page: '2' }],
    ['キーワード', { q: '出張' }],
  ])('%sを変えたら、保持したエラーを捨てる', async (_name, next) => {
    const { search, moveTo } = await mountRetrying()

    await moveTo(next)

    expect(search.isRetrying.value).toBe(false)
    expect(search.retryingError.value).toBeNull()
    expect(search.isLoading.value).toBe(true)
  })

  it('別の条件へ移ってから戻っても、前の失敗を出さない', async () => {
    const { search, moveTo } = await mountRetrying()
    await moveTo({ q: '出張' })

    await moveTo({ q: '経費' })

    expect(search.isFetching.value).toBe(true)
    expect(search.isRetrying.value).toBe(false)
  })

  it('正規化して同じになる条件への変化では、捨てない', async () => {
    const { search, moveTo } = await mountRetrying()

    await moveTo({ q: ' 経費 ', page: '1' })

    expect(search.isRetrying.value).toBe(true)
  })
})

describe('SEP-02 のプレビュー', () => {
  async function mountPreview() {
    const documentId = ref<string | null>('doc-expense')
    const { result } = await runComposable(() => useDocumentPreview(documentId))
    await flushPromises()
    const open = async (next: string | null) => {
      documentId.value = next
      await flushPromises()
    }
    return { preview: result, open }
  }

  it('閉じたら保持したエラーを捨て、開き直しても出さない', async () => {
    stub.respondWith(internalError())
    const { preview, open } = await mountPreview()
    const reopened = deferredResponse()
    stub.respondWith(reopened.responder)
    void preview.refetch()
    await flushPromises()

    await open(null)
    expect(preview.isRetrying.value).toBe(false)

    await open('doc-expense')
    expect(preview.isFetching.value).toBe(true)
    expect(preview.isRetrying.value).toBe(false)
  })

  it('続きの読み込みの失敗を取り直す間は、再試行中にしない(読み込み済みを残す)', async () => {
    stub.respondWith(jsonResponse(documentContent.firstPage()))
    const { preview } = await mountPreview()
    stub.respondWith(internalError())
    await preview.fetchNextPage()
    await flushPromises()
    stub.respondWith(hang)

    void preview.fetchNextPage()
    await flushPromises()

    expect(preview.isRetrying.value).toBe(false)
    expect(preview.data.value?.pages).toEqual([documentContent.firstPage()])
  })
})

describe('読み込み済みの結果があるときの再取得の失敗', () => {
  it('取り直す間も query-core が失敗を保つので、再試行中にしない', async () => {
    stub.respondWith(jsonResponse(searchResults.mixed()))
    const { result } = await runComposable(() =>
      useSearchDocuments(readConditions({ q: '経費' }).conditions),
    )
    await flushPromises()
    stub.respondWith(internalError())
    await result.refetch()
    await flushPromises()
    stub.respondWith(hang)

    void result.refetch()
    await flushPromises()

    expect(result.isRetrying.value).toBe(false)
    expect(result.isError.value).toBe(true)
    expect(result.data.value).toBeDefined()
  })
})
