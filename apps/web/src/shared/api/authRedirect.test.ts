import { beforeEach, describe, expect, it } from 'vitest'

import { leavePage } from '@/shared/lib/pageNavigation'

import type { ApiError } from './apiError'
import { leaveOnAuthError } from './authRedirect'

const apiError = (status: number, code: string): ApiError => ({
  kind: 'api',
  status,
  code,
  retryable: false,
  outcomeUnknown: false,
})

describe('leaveOnAuthError(認証の設計 11 章)', () => {
  beforeEach(() => {
    window.history.replaceState(null, '', '/search/?q=a&source=b')
  })

  it.each([
    [401, 'unauthenticated', '/account/login?next=/search/?q=a&source=b'],
    [403, 'password_change_required', '/account/password?next=/search/?q=a&source=b'],
  ])('%i %s はページごと移り、決着しない', async (status, code, url) => {
    const result = leaveOnAuthError(apiError(status, code))

    expect(leavePage).toHaveBeenCalledExactlyOnceWith(url)
    const settled = await Promise.race([
      result,
      new Promise((resolve) => window.setTimeout(() => resolve('pending'), 0)),
    ])
    expect(settled).toBe('pending')
  })

  it.each<[string, unknown]>([
    ['権限がない 403', apiError(403, 'forbidden')],
    ['Origin の拒否', apiError(403, 'origin_not_allowed')],
    ['パスワード違いの 401', apiError(401, 'invalid_credentials')],
    ['コードのない 401(プロキシ)', { kind: 'invalid_response', status: 401 }],
    ['通信の失敗', { kind: 'network' }],
  ])('%sは、そのまま返して移らない', (_name, error) => {
    expect(leaveOnAuthError(error)).toBe(error)
    expect(leavePage).not.toHaveBeenCalled()
  })
})
