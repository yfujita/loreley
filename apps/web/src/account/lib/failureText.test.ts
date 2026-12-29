import { describe, expect, it } from 'vitest'

import type { AuthApiError } from '@/account/api'

import { describeFailure, describeThrottle, fieldViolations, isOutcomeUnknown } from './failureText'

const apiError = (status: number, code: string, details?: Record<string, unknown>) =>
  ({
    kind: 'api',
    status,
    code,
    retryable: false,
    outcomeUnknown: false,
    details,
  }) satisfies AuthApiError

describe('describeFailure(画面仕様 1.3)', () => {
  it.each<[string, AuthApiError, string]>([
    ['unavailable', apiError(503, 'unavailable'), 'サーバーに接続できません'],
    ['通信の失敗', { kind: 'network' }, 'サーバーに接続できません'],
    ['時間切れ', { kind: 'timeout' }, 'サーバーに接続できません'],
    ['Nginx の 502', { kind: 'invalid_response', status: 502 }, 'サーバーに接続できません'],
    ['setup_incomplete', apiError(503, 'setup_incomplete'), '初期設定が完了していません'],
    ['origin', apiError(403, 'origin_not_allowed'), 'この URL からは操作できません'],
    ['そのほか', apiError(500, 'internal_error'), '想定外のエラーが発生しました'],
  ])('%s', (_name, error, title) => {
    expect(describeFailure(error).title).toBe(title)
  })

  it('想定外は、診断の補助文字を添える', () => {
    expect(describeFailure(apiError(500, 'internal_error')).note).toBe(
      'code: internal_error / HTTP 500',
    )
  })
})

describe('describeThrottle', () => {
  it.each([
    [42, '42 秒待ってから、もう一度お試しください。'],
    [undefined, '1 分ほど待ってから、もう一度お試しください。'],
  ])('Retry-After=%s', (retryAfterSecs, message) => {
    expect(describeThrottle('t', retryAfterSecs).message).toBe(message)
  })
})

describe('isOutcomeUnknown', () => {
  it.each<[AuthApiError, boolean]>([
    [{ kind: 'network' }, true],
    [{ kind: 'invalid_response', status: 504 }, true],
    [apiError(503, 'unavailable'), true],
    [apiError(503, 'setup_incomplete'), false],
    [apiError(400, 'invalid_request'), false],
  ])('%o → %s', (error, expected) => {
    expect(isOutcomeUnknown(error)).toBe(expected)
  })
})

describe('fieldViolations', () => {
  it('invalid_request の details.errors を読み、形の違う要素は捨てる', () => {
    const error = apiError(400, 'invalid_request', {
      errors: [{ field: 'new_password', reason: 'range' }, { field: 1 }, null],
    })

    expect(fieldViolations(error)).toEqual([{ field: 'new_password', reason: 'range' }])
  })

  it.each([apiError(400, 'invalid_request'), apiError(409, 'x', { errors: [] })])(
    '%o は空',
    (error) => {
      expect(fieldViolations(error)).toEqual([])
    },
  )
})
