// Vitest 用: `fetch` を差し替え、Search の生成クライアントを**実際に通して**要求を記録する(SFE 9.1。MSW は使わない)。
// 差し替えの後始末は vite.config.ts の `unstubGlobals` が行う。
import { beforeEach, vi } from 'vitest'

import { answerCurrentUser } from '../shared/authFetchStub'

export type Responder = (request: Request) => Response | Promise<Response>

export function jsonResponse(body: unknown, status = 200): Responder {
  return () =>
    new Response(JSON.stringify(body), {
      status,
      headers: { 'content-type': 'application/json' },
    })
}

export function apiErrorResponse(status: number, code: string, retryable = false): Responder {
  return jsonResponse({ error: { code, message: code, retryable } }, status)
}

export const networkError: Responder = () => {
  throw new TypeError('Failed to fetch')
}

/** 接続したまま返ってこない応答。 */
export const hang: Responder = () => new Promise<Response>(() => {})

/** テストが好きな時点で返せる応答。古い応答が後から届く順序などを作る。 */
export function deferredResponse() {
  let resolve: (response: Response) => void = () => {}
  const pending = new Promise<Response>((settle) => {
    resolve = settle
  })
  const responder: Responder = () => pending
  return {
    responder,
    resolveJson(body: unknown, status = 200): void {
      resolve(
        new Response(JSON.stringify(body), {
          status,
          headers: { 'content-type': 'application/json' },
        }),
      )
    },
  }
}

const chatDisabled = jsonResponse({ enabled: false, llm_host: null, llm_model: null })

/**
 * `describe` の外か直下で呼ぶ。テストごとに記録を空にし、応答は通信断から始める。
 * Chat の状態(CEP-02)は Search API の要求と分け、記録せずに「無効」を返す(`respondChatStatusWith` で差し替える)。
 * 利用者メニューの `me` も、記録せずにログイン済みを返す。
 */
export function useSearchFetchStub() {
  const requests: Request[] = []
  let responder: Responder = networkError
  let chatStatusResponder: Responder = chatDisabled

  beforeEach(() => {
    requests.length = 0
    responder = networkError
    chatStatusResponder = chatDisabled
    vi.stubGlobal('fetch', async (input: RequestInfo | URL, init?: RequestInit) => {
      const me = answerCurrentUser(input)
      if (me !== null) return me
      const request = input instanceof Request ? input : new Request(input, init)
      if (new URL(request.url).pathname === '/api/chat/v1/status') {
        return chatStatusResponder(request)
      }
      requests.push(request)
      return responder(request)
    })
  })

  return {
    /** 要求の `signal` は、呼び出し側(Query)の中断を伝える */
    requests,
    respondWith(next: Responder): void {
      responder = next
    },
    respondChatStatusWith(next: Responder): void {
      chatStatusResponder = next
    },
    /** `n` 番目(0 始まり)の要求のクエリ。 */
    searchParamsOf(n: number): URLSearchParams {
      const request = requests[n]
      if (request === undefined) throw new Error(`no request #${n}`)
      return new URL(request.url).searchParams
    },
  }
}
