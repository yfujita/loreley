// SEP-02 の Query(本文プレビュー。SFE 5.8・9.1)。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import { ref } from 'vue'

import {
  apiErrorResponse,
  hang,
  jsonResponse,
  useSearchFetchStub,
} from '../../../tests/support/search/fetchStub'
import { documentContent } from '../../../tests/support/search/fixtures/documentContent'
import { runComposable } from '../../../tests/support/search/runComposable'
import { useDocumentPreview } from './document'

const stub = useSearchFetchStub()

const NEXT_OFFSET = String(documentContent.firstPage().next_offset)

async function mountPreview(initialDocumentId: string | null) {
  const documentId = ref(initialDocumentId)
  const mounted = await runComposable(() => useDocumentPreview(documentId))
  await flushPromises()
  const open = async (next: string | null) => {
    documentId.value = next
    await flushPromises()
  }
  const cachedKeys = () =>
    mounted.queryClient
      .getQueryCache()
      .getAll()
      .map((cached) => cached.queryKey)
  return { ...mounted, preview: mounted.result, open, cachedKeys }
}

describe('最初の読み込み', () => {
  it('offset=0 で取得する(max_length は送らない)。key は ["search", "document", id]', async () => {
    stub.respondWith(jsonResponse(documentContent.firstPage()))

    const { preview, cachedKeys } = await mountPreview('doc-expense')

    expect(new URL(stub.requests[0]?.url ?? '').pathname).toBe(
      '/api/search/v1/documents/doc-expense',
    )
    expect([...stub.searchParamsOf(0)]).toEqual([['offset', '0']])
    expect(cachedKeys()).toEqual([['search', 'document', 'doc-expense']])
    expect(preview.data.value?.pages).toEqual([documentContent.firstPage()])
  })

  it('閉じている(null)間は要求を送らない', async () => {
    const { preview } = await mountPreview(null)

    expect(stub.requests).toHaveLength(0)
    expect(preview.data.value).toBeUndefined()
    expect(preview.isFetching.value).toBe(false)
  })
})

describe('続きの読み込み', () => {
  it('next_offset の位置から取得して、後ろに足す。next_offset が null なら続きはない', async () => {
    stub.respondWith(jsonResponse(documentContent.firstPage()))
    const { preview } = await mountPreview('doc-expense')
    expect(preview.hasNextPage.value).toBe(true)
    stub.respondWith(jsonResponse(documentContent.lastPage()))

    await preview.fetchNextPage()
    await flushPromises()

    expect(stub.searchParamsOf(1).get('offset')).toBe(NEXT_OFFSET)
    expect(preview.data.value?.pages).toEqual([
      documentContent.firstPage(),
      documentContent.lastPage(),
    ])
    expect(preview.hasNextPage.value).toBe(false)
  })

  it('続きの位置は next_offset の値をそのまま使い、offset と length から数えない', async () => {
    stub.respondWith(jsonResponse({ ...documentContent.firstPage(), next_offset: 12345 }))
    const { preview } = await mountPreview('doc-expense')
    stub.respondWith(jsonResponse(documentContent.lastPage()))

    await preview.fetchNextPage()
    await flushPromises()

    expect(stub.searchParamsOf(1).get('offset')).toBe('12345')
  })

  it('本文のない文書は続きがない', async () => {
    stub.respondWith(jsonResponse(documentContent.noContent()))

    const { preview } = await mountPreview('doc-extract-failed')

    expect(preview.hasNextPage.value).toBe(false)
  })

  it('続きの失敗は、読み込み済みを残して isFetchNextPageError になり(isError も true)、同じ offset で再試行できる', async () => {
    stub.respondWith(jsonResponse(documentContent.firstPage()))
    const { preview } = await mountPreview('doc-expense')
    stub.respondWith(apiErrorResponse(503, 'unavailable', true))

    await preview.fetchNextPage()
    await flushPromises()

    expect(preview.isFetchNextPageError.value).toBe(true)
    expect(preview.isError.value).toBe(true)
    expect(preview.data.value?.pages).toEqual([documentContent.firstPage()])

    stub.respondWith(jsonResponse(documentContent.lastPage()))
    await preview.fetchNextPage()
    await flushPromises()

    expect(stub.searchParamsOf(2).get('offset')).toBe(NEXT_OFFSET)
    expect(preview.isError.value).toBe(false)
    expect(preview.data.value?.pages).toHaveLength(2)
  })
})

describe('閉じる・開き直す', () => {
  it('閉じると本文を捨て、開き直すと先頭だけを読み直す', async () => {
    stub.respondWith(jsonResponse(documentContent.firstPage()))
    const { preview, open, cachedKeys } = await mountPreview('doc-expense')
    stub.respondWith(jsonResponse(documentContent.lastPage()))
    await preview.fetchNextPage()
    await flushPromises()

    await open(null)
    expect(preview.data.value).toBeUndefined()
    // `gcTime: 0` の破棄はタイマー(0 ミリ秒)で行われる。
    await vi.waitFor(() =>
      expect(cachedKeys()).not.toContainEqual(['search', 'document', 'doc-expense']),
    )

    stub.respondWith(jsonResponse(documentContent.firstPage()))
    await open('doc-expense')

    expect(stub.requests).toHaveLength(3)
    expect(stub.searchParamsOf(2).get('offset')).toBe('0')
    expect(preview.data.value?.pages).toEqual([documentContent.firstPage()])
  })

  it('取得中に閉じると、要求の signal を中断する', async () => {
    stub.respondWith(hang)
    const { open } = await mountPreview('doc-expense')
    expect(stub.requests[0]?.signal.aborted).toBe(false)

    await open(null)

    expect(stub.requests[0]?.signal.aborted).toBe(true)
  })

  it('続きの取得中に画面を外すと、要求の signal を中断し、キャッシュも残さない', async () => {
    stub.respondWith(jsonResponse(documentContent.firstPage()))
    const { preview, wrapper, cachedKeys } = await mountPreview('doc-expense')
    stub.respondWith(hang)
    void preview.fetchNextPage()
    await flushPromises()

    wrapper.unmount()

    expect(stub.requests[1]?.signal.aborted).toBe(true)
    await vi.waitFor(() => expect(cachedKeys()).toEqual([]))
  })
})
