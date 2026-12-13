// SEP-03 の取得の状態 → 絞り込みの表示(UI 5.4)。
import { describe, expect, it } from 'vitest'

import type { ApiError } from '@/shared/api/apiError'

import { hasNoSources, toSourceListState } from './sourceListState'

const UNAVAILABLE = apiError(503, 'unavailable')
const BAD_REQUEST = apiError(400, 'invalid_request')

function apiError(status: number, code: string): ApiError {
  return { kind: 'api', status, code, retryable: false, outcomeUnknown: false }
}

describe('toSourceListState', () => {
  it('取得できていて失敗もしていなければ loading', () => {
    expect(toSourceListState({ sources: undefined, error: null, retryingError: null })).toEqual({
      status: 'loading',
    })
  })

  it('取得できていれば ready', () => {
    expect(toSourceListState({ sources: [], error: null, retryingError: null })).toEqual({
      status: 'ready',
      sources: [],
    })
  })

  it('失敗は、SEP-03 の失敗の種類にする', () => {
    expect(
      toSourceListState({ sources: undefined, error: BAD_REQUEST, retryingError: null }),
    ).toEqual({
      status: 'error',
      error: {
        kind: 'unexpected_rejection',
        isRetryable: false,
        note: 'HTTP 400(invalid_request)',
      },
      isRetrying: false,
    })
  })

  it('再試行の取得中は `error` が消えても、直前の失敗のまま', () => {
    expect(
      toSourceListState({ sources: undefined, error: null, retryingError: UNAVAILABLE }),
    ).toMatchObject({ status: 'error', error: { kind: 'unavailable' }, isRetrying: true })
  })
})

describe('hasNoSources', () => {
  it('取得に成功して 0 件のときだけ true', () => {
    expect(hasNoSources({ status: 'ready', sources: [] })).toBe(true)
    expect(hasNoSources({ status: 'loading' })).toBe(false)
    expect(
      hasNoSources(
        toSourceListState({ sources: undefined, error: UNAVAILABLE, retryingError: null }),
      ),
    ).toBe(false)
  })
})
