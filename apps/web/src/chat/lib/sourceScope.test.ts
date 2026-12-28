import { describe, expect, it } from 'vitest'

import type { ApiError } from '@/shared/api/apiError'

import { describeScope, findUnlistedIds, toSourceListFailure } from './sourceScope'

const apiError = (status: number): ApiError => ({
  kind: 'api',
  status,
  code: 'some_code',
  retryable: false,
  outcomeUnknown: false,
})

describe('toSourceListFailure', () => {
  it.each([
    [apiError(400), false, 'HTTP 400(some_code)'],
    [apiError(503), true, 'HTTP 503(some_code)'],
    [{ kind: 'invalid_response', status: 404 } as ApiError, false, 'HTTP 404'],
    [{ kind: 'invalid_response', status: 200 } as ApiError, true, 'HTTP 200'],
    [{ kind: 'invalid_response' } as ApiError, true, null],
    [{ kind: 'network' } as ApiError, true, null],
    [{ kind: 'timeout' } as ApiError, true, null],
    [new Error('unknown'), true, null],
  ])('%j: 再試行 %s', (error, isRetryable, note) => {
    expect(toSourceListFailure(error)).toEqual({ isRetryable, note })
  })
})

describe('findUnlistedIds', () => {
  it('一覧にない選択中の ID だけを返す', () => {
    const sources = [{ source_id: 'a', status: 'active', description: null, document_count: 1 }]

    expect(findUnlistedIds(['a', 'gone'], sources)).toEqual(['gone'])
    expect(findUnlistedIds([], sources)).toEqual([])
  })
})

describe('describeScope', () => {
  it('未選択はすべて、選択ありは件数', () => {
    expect(describeScope([])).toBe('すべてのデータソースが対象です')
    expect(describeScope(['a', 'b'])).toBe('対象のデータソースは 2 件です')
  })
})
