// SEP-03 の Query(SFE 5.7)。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import { hang, jsonResponse, useSearchFetchStub } from '../../../tests/support/search/fetchStub'
import { sources } from '../../../tests/support/search/fixtures/sources'
import { runComposable } from '../../../tests/support/search/runComposable'
import { useSearchSources } from './sources'

const stub = useSearchFetchStub()

describe('useSearchSources', () => {
  it('画面を開いたときに 1 回取得し、一覧を返す', async () => {
    stub.respondWith(jsonResponse(sources.list()))

    const { result } = await runComposable(() => useSearchSources())
    await flushPromises()

    expect(stub.requests.map((request) => new URL(request.url).pathname)).toEqual([
      '/api/search/v1/sources',
    ])
    expect(result.data.value).toEqual(sources.list())
  })

  it('画面を外すと、取得中の要求の signal を中断する', async () => {
    stub.respondWith(hang)
    const { wrapper } = await runComposable(() => useSearchSources())
    await flushPromises()

    wrapper.unmount()

    expect(stub.requests[0]?.signal.aborted).toBe(true)
  })
})
