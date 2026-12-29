// AU-01 ログインと AU-04 パスワード変更(認証の設計 6.2)。
import { requestAuthApi } from '@/shared/api/authApi'
import { ME_SHAPE, toCurrentUser, type CurrentUser } from '@/shared/api/currentUser'

export async function login(username: string, password: string): Promise<CurrentUser> {
  const body = await requestAuthApi({
    method: 'POST',
    path: '/login',
    body: { username, password },
    shape: ME_SHAPE,
  })
  return toCurrentUser(body)
}

export async function changePassword(
  currentPassword: string,
  newPassword: string,
): Promise<CurrentUser> {
  const body = await requestAuthApi({
    method: 'PUT',
    path: '/password',
    body: { current_password: currentPassword, new_password: newPassword },
    shape: ME_SHAPE,
  })
  return toCurrentUser(body)
}
