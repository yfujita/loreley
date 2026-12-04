// EP-15 `POST /opensearch/request`(O1 のリクエスト送信)の呼び出し(E 5.3・5.4・5.8)。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import { nextTick } from 'vue'

import { isApiError } from '@/admin/api'

import {
  apiErrorResponse,
  hangResponse,
  jsonResponse,
  networkErrorResponse,
  nginxHtmlResponse,
} from '../../../../tests/support/admin/apiErrors'
import { runComposable } from '../../../../tests/support/admin/composableTesting'
import { useFetchStub } from '../../../../tests/support/admin/fetchStub'
import { opensearchRequest } from '../../../../tests/support/admin/fixtures/opensearch'
import { createTestQueryClient } from '../../../../tests/support/shared/queryTesting'
import { WRITE_TIMEOUT_MS } from '../../api/client'
import { useSendOpensearchRequestMutation } from './sendOpensearchRequest'

const stub = useFetchStub()
const REQUEST = { body: { method: 'GET', path: '/_cluster/health', body: null } } as const

describe('useSendOpensearchRequestMutation(EP-15)', () => {
  it('POST /opensearch/request に、3 項目の JSON を送る(クエリなし)。応答をそのまま返す', async () => {
    stub.respondWith(jsonResponse(opensearchRequest.health()))
    const { result } = await runComposable(() => useSendOpensearchRequestMutation(), {
      queryClient: createTestQueryClient(),
    })

    const response = await result.mutateAsync(REQUEST)

    expect(response).toEqual(opensearchRequest.health())
    expect(stub.requests).toHaveLength(1)
    expect(stub.requests[0]).toMatchObject({
      method: 'POST',
      pathname: '/api/admin/v1/opensearch/request',
      search: '',
      bodyJson: { method: 'GET', path: '/_cluster/health', body: null },
    })
  })

  it('OpenSearch の 404 などは 200 の status で届く(失敗ではない)', async () => {
    stub.respondWith(jsonResponse(opensearchRequest.notFound()))
    const { result } = await runComposable(() => useSendOpensearchRequestMutation(), {
      queryClient: createTestQueryClient(),
    })

    const response = await result.mutateAsync(REQUEST)

    expect(response.status).toBe(404)
  })

  it('invalidate しない(キャッシュの無効化なし)・結果を key つきで Query に残さない', async () => {
    stub.respondWith(jsonResponse(opensearchRequest.health()))
    const queryClient = createTestQueryClient()
    const { result } = await runComposable(() => useSendOpensearchRequestMutation(), {
      queryClient,
    })
    const invalidated: unknown[] = []
    queryClient.getQueryCache().subscribe((event) => {
      if (event.type === 'updated') invalidated.push(event.query.queryKey)
    })

    await result.mutateAsync(REQUEST)

    expect(invalidated).toEqual([])
    expect(queryClient.getQueryCache().getAll()).toEqual([])
  })

  it('gcTime: 0: 画面を離れた(unmount)あと、要求(variables)・応答(data)を MutationCache に残さない', async () => {
    stub.respondWith(jsonResponse(opensearchRequest.health()))
    const queryClient = createTestQueryClient()
    const { result, wrapper } = await runComposable(() => useSendOpensearchRequestMutation(), {
      queryClient,
    })
    await result.mutateAsync(REQUEST)
    // 画面が生きている間は、利用者(observer)が見ているので持つ
    expect(queryClient.getMutationCache().getAll()).toHaveLength(1)

    wrapper.unmount()
    await new Promise((resolve) => window.setTimeout(resolve, 0))

    expect(queryClient.getMutationCache().getAll()).toEqual([])
  })

  it('応答の形が違う(status がない)ときは invalid_response', async () => {
    stub.respondWith(jsonResponse({ body: '{}', truncated: false, content_type: null }))
    const { result } = await runComposable(() => useSendOpensearchRequestMutation(), {
      queryClient: createTestQueryClient(),
    })

    const error = await result.mutateAsync(REQUEST).catch((thrown: unknown) => thrown)

    expect(isApiError(error) && error.kind).toBe('invalid_response')
  })

  it.each([
    ['400 invalid_request', apiErrorResponse(400, 'invalid_request'), 'api'],
    ['503 unavailable', apiErrorResponse(503, 'unavailable', { retryable: true }), 'api'],
    ['通信断', networkErrorResponse(), 'network'],
    ['Nginx の HTML(502)', nginxHtmlResponse(502), 'invalid_response'],
  ] as const)(
    '失敗(%s)は ApiError で拒否し、自動で再送しない(retry: 0)',
    async (_name, mock, kind) => {
      stub.respondWith(mock)
      const { result } = await runComposable(() => useSendOpensearchRequestMutation(), {
        queryClient: createTestQueryClient(),
      })

      const error = await result.mutateAsync(REQUEST).catch((thrown: unknown) => thrown)

      expect(isApiError(error) && error.kind).toBe(kind)
      expect(stub.requests).toHaveLength(1)
    },
  )

  it('タイムアウトは書き込み用の 90 秒(POST に自動で当たる。専用の値は設けない)', () => {
    expect(WRITE_TIMEOUT_MS).toBe(90_000)
  })

  // FARC-U-27 の (2): 再実行の開始時に mutation の `data` は捨てられる。
  // そのため O1 は、前回の結果を残すために、成功した応答を自前の状態(ページの composable)に置く。
  it('FARC-U-27 の確認: 再実行を始めると、前回の成功の data は undefined になる', async () => {
    stub.respondWith(jsonResponse(opensearchRequest.health()))
    const { result } = await runComposable(() => useSendOpensearchRequestMutation(), {
      queryClient: createTestQueryClient(),
    })
    await result.mutateAsync(REQUEST)
    await flushPromises()
    expect(result.data.value).toEqual(opensearchRequest.health())

    stub.respondWith(hangResponse())
    void result.mutateAsync(REQUEST)
    await nextTick()
    await flushPromises()

    expect(result.isPending.value).toBe(true)
    expect(result.data.value).toBeUndefined()
  })
})
