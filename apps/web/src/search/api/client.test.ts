// Search API のクライアントの設定(SFE 5.3・9.1)。生成クライアントを実際に通し、`fetch` だけを差し替える。
import { flushPromises } from '@vue/test-utils'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import {
  configureSearchApiClient,
  fetchDocument,
  fetchDocumentOptions,
  listSearchSourcesOptions,
  searchDocumentsOptions,
  type DocumentContentResponse,
  type DocumentSearchResponse,
  type SearchSourceListResponse,
} from '@/search/api'
import { checkTabUser } from '@/shared/api/tabUser'
import { discardPage } from '@/shared/lib/pageNavigation'

import { createTestQueryClient } from '../../../tests/support/shared/queryTesting'
// setup(tests/support/setup.ts)が configureSearchApiClient() を呼んだ client そのもの。
import { client as setupClient } from './generated/client.gen'

// ── fetch の差し替え(Search のテストの補助はまだないので、このファイルの中に小さく置く) ──

type Responder = (request: Request) => Response | Promise<Response>

const networkError: Responder = () => {
  throw new TypeError('Failed to fetch')
}

const requests: Request[] = []
let responder: Responder = networkError

beforeEach(() => {
  requests.length = 0
  responder = networkError
  // fetchWithTimeout は呼び出しのたびに globalThis.fetch を引く。後始末は vite.config.ts の `unstubGlobals`。
  vi.stubGlobal('fetch', async (input: RequestInfo | URL, init?: RequestInit) => {
    const request = input instanceof Request ? input : new Request(input, init)
    requests.push(request)
    return responder(request)
  })
})

function respondWith(next: Responder): void {
  responder = next
}

function json(body: unknown, status = 200): Responder {
  return () =>
    new Response(JSON.stringify(body), {
      status,
      headers: { 'content-type': 'application/json' },
    })
}

function nginxHtml(status: number): Responder {
  const title = `${status} Error`
  return () =>
    new Response(
      `<html><head><title>${title}</title></head><body><center><h1>${title}</h1></center><hr><center>nginx</center></body></html>`,
      { status, headers: { 'content-type': 'text/html' } },
    )
}

function emptyBody(status: number): Responder {
  return () => new Response(null, { status, headers: { 'content-type': 'text/plain' } })
}

/** 接続したまま返ってこない応答(タイムアウト・中断の確認用)。 */
const hang: Responder = () => new Promise<Response>(() => {})

// ── 3 SEP の取得と、形の合った応答 ──

const DOCUMENT_ID = 'doc-1'

const SEARCH_RESPONSE = {
  items: [
    {
      document_id: DOCUMENT_ID,
      title: '設計書',
      digest: ['本文の抜粋'],
      index_status: 'indexed',
      path: '/docs/a.md',
      score: 1.5,
      source_id: 'demo',
      source_updated_at: null,
      summary: null,
      url: null,
    },
  ],
  total: 1,
  limit: 10,
  offset: 0,
} satisfies DocumentSearchResponse

const DOCUMENT_RESPONSE = {
  document_id: DOCUMENT_ID,
  content: '本文',
  next_offset: null,
  total_length: 2,
  index_status: 'indexed',
  length: 2,
  offset: 0,
  path: null,
  source_id: 'demo',
  title: '設計書',
  truncated: false,
  url: null,
} satisfies DocumentContentResponse

const SOURCES_RESPONSE = {
  items: [
    {
      source_id: 'demo',
      connector_type: 'file_system',
      description: null,
      document_count: 1,
      last_completed_at: null,
      last_crawl: null,
      status: 'active',
    },
  ],
} satisfies SearchSourceListResponse

type Endpoint = {
  name: string
  path: string
  run: () => Promise<unknown>
  validBody: unknown
}

const ENDPOINTS: Endpoint[] = [
  {
    name: 'SEP-01 searchDocuments',
    path: '/api/search/v1/documents',
    run: () => createTestQueryClient().fetchQuery(searchDocumentsOptions()),
    validBody: SEARCH_RESPONSE,
  },
  {
    name: 'SEP-02 fetchDocument',
    path: `/api/search/v1/documents/${DOCUMENT_ID}`,
    run: () =>
      createTestQueryClient().fetchQuery(
        fetchDocumentOptions({ path: { document_id: DOCUMENT_ID } }),
      ),
    validBody: DOCUMENT_RESPONSE,
  },
  {
    name: 'SEP-03 listSearchSources',
    path: '/api/search/v1/sources',
    run: () => createTestQueryClient().fetchQuery(listSearchSourcesOptions()),
    validBody: SOURCES_RESPONSE,
  },
]

