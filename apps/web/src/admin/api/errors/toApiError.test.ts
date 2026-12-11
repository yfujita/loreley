import { describe, expect, it } from 'vitest'

import { getMetaOptions } from '@/admin/api'
import { isApiError } from '@/shared/api/apiError'

import {
  apiErrorResponse,
  emptyBodyResponse,
  htmlOkResponse,
  jsonResponse,
  networkErrorResponse,
  nginxHtmlResponse,
  type MockResponse,
} from '../../../../tests/support/admin/apiErrors'
import { useFetchStub } from '../../../../tests/support/admin/fetchStub'
import { createTestQueryClient } from '../../../../tests/support/shared/queryTesting'
import { InvalidPathParamError } from '../pathParams'
import { toApiError } from './toApiError'

describe('toApiError(E 5.3 の表の各行)', () => {
  it('パス値の検証の拒否(request interceptor の例外)→ 合成の 400 invalid_request', () => {
    expect(toApiError(new InvalidPathParamError('job_id'), undefined)).toEqual({
      kind: 'api',
      status: 400,
      code: 'invalid_request',
      retryable: false,
      outcomeUnknown: false,
    })
  })

  it('孤児サロゲートのパス値で SDK が投げる URIError(送信前の失敗)→ 合成の 400 invalid_request(network にしない)', () => {
    expect(toApiError(new URIError('URI malformed'), undefined)).toEqual({
      kind: 'api',
      status: 400,
      code: 'invalid_request',
      retryable: false,
      outcomeUnknown: false,
    })
  })
})

describe('生成 SDK を通した実際の失敗(error interceptor 経由で ApiError として投げられる)', () => {
  const stub = useFetchStub()

  async function failureFor(mock: MockResponse): Promise<unknown> {
    stub.respondWith(mock)
    return createTestQueryClient()
      .fetchQuery(getMetaOptions())
      .then(
        () => 'resolved',
        (error: unknown) => error,
      )
  }

  it('JSON のエラー(404)', async () => {
    expect(await failureFor(apiErrorResponse(404, 'job_not_found'))).toEqual({
      kind: 'api',
      status: 404,
      code: 'job_not_found',
      retryable: false,
      outcomeUnknown: false,
    })
  })

  it('JSON のエラー(503 retryable)', async () => {
    expect(await failureFor(apiErrorResponse(503, 'unavailable', { retryable: true }))).toEqual({
      kind: 'api',
      status: 503,
      code: 'unavailable',
      retryable: true,
      outcomeUnknown: false,
    })
  })

  it('JSON のエラー(504 結果不明)', async () => {
    const error = await failureFor(
      apiErrorResponse(504, 'crawler_response_lost', { details: { outcome_unknown: true } }),
    )

    expect(error).toMatchObject({ kind: 'api', status: 504, outcomeUnknown: true })
  })

  it.each([502, 503, 504, 413] as const)('Nginx の HTML の %i', async (status) => {
    expect(await failureFor(nginxHtmlResponse(status))).toEqual({
      kind: 'invalid_response',
      status,
    })
  })

  it('空の本文の 502', async () => {
    expect(await failureFor(emptyBodyResponse(502))).toEqual({
      kind: 'invalid_response',
      status: 502,
    })
  })

  it('error.code を持たない JSON の 500', async () => {
    expect(await failureFor(jsonResponse({ detail: 'x' }, 500))).toEqual({
      kind: 'invalid_response',
      status: 500,
    })
  })

  it('200 だが JSON でない本文(誤配信の HTML)', async () => {
    expect(await failureFor(htmlOkResponse())).toEqual({ kind: 'invalid_response', status: 200 })
  })

  it('通信断', async () => {
    expect(await failureFor(networkErrorResponse())).toEqual({ kind: 'network' })
  })

  it('すべて isApiError を満たす(Query の error を unknown として確認できる)', async () => {
    const error = await failureFor(nginxHtmlResponse(502))

    expect(isApiError(error)).toBe(true)
  })
})
