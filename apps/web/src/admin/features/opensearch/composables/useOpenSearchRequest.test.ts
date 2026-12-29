// リクエスト送信タブの状態(`useOpenSearchRequest`)の単体テスト。画面を通した検証は pages/OpenSearchRequestTab.test.ts が受け持つ。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import {
  apiErrorResponse,
  jsonResponse,
  networkErrorResponse,
} from '../../../../../tests/support/admin/apiErrors'
import { runComposable } from '../../../../../tests/support/admin/composableTesting'
import { useFetchStub } from '../../../../../tests/support/admin/fetchStub'
import { opensearchRequest } from '../../../../../tests/support/admin/fixtures/opensearch'
import { createTestQueryClient } from '../../../../../tests/support/shared/queryTesting'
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

  it('権限がない(403 forbidden)ときは、理由の文言を失敗に持たせる', async () => {
    stub.respondWith(apiErrorResponse(403, 'forbidden'))
    const { result } = await runComposable(() => useOpenSearchRequest(), {
      queryClient: createTestQueryClient(),
    })
    result.form.path = '/_cluster/health'

    await result.submit()

    expect(result.resultView.value).toMatchObject({
      kind: 'error',
      failure: { diagnostic: null, failureText: { title: 'この操作を行う権限がありません' } },
    })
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

  // 要求(パス・本文)と応答(最大 1 MiB)を、ページの生存期間より長く保持しない(E 8)。
  describe('MutationCache に要求・応答を残さない', () => {
    const tick = (): Promise<void> => new Promise((resolve) => window.setTimeout(resolve, 0))

    it('成功したあと(画面は生きている間)も、MutationCache は空。結果は自前の状態に残る', async () => {
      stub.respondWith(jsonResponse(opensearchRequest.health()))
      const queryClient = createTestQueryClient()
      const { result } = await runComposable(() => useOpenSearchRequest(), { queryClient })
      result.form.path = '/_cluster/health'

      await result.submit()
      await tick()

      expect(queryClient.getMutationCache().getAll()).toEqual([])
      expect(result.resultView.value.kind).toBe('result')
    })

    it('失敗したあと(503・通信断)も、MutationCache は空。失敗の表示は残る', async () => {
      stub.respondWith(networkErrorResponse())
      const queryClient = createTestQueryClient()
      const { result } = await runComposable(() => useOpenSearchRequest(), { queryClient })
      result.form.path = '/_cluster/health'

      await result.submit()
      await tick()

      expect(queryClient.getMutationCache().getAll()).toEqual([])
      expect(result.resultView.value.kind).toBe('error')
    })

    it('実行中は mutation を持つ(variables を保持)。完了で手放す', async () => {
      let resolve!: (response: ReturnType<typeof jsonResponse>) => void
      stub.respondWith(
        () =>
          new Promise((resolvePromise) => {
            resolve = resolvePromise
          }),
      )
      const queryClient = createTestQueryClient()
      const { result } = await runComposable(() => useOpenSearchRequest(), { queryClient })
      result.form.path = '/_cluster/health'

      const sending = result.submit()
      await tick()
      expect(queryClient.getMutationCache().getAll()).toHaveLength(1)
      expect(result.isSending.value).toBe(true)

      resolve(jsonResponse(opensearchRequest.health()))
      await sending
      await tick()

      expect(queryClient.getMutationCache().getAll()).toEqual([])
      expect(result.isSending.value).toBe(false)
    })

    it('実行中に画面を離れ(unmount)、そのあと完了しても、完了で MutationCache は空になる', async () => {
      let resolve!: (response: ReturnType<typeof jsonResponse>) => void
      stub.respondWith(
        () =>
          new Promise((resolvePromise) => {
            resolve = resolvePromise
          }),
      )
      const queryClient = createTestQueryClient()
      const { result, wrapper } = await runComposable(() => useOpenSearchRequest(), {
        queryClient,
      })
      result.form.path = '/_cluster/health'

      const sending = result.submit()
      await tick()
      wrapper.unmount()
      await tick()
      // 実行中の mutation は、利用者がいなくなっても完了までは破棄されない(結果を取りこぼさない)
      expect(queryClient.getMutationCache().getAll()).toHaveLength(1)

      resolve(jsonResponse(opensearchRequest.health()))
      await sending
      await tick()

      expect(queryClient.getMutationCache().getAll()).toEqual([])
    })
  })
})
