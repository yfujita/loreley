// Search の再試行の判定と QueryClient の既定値(SFE 5.4 の表の全行)。
import { describe, expect, it } from 'vitest'

import type { ApiError } from '@/search/api'

import { createSearchQueryClient, shouldRetrySearchRead } from './queryClient'

function apiError(status: number, code: string, retryable: boolean): ApiError {
  return { kind: 'api', status, code, retryable, outcomeUnknown: false }
}

describe('shouldRetrySearchRead', () => {
  it.each<[string, ApiError]>([
    ['通信断', { kind: 'network' }],
    ['Nginx の 502', { kind: 'invalid_response', status: 502 }],
    ['Nginx の 503', { kind: 'invalid_response', status: 503 }],
    ['Nginx の 504', { kind: 'invalid_response', status: 504 }],
  ])('%s は 1 回だけ再試行する', (_name, error) => {
    expect(shouldRetrySearchRead(0, error)).toBe(true)
    expect(shouldRetrySearchRead(1, error)).toBe(false)
  })

  it.each<[string, ApiError]>([
    ['JSON の 503 unavailable(retryable=true)', apiError(503, 'unavailable', true)],
    ['JSON の 500 internal_error', apiError(500, 'internal_error', false)],
    ['その他の JSON の 5xx(retryable=true)', apiError(502, 'other', true)],
    ['JSON の 400', apiError(400, 'invalid_request', false)],
    ['JSON の 404', apiError(404, 'document_not_found', false)],
    ['タイムアウト', { kind: 'timeout' }],
    ['非 JSON の 414', { kind: 'invalid_response', status: 414 }],
    ['非 JSON の 500', { kind: 'invalid_response', status: 500 }],
    ['形の違う 200', { kind: 'invalid_response', status: 200 }],
    ['status のない invalid_response', { kind: 'invalid_response' }],
  ])('%s は再試行しない', (_name, error) => {
    expect(shouldRetrySearchRead(0, error)).toBe(false)
  })

  it('ApiError でない値は再試行しない', () => {
    expect(shouldRetrySearchRead(0, new TypeError('Failed to fetch'))).toBe(false)
    expect(shouldRetrySearchRead(0, undefined)).toBe(false)
  })
})

describe('createSearchQueryClient', () => {
  it('既定値: 再試行の判定と 1 秒の間隔・staleTime 0・gcTime 5 分・フォーカスと再接続で再取得しない・常に送る', () => {
    const queryClient = createSearchQueryClient()

    expect(queryClient.getDefaultOptions()).toEqual({
      queries: {
        retry: shouldRetrySearchRead,
        retryDelay: 1000,
        staleTime: 0,
        refetchOnWindowFocus: false,
        refetchOnReconnect: false,
        gcTime: 300_000,
        networkMode: 'always',
      },
    })
    queryClient.clear()
  })
})
