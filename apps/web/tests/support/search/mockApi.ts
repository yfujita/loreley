// Playwright 用の Search API のモック(SFE 9.2)。モックするのは `/api/search/v1/…` と、Search View が読む
// Chat の状態(CEP-02。既定は「無効」)だけ。
// 表にないパスへの要求は、先に登録された捕捉(shared/e2eTest.ts)に渡して、テストを失敗させる。
import type { Page } from '@playwright/test'

const SEARCH_API_PREFIX = '/api/search/v1'

export type MockedResponse =
  | { status?: number; body: unknown }
  /** Nginx などが返す、JSON でないエラー */
  | { status: number; html: string }
  | 'network-error'
  | 'hang'

type Responder =
  | MockedResponse
  /** `Promise` を返すと、解決するまで応答を待たせる */
  | ((searchParams: URLSearchParams) => MockedResponse | Promise<MockedResponse>)

export type SearchApiTable = {
  /** SEP-03 `GET /sources` */
  sources?: Responder
  /** SEP-01 `GET /documents` */
  documents?: Responder
  /** SEP-02 `GET /documents/{document_id}` */
  document?: Responder
  /** CEP-02 `GET /api/chat/v1/status`。指定しなければ「無効」を返す */
  chatStatus?: Responder
}

const ENDPOINT_PATHS: Record<keyof SearchApiTable, (pathname: string) => boolean> = {
  sources: (pathname) => pathname === `${SEARCH_API_PREFIX}/sources`,
  documents: (pathname) => pathname === `${SEARCH_API_PREFIX}/documents`,
  document: (pathname) => pathname.startsWith(`${SEARCH_API_PREFIX}/documents/`),
  chatStatus: (pathname) => pathname === '/api/chat/v1/status',
}

// 導線がない状態を既定にして、Chat を扱わないテストが未モックの要求で失敗しないようにする。
const CHAT_DISABLED: MockedResponse = {
  body: { enabled: false, llm_host: null, llm_model: null },
}

/** A 5.2 の形のエラー応答。 */
export function apiError(status: number, code: string, retryable = false): MockedResponse {
  return { status, body: { error: { code, message: code, retryable } } }
}

export async function mockSearchApi(page: Page, table: SearchApiTable) {
  const responders: SearchApiTable = { chatStatus: CHAT_DISABLED, ...table }
  const requests: Record<keyof SearchApiTable, URLSearchParams[]> = {
    sources: [],
    documents: [],
    document: [],
    chatStatus: [],
  }

  for (const endpoint of ['sources', 'documents', 'document', 'chatStatus'] as const) {
    await page.route(
      (url) => ENDPOINT_PATHS[endpoint](url.pathname),
      async (route) => {
        const responder = responders[endpoint]
        if (responder === undefined) return route.fallback()

        const { searchParams } = new URL(route.request().url())
        requests[endpoint].push(searchParams)
        const mocked = typeof responder === 'function' ? await responder(searchParams) : responder
        // 履行も中断もしない(要求は取得中のまま残る)。
        if (mocked === 'hang') return
        if (mocked === 'network-error') return route.abort('failed')
        if ('html' in mocked) {
          return route.fulfill({
            status: mocked.status,
            contentType: 'text/html',
            body: mocked.html,
          })
        }
        return route.fulfill({ status: mocked.status ?? 200, json: mocked.body })
      },
    )
  }

  return {
    /** 受けた要求のクエリ(順) */
    requests,
    /** 応答を差し替える(以降の要求から)。 */
    respond(next: SearchApiTable): void {
      Object.assign(responders, next)
    },
  }
}
