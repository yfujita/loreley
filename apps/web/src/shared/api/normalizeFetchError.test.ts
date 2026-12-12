import { describe, expect, it } from 'vitest'

import { isAbortError, isTimeoutError, normalizeFetchError } from './normalizeFetchError'

function responseOf(status: number): Response {
  return new Response(null, { status: status === 204 ? 204 : status })
}

describe('normalizeFetchError(E 5.3 の表の各行)', () => {
  it('4xx・5xx で本文が A 5.2 の JSON → kind=api(status・code・retryable・details・outcomeUnknown)', () => {
    const body = {
      error: {
        code: 'lock_held',
        message: 'x',
        retryable: false,
        details: { lock_state: 'held_crawl' },
      },
    }

    expect(normalizeFetchError(body, responseOf(409))).toEqual({
      kind: 'api',
      status: 409,
      code: 'lock_held',
      retryable: false,
      details: { lock_state: 'held_crawl' },
      outcomeUnknown: false,
    })
  })

  it('details.outcome_unknown=true → outcomeUnknown=true(crawler_response_lost)', () => {
    const body = {
      error: {
        code: 'crawler_response_lost',
        message: 'x',
        retryable: false,
        details: { outcome_unknown: true },
      },
    }

    expect(normalizeFetchError(body, responseOf(504))).toMatchObject({
      kind: 'api',
      status: 504,
      outcomeUnknown: true,
    })
  })

  it.each([
    ['false', false],
    ['文字列 "true"', 'true'],
    ['数値 1', 1],
    ['null', null],
  ])(
    'details.outcome_unknown が %s のときは outcomeUnknown=false(true のときだけ結果不明)',
    (_name, value) => {
      const body = {
        error: {
          code: 'crawler_unavailable',
          message: 'x',
          retryable: true,
          details: { outcome_unknown: value },
        },
      }

      expect(normalizeFetchError(body, responseOf(503))).toMatchObject({
        kind: 'api',
        outcomeUnknown: false,
        details: { outcome_unknown: value },
      })
    },
  )

  it('details がなければ details のキーを持たない', () => {
    const result = normalizeFetchError(
      { error: { code: 'unavailable', retryable: true } },
      responseOf(503),
    )

    expect(result).toEqual({
      kind: 'api',
      status: 503,
      code: 'unavailable',
      retryable: true,
      outcomeUnknown: false,
    })
    expect(result).not.toHaveProperty('details')
  })

  it('JSON だが error.code を持たない → invalid_response(status)', () => {
    expect(normalizeFetchError({ detail: 'Not Found' }, responseOf(404))).toEqual({
      kind: 'invalid_response',
      status: 404,
    })
    expect(normalizeFetchError({ error: { message: 'x' } }, responseOf(500))).toEqual({
      kind: 'invalid_response',
      status: 500,
    })
  })

  it.each([502, 503, 504, 413])('Nginx の HTML(string)%i → invalid_response(status)', (status) => {
    expect(normalizeFetchError('<html>error</html>', responseOf(status))).toEqual({
      kind: 'invalid_response',
      status,
    })
  })

  it('空の本文(空文字)→ invalid_response(status)', () => {
    expect(normalizeFetchError('', responseOf(502))).toEqual({
      kind: 'invalid_response',
      status: 502,
    })
  })

  it('2xx で本文が JSON でない(SyntaxError)→ invalid_response(status 200)', () => {
    expect(normalizeFetchError(new SyntaxError('Unexpected token <'), responseOf(200))).toEqual({
      kind: 'invalid_response',
      status: 200,
    })
  })

  it('接続できない・切断(TypeError。応答なし)→ network', () => {
    expect(normalizeFetchError(new TypeError('Failed to fetch'), undefined)).toEqual({
      kind: 'network',
    })
  })

  it('クライアントのタイムアウト(TimeoutError)→ timeout', () => {
    expect(normalizeFetchError(new DOMException('timed out', 'TimeoutError'), undefined)).toEqual({
      kind: 'timeout',
    })
  })

  it('利用者側の中断(AbortError)→ ApiError にせず、同じ値をそのまま通す', () => {
    const abortError = new DOMException('aborted', 'AbortError')

    expect(normalizeFetchError(abortError, undefined)).toBe(abortError)
  })

  it('AbortError と TimeoutError は区別される', () => {
    const abortError = new DOMException('aborted', 'AbortError')
    const timeoutError = new DOMException('timed out', 'TimeoutError')

    expect([isAbortError(abortError), isTimeoutError(abortError)]).toEqual([true, false])
    expect([isAbortError(timeoutError), isTimeoutError(timeoutError)]).toEqual([false, true])
  })

  it.each([
    ['undefined', undefined],
    ['null', null],
    ['数値', 42],
    ['想定外の Error', new Error('boom')],
  ])('想定外の値(%s・応答なし)→ invalid_response(status なし)', (_name, value) => {
    expect(normalizeFetchError(value, undefined)).toEqual({ kind: 'invalid_response' })
  })

  it('応答があるとき、想定外の値でも status を付ける', () => {
    expect(normalizeFetchError(new Error('boom'), responseOf(500))).toEqual({
      kind: 'invalid_response',
      status: 500,
    })
  })

  it('応答がなければ、JSON のエラーでも kind=api にしない(status が取れない)', () => {
    expect(normalizeFetchError({ error: { code: 'x', retryable: false } }, undefined)).toEqual({
      kind: 'invalid_response',
    })
  })
})
