// 本番の QueryClient の再試行が、3 つの SEP の取得に同じ規則で効くこと(SFE 5.4)。
// 失敗の種類ごとの判定は queryClient.test.ts が全行を確かめる。ここでは、各 Query が既定値を上書きしないことを固定する。
import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { readConditions } from '@/search/lib/searchParams'

import {
  apiErrorResponse,
  networkError,
  useSearchFetchStub,
  type Responder,
} from '../../../tests/support/search/fetchStub'
import { runComposable } from '../../../tests/support/search/runComposable'
import { useDocumentPreview } from './document'
import { useSearchDocuments } from './documents'
import { createSearchQueryClient } from './queryClient'
import { useSearchSources } from './sources'

const stub = useSearchFetchStub()

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] })
})
afterEach(() => {
  vi.useRealTimers()
})

const READS = [
  ['SEP-01', () => useSearchDocuments(readConditions({ q: '経費' }).conditions)],
  ['SEP-02', () => useDocumentPreview('doc-expense')],
  ['SEP-03', () => useSearchSources()],
] as const

/** 取得を始めて、再試行の間隔(1 秒)より十分に長く進めた後の要求の数。 */
async function countRequests(read: () => unknown, responder: Responder): Promise<number> {
  stub.respondWith(responder)
  await runComposable(read, { queryClient: createSearchQueryClient() })
  await vi.advanceTimersByTimeAsync(10_000)
  await flushPromises()
  return stub.requests.length
}

describe.each(READS)('%s の自動の再試行', (_name, read) => {
  it('通信断は 1 回だけ再試行する', async () => {
    expect(await countRequests(read, networkError)).toBe(2)
  })

  it('JSON の 503 unavailable は再試行しない', async () => {
    expect(await countRequests(read, apiErrorResponse(503, 'unavailable', true))).toBe(1)
  })
})
