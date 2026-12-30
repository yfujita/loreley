// Vitest 用: `fetch` を差し替え、Auth API の代役にする。差し替えの後始末は vite.config.ts の `unstubGlobals` が行う。
import { beforeEach, vi } from 'vitest'

export type RecordedAuthRequest = { method: string; path: string; body: unknown }

type Responder = () => Response | Promise<Response>

export function jsonResponder(
  body: unknown,
  status = 200,
  headers: Record<string, string> = {},
): Responder {
  return () =>
    new Response(JSON.stringify(body), {
      status,
      headers: { 'content-type': 'application/json', ...headers },
    })
}

export function authError(
  status: number,
  code: string,
  options: { headers?: Record<string, string>; details?: unknown } = {},
): Responder {
  const error = { code, message: code, retryable: false, details: options.details }
  return jsonResponder({ error }, status, options.headers)
}

export const noContent: Responder = () => new Response(null, { status: 204 })

export const networkFailure: Responder = () => {
  throw new TypeError('Failed to fetch')
}

export const ME = {
  username: 'tanaka',
  role: 'user',
  password_change_required: false,
  is_guest: false,
}
/** 未ログインの利用者(組み込みの guest)の `me`。 */
export const GUEST_ME = { ...ME, username: 'guest', is_guest: true }

/**
 * ほかの API のテストの代役が使う。View の利用者メニューが読む `me` なら、ログイン済みの応答を返す。
 * それ以外は null。記録にも、テストが決めた応答にも混ぜない。
 */
export function answerCurrentUser(input: RequestInfo | URL): Response | null {
  const url = new URL(input instanceof Request ? input.url : String(input), window.location.origin)
  if (url.pathname !== '/api/auth/v1/me') return null
  return new Response(JSON.stringify(ME), { headers: { 'content-type': 'application/json' } })
}

/** `"GET /me"` のような「メソッド + `/api/auth/v1` 以降のパス」で応答を決める。表にない要求は通信の失敗にする。 */
export function useAuthFetchStub() {
  const requests: RecordedAuthRequest[] = []
  let table: Record<string, Responder> = {}

  beforeEach(() => {
    requests.length = 0
    table = {}
    vi.stubGlobal('fetch', async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(input, init)
      const path = new URL(request.url).pathname.replace('/api/auth/v1', '')
      const text = await request.text()
      requests.push({ method: request.method, path, body: text ? JSON.parse(text) : undefined })
      const responder = table[`${request.method} ${path}`] ?? networkFailure
      return responder()
    })
  })

  return {
    requests,
    routes(next: Record<string, Responder>): void {
      table = { ...table, ...next }
    },
  }
}
