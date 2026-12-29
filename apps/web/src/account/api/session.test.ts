// ログイン・パスワード変更は、新しいセッションをほかのタブに知らせる(認証の設計 11 章)。
import { describe, expect, it, vi } from 'vitest'

import {
  authError,
  jsonResponder,
  ME,
  useAuthFetchStub,
} from '../../../tests/support/shared/authFetchStub'
import { changePassword, login } from './session'

const stub = useAuthFetchStub()

describe('ほかのタブへの通知', () => {
  it.each([
    ['ログイン', 'POST /login', () => login('tanaka', 'password')],
    ['パスワード変更', 'PUT /password', () => changePassword('current', 'next')],
  ])('%sに成功したら、利用者名を知らせる', async (_title, route, send) => {
    const post = vi.spyOn(BroadcastChannel.prototype, 'postMessage')
    stub.routes({ [route]: jsonResponder(ME) })

    await send()

    expect(post).toHaveBeenCalledExactlyOnceWith({ type: 'login', username: 'tanaka' })
    post.mockRestore()
  })

  it('失敗したら知らせない', async () => {
    const post = vi.spyOn(BroadcastChannel.prototype, 'postMessage')
    stub.routes({ 'POST /login': authError(401, 'invalid_credentials') })

    await expect(login('tanaka', 'wrong')).rejects.toBeDefined()

    expect(post).not.toHaveBeenCalled()
    post.mockRestore()
  })
})
