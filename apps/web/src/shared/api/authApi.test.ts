// Auth API の呼び出しの共通部分と、`me`・ログアウト。
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { leavePage } from '@/shared/lib/pageNavigation'

import {
  authError,
  jsonResponder,
  ME,
  noContent,
  useAuthFetchStub,
} from '../../../tests/support/shared/authFetchStub'
import { requestAuthApi } from './authApi'
import { fetchCurrentUser, logout } from './currentUser'

const stub = useAuthFetchStub()

beforeEach(() => {
  vi.mocked(leavePage).mockClear()
  window.history.replaceState(null, '', '/chat/')
})

describe('fetchCurrentUser(AU-03)', () => {
  it('利用者を返す', async () => {
    stub.routes({ 'GET /me': jsonResponder({ ...ME, password_change_required: true }) })

    await expect(fetchCurrentUser()).resolves.toEqual({
      username: 'tanaka',
      role: 'user',
      isPasswordChangeRequired: true,
      isGuest: false,
    })
  })

  it('知らないロールは user にする', async () => {
    stub.routes({ 'GET /me': jsonResponder({ ...ME, role: 'owner' }) })

    await expect(fetchCurrentUser()).resolves.toMatchObject({ role: 'user' })
  })

  it('401 はログイン画面へ移る', async () => {
    stub.routes({ 'GET /me': authError(401, 'unauthenticated') })

    void fetchCurrentUser()

    await vi.waitFor(() => expect(leavePage).toHaveBeenCalledWith('/account/login?next=/chat/'))
  })

  it('ログイン画面の me は、401 でも移らない', async () => {
    stub.routes({ 'GET /me': authError(401, 'unauthenticated') })

    await expect(fetchCurrentUser({ staysOnUnauthenticated: true })).rejects.toMatchObject({
      kind: 'api',
      status: 401,
    })
    expect(leavePage).not.toHaveBeenCalled()
  })

  it('形の違う本文は invalid_response', async () => {
    stub.routes({ 'GET /me': jsonResponder({ username: 'tanaka' }) })

    await expect(fetchCurrentUser()).rejects.toEqual({ kind: 'invalid_response', status: 200 })
  })
})

describe('requestAuthApi', () => {
  it('429 は Retry-After を持つ', async () => {
    stub.routes({
      'POST /login': authError(429, 'too_many_attempts', { headers: { 'retry-after': '42' } }),
    })

    await expect(
      requestAuthApi({ method: 'POST', path: '/login', body: {} }),
    ).rejects.toMatchObject({ code: 'too_many_attempts', retryAfterSecs: 42 })
  })

  it('204 は本文を読まない', async () => {
    stub.routes({ 'POST /logout': noContent })

    await expect(logout()).resolves.toBeUndefined()
    expect(stub.requests).toEqual([{ method: 'POST', path: '/logout', body: undefined }])
  })

  it('本文のないログアウトの 503 は失敗にする', async () => {
    stub.routes({ 'POST /logout': authError(503, 'unavailable') })

    await expect(logout()).rejects.toMatchObject({ code: 'unavailable' })
  })
})