/** 取得を実行し、結果を `{ data }` か `{ error }` にする。 */
async function outcomeOf(
  run: () => Promise<unknown>,
  next: Responder,
): Promise<{ data: unknown } | { error: unknown }> {
  respondWith(next)
  return run().then(
    (data) => ({ data }),
    (error: unknown) => ({ error }),
  )
}

const searchDocuments = ENDPOINTS[0]!.run

// 先頭に置く(このファイルの他のテストは configureSearchApiClient() を呼ぶので、順序に依存して検証が曖昧になるのを避ける)。
describe('setup(tests/support/setup.ts)が Search のクライアントを設定している', () => {
  it('このファイルが configureSearchApiClient() を呼ぶ前に、setup 済みの client が interceptor を持つ', () => {
    expect(setupClient.interceptors.response.fns.filter((fn) => fn !== null)).toHaveLength(2)
    expect(setupClient.interceptors.error.fns.filter((fn) => fn !== null)).toHaveLength(2)
  })
})

describe('configureSearchApiClient: baseUrl と冪等性', () => {
  // setup がテスト用に絶対 baseUrl へ差し替えた client とは別の、生成直後のモジュールを読む。
  async function loadFreshModules() {
    vi.resetModules()
    const [{ client }, { configureSearchApiClient, fetchWithTimeout }] = await Promise.all([
      import('./generated/client.gen'),
      import('./client'),
    ])
    return { client, configureSearchApiClient, fetchWithTimeout }
  }

  const registered = (fns: Array<unknown>) => fns.filter((fn) => fn !== null)

  it('baseUrl は設定せず、生成物が持つ /api/search/v1 のまま(相対。同一オリジン)', async () => {
    const { client, configureSearchApiClient } = await loadFreshModules()

    configureSearchApiClient()

    expect(client.getConfig().baseUrl).toBe('/api/search/v1')
  })

  it('タイムアウト付き fetch を設定し、本文は JSON として読む', async () => {
    const { client, configureSearchApiClient, fetchWithTimeout } = await loadFreshModules()

    configureSearchApiClient()

    expect(client.getConfig().fetch).toBe(fetchWithTimeout)
    expect(client.getConfig().parseAs).toBe('json')
  })

  it('呼ぶ前の生成クライアントは interceptor を持たない(設定が configureSearchApiClient の仕事であること)', async () => {
    const { client } = await loadFreshModules()

    expect(client.interceptors.response.fns).toHaveLength(0)
    expect(client.interceptors.error.fns).toHaveLength(0)
  })

  it('2 回以上呼んでも interceptor が二重に登録されない(response は利用者の照合と本文の検査の 2 つ、error は正規化と認証の 2 つ。request は置かない)', async () => {
    const { client, configureSearchApiClient } = await loadFreshModules()

    configureSearchApiClient()
    configureSearchApiClient()
    configureSearchApiClient()

    expect(registered(client.interceptors.request.fns)).toHaveLength(0)
    expect(registered(client.interceptors.response.fns)).toHaveLength(2)
    expect(registered(client.interceptors.error.fns)).toHaveLength(2)
  })

  it('setup が設定済みの client に対して呼んでも、interceptor は増えない(search/main.ts と setup の両方が呼ぶ場合)', () => {
    configureSearchApiClient()
    configureSearchApiClient()

    expect(registered(setupClient.interceptors.response.fns)).toHaveLength(2)
    expect(registered(setupClient.interceptors.error.fns)).toHaveLength(2)
  })
})

