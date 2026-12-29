// ログイン中の利用者(AU-03 `GET /me`)とログアウト(AU-02)。全 View の利用者メニューと `account/` が使う。
import { requestAuthApi } from '@/shared/api/authApi'
import type { ResponseShape } from '@/shared/api/responseShape'

export type Role = 'admin' | 'user'

export type CurrentUser = {
  username: string
  role: Role
  isPasswordChangeRequired: boolean
}

/** AU-01・03・04 の応答(`Me`)の形。 */
export const ME_SHAPE: ResponseShape = {
  fields: { username: 'string', role: 'string', password_change_required: 'boolean' },
}

/** 形を検査した `Me` の本文を変換する。 */
export function toCurrentUser(body: unknown): CurrentUser {
  const { username, role, password_change_required } = body as {
    username: string
    role: string
    password_change_required: boolean
  }
  return {
    username,
    // 知らない値は、権限の小さい方にする(管理画面の導線を出さない)。
    role: role === 'admin' ? 'admin' : 'user',
    isPasswordChangeRequired: password_change_required,
  }
}

/** `staysOnUnauthenticated` は、ログイン画面だけが使う(未ログインならフォームを出す)。 */
export async function fetchCurrentUser(
  options: { staysOnUnauthenticated?: boolean } = {},
): Promise<CurrentUser> {
  const body = await requestAuthApi({ method: 'GET', path: '/me', shape: ME_SHAPE, ...options })
  return toCurrentUser(body)
}

export async function logout(): Promise<void> {
  await requestAuthApi({ method: 'POST', path: '/logout' })
}
