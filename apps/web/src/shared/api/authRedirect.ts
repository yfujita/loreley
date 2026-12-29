// API の 401・403 で、ログイン画面かパスワード変更画面へページごと移る(認証の設計 10.2・11 章)。
// 全部の API クライアントが、失敗を ApiError にした後で呼ぶ。
import { isApiError } from '@/shared/api/apiError'
import { leavePage } from '@/shared/lib/pageNavigation'

// `next` は符号化せずに末尾に置く。nginx の 302 が符号化できないので、画面の側も同じ形にする。
export function loginUrl(next: string): string {
  return `/account/login?next=${next}`
}

export function passwordUrl(next: string): string {
  return `/account/password?next=${next}`
}

/** 今の画面の、Origin を除いた URL。 */
export function currentPagePath(): string {
  const { pathname, search, hash } = window.location
  return `${pathname}${search}${hash}`
}

function authPageFor(error: unknown): string | null {
  if (!isApiError(error) || error.kind !== 'api') return null
  if (error.status === 401 && error.code === 'unauthenticated') return loginUrl(currentPagePath())
  if (error.status === 403 && error.code === 'password_change_required') {
    return passwordUrl(currentPagePath())
  }
  return null
}

/**
 * 認証の失敗なら画面を移り、決着しない Promise を返す(移るまでの間に、失敗の文言を出さないため)。
 * それ以外は、受け取った値をそのまま返す。
 */
export function leaveOnAuthError(error: unknown): unknown {
  const authPage = authPageFor(error)
  if (authPage === null) return error

  leavePage(authPage)
  return new Promise<never>(() => {})
}