describe('2xx の最小限の形(responseShapes.ts)の interceptor が配線されている', () => {
  it.each(ENDPOINTS)('$name: 形の合った応答は、そのまま成功として返す', async (endpoint) => {
    expect(await outcomeOf(endpoint.run, json(endpoint.validBody))).toEqual({
      data: endpoint.validBody,
    })
    expect(new URL(requests[0]!.url).pathname).toBe(endpoint.path)
    expect(requests[0]!.method).toBe('GET')
  })

  // 非空だが誤った形のオブジェクト。項目ごとの網羅は responseShapes.test.ts。
  it.each(ENDPOINTS)(
    '$name: 非空で誤った形の 2xx は成功にしない(invalid_response・status つき)',
    async (endpoint) => {
      expect(await outcomeOf(endpoint.run, json({ x: 1 }))).toEqual({
        error: { kind: 'invalid_response', status: 200 },
      })
    },
  )

  it.each([204, 205])(
    '%i(本文なし)は、`{}` を成功として返さず invalid_response(status つき)。Search API は返さない',
    async (status) => {
      expect(await outcomeOf(searchDocuments, () => new Response(null, { status }))).toEqual({
        error: { kind: 'invalid_response', status },
      })
    },
  )
})

describe('リクエストの URL の組み立て(SEP-01・SEP-02)', () => {
  it('SEP-02: document_id の / ・ ? ・ # ・空白・日本語は、パスの 1 セグメントにエンコードされる(クエリに漏れない)', async () => {
    const documentId = 'a/b?c#d 設計'

    await outcomeOf(
      () =>
        createTestQueryClient().fetchQuery(
          fetchDocumentOptions({ path: { document_id: documentId } }),
        ),
      json(DOCUMENT_RESPONSE),
    )

    const url = new URL(requests[0]!.url)
    expect(url.pathname).toBe('/api/search/v1/documents/a%2Fb%3Fc%23d%20%E8%A8%AD%E8%A8%88')
    expect(url.search).toBe('')
    expect(url.hash).toBe('')
  })

  it('SEP-01: q・limit・offset と、source_ids の配列(同じキーの繰り返し)がクエリになる', async () => {
    await outcomeOf(
      () =>
        createTestQueryClient().fetchQuery(
          searchDocumentsOptions({
            query: { q: '設計 書', source_ids: ['demo', 'wiki'], limit: 20, offset: 40 },
          }),
        ),
      json(SEARCH_RESPONSE),
    )

    const { searchParams } = new URL(requests[0]!.url)
    expect(searchParams.get('q')).toBe('設計 書')
    expect(searchParams.getAll('source_ids')).toEqual(['demo', 'wiki'])
    expect(searchParams.get('limit')).toBe('20')
    expect(searchParams.get('offset')).toBe('40')
  })
})

describe('JSON でない応答・空の本文・通信断(SFE 9.1)', () => {
  it.each([502, 503, 504])(
    'Nginx の HTML の %i は invalid_response(status つき。api の JSON のエラーと区別する)',
    async (status) => {
      expect(await outcomeOf(searchDocuments, nginxHtml(status))).toEqual({
        error: { kind: 'invalid_response', status },
      })
    },
  )

  it('2xx で HTML の本文(誤配信)は、文字列を成功として返さず invalid_response(status 200)', async () => {
    expect(await outcomeOf(searchDocuments, nginxHtml(200))).toEqual({
      error: { kind: 'invalid_response', status: 200 },
    })
  })

  it('空の本文の 200 は、`{}` を成功として返さず invalid_response(status 200)', async () => {
    expect(await outcomeOf(searchDocuments, emptyBody(200))).toEqual({
      error: { kind: 'invalid_response', status: 200 },
    })
  })

  it('空の本文の 503 は invalid_response(status 503)', async () => {
    expect(await outcomeOf(searchDocuments, emptyBody(503))).toEqual({
      error: { kind: 'invalid_response', status: 503 },
    })
  })

  it('api の JSON のエラー(503 unavailable)は kind: api', async () => {
    const body = { error: { code: 'unavailable', message: 'fixed', retryable: true } }

    expect(await outcomeOf(searchDocuments, json(body, 503))).toEqual({
      error: {
        kind: 'api',
        status: 503,
        code: 'unavailable',
        retryable: true,
        outcomeUnknown: false,
      },
    })
  })

  it('通信断(fetch の TypeError)は kind: network', async () => {
    expect(await outcomeOf(searchDocuments, networkError)).toEqual({
      error: { kind: 'network' },
    })
  })
})

