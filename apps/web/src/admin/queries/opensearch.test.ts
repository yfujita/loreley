import { flushPromises } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import { ref } from 'vue'

import { jsonResponse } from '../../../tests/support/admin/apiErrors'
import { runComposable } from '../../../tests/support/admin/composableTesting'
import { useFetchStub } from '../../../tests/support/admin/fetchStub'
import { opensearch } from '../../../tests/support/admin/fixtures/opensearch'
import { createTestQueryClient } from '../../../tests/support/shared/queryTesting'
import { keys } from './keys'
import { useOpenSearchClusterQuery } from './opensearch'

const stub = useFetchStub()

describe('useOpenSearchClusterQuery(EP-12。O1)', () => {
  it('クエリを付けずに取得し(絞り込みの q・state は API に渡さない)、key は ["opensearch","cluster"]', async () => {
    stub.respondWith(jsonResponse(opensearch.green()))
    const queryClient = createTestQueryClient()

    const { result } = await runComposable(() => useOpenSearchClusterQuery(), { queryClient })
    await flushPromises()

    expect(result.data.value).toEqual(opensearch.green())
    expect(stub.requests).toHaveLength(1)
    expect(stub.requests[0]).toMatchObject({
      method: 'GET',
      pathname: '/api/admin/v1/opensearch/cluster',
      search: '',
    })
    expect(queryClient.getQueryState(keys.opensearch.cluster())?.status).toBe('success')
  })

  it('enabled が false の間は取得しない(?tab=request で開いたとき。データなしでも取得中にならない)', async () => {
    stub.respondWith(jsonResponse(opensearch.green()))
    const queryClient = createTestQueryClient()

    const { result } = await runComposable(() => useOpenSearchClusterQuery(false), { queryClient })
    await flushPromises()

    expect(stub.requests).toHaveLength(0)
    expect(result.data.value).toBeUndefined()
    expect(result.isLoading.value).toBe(false)
  })

  // FARC-U-27 の (1): enabled を false → true に戻すと、staleTime 0 のデータは古いとみなされて再取得される。
  // そのため、O1 は「一度表示したら true のまま」(ラッチ)にして、タブの往復で再取得しない。
  it('enabled を true にした時点で取得する。true のまま保てば再取得しない(ラッチ)', async () => {
    stub.respondWith(jsonResponse(opensearch.green()))
    const queryClient = createTestQueryClient()
    const enabled = ref(false)

    const { result } = await runComposable(() => useOpenSearchClusterQuery(enabled), {
      queryClient,
    })
    expect(stub.requests).toHaveLength(0)

    enabled.value = true
    await flushPromises()

    expect(stub.requests).toHaveLength(1)
    expect(result.data.value).toEqual(opensearch.green())
  })

  it('FARC-U-27 の確認: 取得済みのあと enabled を false → true に戻すと、staleTime 0 では再取得される', async () => {
    stub.respondWith(jsonResponse(opensearch.green()))
    const queryClient = createTestQueryClient()
    const enabled = ref(true)
    await runComposable(() => useOpenSearchClusterQuery(enabled), { queryClient })
    await flushPromises()
    expect(stub.requests).toHaveLength(1)

    enabled.value = false
    await flushPromises()
    expect(stub.requests).toHaveLength(1)
    enabled.value = true
    await flushPromises()

    expect(stub.requests).toHaveLength(2)
  })
})
