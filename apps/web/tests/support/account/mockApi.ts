// Playwright 用の Auth API(`/api/auth/v1`)のモック。表にない要求は、先に登録された捕捉(shared/e2eTest.ts)に
// 渡して、テストを失敗させる。`GET /me` は、指定しなければ e2eTest.ts の既定(管理者でログイン済み)を使う。
import type { Page, Request } from '@playwright/test'

const AUTH_API_PREFIX = '/api/auth/v1'

export type MockedAuthResponse =
  | { status?: number; body?: unknown; headers?: Record<string, string> }
  | ((request: Request) => MockedAuthResponse)

/** キーは「メソッド + `/api/auth/v1` 以降のパス」。 */
export type AuthApiTable = Record<string, MockedAuthResponse>

export function authError(status: number, code: string): MockedAuthResponse {
  return { status, body: { error: { code, message: code, retryable: false } } }
}

export async function mockAuthApi(page: Page, table: AuthApiTable) {
  const requests: { key: string; body: unknown }[] = []
  await page.route(
    (url) => url.pathname.startsWith(`${AUTH_API_PREFIX}/`),
    (route) => {
      const request = route.request()
      const path = new URL(request.url()).pathname.slice(AUTH_API_PREFIX.length)
      const key = `${request.method()} ${path}`
      let mocked = table[key]
      if (mocked === undefined) return route.fallback()
      requests.push({ key, body: request.postData() === null ? undefined : request.postDataJSON() })
      while (typeof mocked === 'function') mocked = mocked(request)
      const { status = 200, body, headers } = mocked
      return route.fulfill({
        status,
        headers,
        ...(body === undefined ? {} : { json: body }),
      })
    },
  )
  return {
    requests,
    set(key: string, mocked: MockedAuthResponse): void {
      table[key] = mocked
    },
  }
}

/** 移った先(ほかの View。account の dev サーバーは配信しない)の代わりのページ。 */
export async function stubDestinations(page: Page): Promise<void> {
  await page.route(
    (url) => /^\/(search|chat|admin)\//.test(url.pathname),
    (route) =>
      route.fulfill({ contentType: 'text/html', body: '<!doctype html><title>移動先</title>' }),
  )
}