describe('タイムアウト(45 秒。SFE 5.3)', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })
  afterEach(() => {
    vi.useRealTimers()
  })

  it.each(ENDPOINTS)('$name: 45 秒で時間切れになり、timeout として投げられる', async (endpoint) => {
    const outcome = outcomeOf(endpoint.run, hang)
    let settled = false
    void outcome.then(() => (settled = true))

    await vi.advanceTimersByTimeAsync(44_999)
    expect(settled).toBe(false)

    await vi.advanceTimersByTimeAsync(1)
    expect(await outcome).toEqual({ error: { kind: 'timeout' } })
  })

  it('時間内に本文まで届いたら、成功して data を返す(タイマーは残らない)', async () => {
    const data = await outcomeOf(searchDocuments, json(SEARCH_RESPONSE))

    expect(data).toEqual({ data: SEARCH_RESPONSE })
    expect(vi.getTimerCount()).toBe(0)
  })
})

describe('公開口の fetchDocument(手書きの Query が呼ぶ。SFE 5.8)', () => {
  const request = { path: { document_id: DOCUMENT_ID }, query: { offset: 10_000 } }

  it('offset をクエリにして取得し、data を返す', async () => {
    respondWith(json(DOCUMENT_RESPONSE))

    const { data } = await fetchDocument({ ...request, throwOnError: true })

    expect(data).toEqual(DOCUMENT_RESPONSE)
    expect(new URL(requests[0]!.url).search).toBe('?offset=10000')
  })

  it('渡した signal は Request に載り、中断すると AbortError のまま投げる', async () => {
    respondWith(hang)
    const controller = new AbortController()

    const outcome = fetchDocument({
      ...request,
      signal: controller.signal,
      throwOnError: true,
    }).then(
      () => 'resolved',
      (error: unknown) => error,
    )
    await vi.waitFor(() => expect(requests).toHaveLength(1))
    expect(requests[0]!.signal.aborted).toBe(false)
    controller.abort()

    expect(await outcome).toMatchObject({ name: 'AbortError' })
    expect(requests[0]!.signal.aborted).toBe(true)
  })
})

describe('利用者側の中断(AbortError)', () => {
  // Query が `queryFn` に渡す文脈(key とシグナル)を再現して、シグナルつきで取得する。
  // 生成の SDK は `signal` を Request に載せて fetch に渡す(第 2 引数ではない)。
  async function searchWithSignal(signal: AbortSignal): Promise<unknown> {
    const options = searchDocumentsOptions()
    const queryFn = options.queryFn as (context: unknown) => Promise<unknown>
    return queryFn({ queryKey: options.queryKey, signal, meta: undefined }).then(
      () => 'resolved',
      (error: unknown) => error,
    )
  }

  it('fetch の待ち中に中断すると AbortError のまま(timeout にならず、ApiError にもならない)', async () => {
    respondWith(hang)
    const controller = new AbortController()

    const outcome = searchWithSignal(controller.signal)
    await vi.waitFor(() => expect(requests).toHaveLength(1))
    controller.abort()

    const error = await outcome
    expect(error).toMatchObject({ name: 'AbortError' })
    expect(error).not.toHaveProperty('kind')
  })

  it('中断済みのシグナルなら送信せず、AbortError のまま', async () => {
    respondWith(json(SEARCH_RESPONSE))
    const controller = new AbortController()
    controller.abort()

    const error = await searchWithSignal(controller.signal)

    expect(error).toMatchObject({ name: 'AbortError' })
    expect(error).not.toHaveProperty('kind')
    expect(requests).toHaveLength(0)
  })
})

// このタブの利用者はモジュールの状態で、決めると戻せないので、ファイルの最後に置く。
describe('別の利用者への応答を使わない interceptor が配線されている', () => {
  it.each([200, 404])(
    'ログイン済みのタブに guest の %i が届いたら、成功にも失敗にもせず画面を捨てる',
    async (status) => {
      checkTabUser({ username: 'tanaka', isGuest: false })
      respondWith(
        () =>
          new Response(JSON.stringify(SOURCES_RESPONSE), {
            status,
            headers: { 'content-type': 'application/json', 'x-loreley-guest': '1' },
          }),
      )
      const settled = vi.fn()

      void createTestQueryClient().fetchQuery(listSearchSourcesOptions()).then(settled, settled)

      await vi.waitFor(() => expect(discardPage).toHaveBeenCalledOnce())
      await flushPromises()
      expect(settled).not.toHaveBeenCalled()
    },
  )
})
