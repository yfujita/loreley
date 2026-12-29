import { describe, expect, it } from 'vitest'

import type { ApiError } from '@/shared/api/apiError'

import { describeSearchError, type SearchEndpoint } from './errorView'

const ENDPOINTS: SearchEndpoint[] = ['search', 'document', 'sources']

const apiError = (status: number, code: string, fields?: string[]): ApiError => ({
  kind: 'api',
  status,
  code,
  retryable: false,
  outcomeUnknown: false,
  ...(fields !== undefined && {
    details: { errors: fields.map((field) => ({ field, reason: 'range' })) },
  }),
})

const invalidResponse = (status?: number): ApiError => ({
  kind: 'invalid_response',
  ...(status !== undefined && { status }),
})

describe('describeSearchError: JSON のエラー', () => {
  it.each(ENDPOINTS)('%s の 503 unavailable は再試行できる', (endpoint) => {
    expect(describeSearchError(apiError(503, 'unavailable'), endpoint)).toEqual({
      kind: 'unavailable',
      isRetryable: true,
      note: 'HTTP 503(unavailable)',
    })
  })

  it.each(ENDPOINTS)(
    '%s の 503 setup_incomplete は、初期設定の未完了で再試行できる',
    (endpoint) => {
      expect(describeSearchError(apiError(503, 'setup_incomplete'), endpoint)).toMatchObject({
        kind: 'setup_incomplete',
        isRetryable: true,
      })
    },
  )

  it.each(ENDPOINTS)('%s の 403 origin_not_allowed は、再試行しない', (endpoint) => {
    expect(describeSearchError(apiError(403, 'origin_not_allowed'), endpoint)).toMatchObject({
      kind: 'origin_not_allowed',
      isRetryable: false,
    })
  })

  it.each([
    [500, 'internal_error'],
    [503, 'http_error'],
    [502, 'unavailable'],
  ])('それ以外の 5xx(%i %s)は予期しないエラーで再試行できる', (status, code) => {
    expect(describeSearchError(apiError(status, code), 'search')).toEqual({
      kind: 'unexpected_failure',
      isRetryable: true,
      note: `HTTP ${status}(${code})`,
    })
  })

  it('SEP-01 の 400 の field=q は、入力欄の長さのエラー', () => {
    const error = apiError(400, 'invalid_request', ['q', 'source_ids'])

    expect(describeSearchError(error, 'search')).toEqual({
      kind: 'keyword_too_long',
      isRetryable: false,
      note: 'HTTP 400(invalid_request)',
    })
  })

  it.each(['source_ids', 'source_ids[0]', 'source_ids[49]'])(
    'SEP-01 の 400 の field=%s は、データソースの指定の誤り',
    (field) => {
      const error = apiError(400, 'invalid_request', [field])

      expect(describeSearchError(error, 'search')).toMatchObject({
        kind: 'invalid_sources',
        isRetryable: false,
      })
    },
  )

  it.each([
    ['offset', apiError(400, 'invalid_request', ['offset'])],
    ['limit', apiError(400, 'invalid_request', ['limit'])],
    ['未知の項目', apiError(400, 'invalid_request', ['source_ids_x'])],
    ['details なし', apiError(400, 'invalid_request')],
    ['invalid_request でない 400 の field=q', apiError(400, 'http_error', ['q'])],
    ['404 not_found', apiError(404, 'not_found')],
    ['404 document_not_found(SEP-01 では想定外)', apiError(404, 'document_not_found')],
    ['405', apiError(405, 'method_not_allowed')],
    ['429', apiError(429, 'http_error')],
  ])('SEP-01 のその他の 4xx は予期しないエラー(再試行なし): %s', (_, error) => {
    expect(describeSearchError(error, 'search')).toMatchObject({
      kind: 'unexpected_rejection',
      isRetryable: false,
    })
  })

  it.each(['document', 'sources'] as const)(
    '%s では、400 の q・source_ids を特別扱いしない',
    (endpoint) => {
      for (const field of ['q', 'source_ids']) {
        const error = apiError(400, 'invalid_request', [field])

        expect(describeSearchError(error, endpoint).kind).toBe('unexpected_rejection')
      }
    },
  )

  it('errors が配列でない・要素の形が違っても、例外にしない', () => {
    for (const errors of ['q', [null, 'q', { field: 1 }]]) {
      const error = { ...apiError(400, 'invalid_request'), details: { errors } }

      expect(describeSearchError(error, 'search').kind).toBe('unexpected_rejection')
    }
  })

  it('SEP-02 の 404 document_not_found は「見つからない」', () => {
    expect(describeSearchError(apiError(404, 'document_not_found'), 'document')).toEqual({
      kind: 'document_not_found',
      isRetryable: false,
      note: 'HTTP 404(document_not_found)',
    })
  })

  it('SEP-02 でも 404 でない document_not_found は「見つからない」にしない', () => {
    expect(describeSearchError(apiError(400, 'document_not_found'), 'document')).toMatchObject({
      kind: 'unexpected_rejection',
      isRetryable: false,
    })
  })
})

describe('describeSearchError: JSON でない応答', () => {
  it('SEP-01 の 414 は、条件が長すぎる', () => {
    expect(describeSearchError(invalidResponse(414), 'search')).toEqual({
      kind: 'query_too_long',
      isRetryable: false,
      note: 'HTTP 414',
    })
  })

  it.each(['document', 'sources'] as const)('%s の 414 は予期しないエラー(4xx)', (endpoint) => {
    expect(describeSearchError(invalidResponse(414), endpoint)).toMatchObject({
      kind: 'unexpected_rejection',
      isRetryable: false,
    })
  })

  it.each([
    [502, 'gateway_unreachable', true],
    [503, 'gateway_unreachable', true],
    [504, 'no_response', true],
    [400, 'unexpected_rejection', false],
    [413, 'unexpected_rejection', false],
    [499, 'unexpected_rejection', false],
    [200, 'unexpected_failure', true],
    [500, 'unexpected_failure', true],
    [505, 'unexpected_failure', true],
  ])('%i は %s(再試行 %s)', (status, kind, isRetryable) => {
    for (const endpoint of ENDPOINTS) {
      expect(describeSearchError(invalidResponse(status), endpoint)).toEqual({
        kind,
        isRetryable,
        note: `HTTP ${status}`,
      })
    }
  })

  it('status がなければ予期しないエラーで、補助文字なし', () => {
    expect(describeSearchError(invalidResponse(), 'search')).toEqual({
      kind: 'unexpected_failure',
      isRetryable: true,
      note: null,
    })
  })
})

describe('describeSearchError: 応答がない', () => {
  it('タイムアウトは 504 と同じ種類で、補助文字なし', () => {
    expect(describeSearchError({ kind: 'timeout' }, 'search')).toEqual({
      kind: 'no_response',
      isRetryable: true,
      note: null,
    })
  })

  it('通信断', () => {
    expect(describeSearchError({ kind: 'network' }, 'sources')).toEqual({
      kind: 'network',
      isRetryable: true,
      note: null,
    })
  })

  it.each([new Error('boom'), 'text', null, { error: { code: 'unavailable' } }])(
    'ApiError でない値は予期しないエラー: %s',
    (error) => {
      expect(describeSearchError(error, 'search')).toEqual({
        kind: 'unexpected_failure',
        isRetryable: true,
        note: null,
      })
    },
  )
})
