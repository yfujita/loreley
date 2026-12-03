// リクエスト送信タブの状態(`useOpenSearchRequest`)の単体テスト。画面を通した検証は pages/OpenSearchRequestTab.test.ts が受け持つ。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import { jsonResponse } from '../../../../../tests/support/apiErrors'
import { runComposable } from '../../../../../tests/support/composableTesting'
import { useFetchStub } from '../../../../../tests/support/fetchStub'
import { opensearchRequest } from '../../../../../tests/support/fixtures/opensearch'
import { createTestQueryClient } from '../../../../../tests/support/queryTesting'
import { useOpenSearchRequest } from './useOpenSearchRequest'

const stub = useFetchStub()

describe('useOpenSearchRequest', () => {
  it('同じ tick に submit() を 2 回呼んでも、送信は 1 回(同期のフラグで二重実行を防ぐ。ボタンの無効化が間に合わない連打)', async () => {
    stub.respondWith(jsonResponse(opensearchRequest.health()))
    const { result } = await runComposable(() => useOpenSearchRequest(), {
      queryClient: createTestQueryClient(),
    })
    result.form.path = '/_cluster/health'

    const first = result.submit()
    const second = result.submit()
    await Promise.all([first, second])
    await flushPromises()

    expect(stub.requests).toHaveLength(1)
    expect(result.resultView.value.kind).toBe('result')
    expect(result.isSending.value).toBe(false)
  })

  it('完了すると、次の submit() は送れる', async () => {
    stub.respondWith(jsonResponse(opensearchRequest.health()))
    const { result } = await runComposable(() => useOpenSearchRequest(), {
      queryClient: createTestQueryClient(),
    })
    result.form.path = '/_cluster/health'

    await result.submit()
    await result.submit()

    expect(stub.requests).toHaveLength(2)
  })
})
