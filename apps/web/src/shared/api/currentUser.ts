// ログイン中の利用者(AU-03 `GET /me`)とログアウト(AU-02)。全 View の利用者メニューと `account/` が使う。
import { requestAuthApi } from '@/shared/api/authApi'
import type { ResponseShape } from '@/shared/api/responseShape'
import {
  announceLogout,
  checkTabUser,
  disallowGuestInTab,
  discardPageOnAnnouncedSwitch,
  leaveIfGuestIsRejected,
} from '@/shared/api/tabUser'

export type Role = 'admin' | 'user'

export type CurrentUser = {
  username: string
  role: Role
  isPasswordChangeRequired: boolean
  /** 未ログインの利用者(組み込みの guest) */
  isGuest: boolean
}

/** AU-01・03・04 の応答(`Me`)の形。 */
export const ME_SHAPE: ResponseShape = {
  fields: {
    username: 'string',
    role: 'string',
    password_change_required: 'boolean',
    is_guest: 'boolean',
  },
}

/** ログアウトの後の移動先。guest が無効なら、nginx がログイン画面へ移す(画面は guest の状態を調べない)。 */
export const PAGE_AFTER_LOGOUT = '/search/'

/** 形を検査した `Me` の本文を変換する。 */
export function toCurrentUser(body: unknown): CurrentUser {
  const { username, role, password_change_required, is_guest } = body as {
    username: string
    role: string
    password_change_required: boolean
    is_guest: boolean
  }
  return {
    username,
    // 知らない値は、権限の小さい方にする(管理画面の導線を出さない)。
    role: role === 'admin' ? 'admin' : 'user',
    isPasswordChangeRequired: password_change_required,
    isGuest: is_guest,
  }
}

type CurrentUserOptions = { staysOnUnauthenticated?: boolean }

/** タブの利用者と照合せずに読む。通常は、照合する `fetchCurrentUser` を使う。 */
export async function requestCurrentUser(options: CurrentUserOptions = {}): Promise<CurrentUser> {
  const body = await requestAuthApi({ method: 'GET', path: '/me', shape: ME_SHAPE, ...options })
  return toCurrentUser(body)
}

/** `staysOnUnauthenticated` は、ログイン画面だけが使う(未ログインならフォームを出す)。 */
export async function fetchCurrentUser(options?: CurrentUserOptions): Promise<CurrentUser> {
  const user = await requestCurrentUser(options)
  // 移る間に、呼び出し側が移動や描画を始めないように決着させない(`leaveOnAuthError` と同じ)。
  if (leaveIfGuestIsRejected(user)) return new Promise<never>(() => {})
  checkTabUser(user)
  return user
}

/**
 * ログイン中の利用者が、このタブの利用者のままかを確かめる(未確定なら、その利用者を覚える)。
 * 違えば画面を捨てて false を返す。401・要変更はページごと移り、ほかの失敗は投げる。
 */
export async function confirmTabUser(): Promise<boolean> {
  const user = await requestCurrentUser()
  return checkTabUser(user)
}

/**
 * 利用者が替わったら画面を捨てる登録。ログイン画面以外の各アプリが、起動時に 1 回呼ぶ。
 * `allowsGuest` が false の画面(Admin View と `/account/`)は、`me` が guest なら持ち主が未確定でも捨てる。
 */
export function discardPageWhenUserSwitches({ allowsGuest = true } = {}): void {
  if (!allowsGuest) disallowGuestInTab()
  discardPageOnAnnouncedSwitch()
  // 通知が出ないまま替わることがある(ログインの応答が途中で失われたときなど)ので、表示のたびに確かめる。
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState !== 'visible') return
    // 読めなければ画面を残し、次に表示したときに確かめ直す。
    confirmTabUser().catch(() => {})
  })
}

export async function logout(): Promise<void> {
  await requestAuthApi({ method: 'POST', path: '/logout' })
  announceLogout()
}
