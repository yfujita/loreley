import { describe, expect, it, vi } from 'vitest'

import { checkTabUser } from '@/shared/api/tabUser'
import { discardPage, leavePage } from '@/shared/lib/pageNavigation'

import { sourcesBody } from '../../../tests/support/chat/events'
import { authFailuresAt } from '../../../tests/support/shared/authFailures'
import { fetchSources } from './sources'

function respondWith(body: string, status = 200): () => string {
  let requestedUrl = ''
  vi.stubGlobal('fetch', async (input: Request) => {
    requestedUrl = input.url
    return new Response(body, { status })
  })
  return () => requestedUrl
}

describe('fetchSources', () => {
  it('SEP-03 を読み、一覧を返す', async () => {
    const requestedUrl = respondWith(JSON.stringify(sourcesBody('a', 'b')))

    await expect(fetchSources()).resolves.toEqual(sourcesBody('a', 'b').items)
    expect(new URL(requestedUrl()).pathname).toBe('/api/search/v1/sources')
  })

  it.each([
    [
      'API のエラー',
      JSON.stringify({ error: { code: 'unavailable', message: 'm', retryable: true } }),
      503,
      { kind: 'api', status: 503, code: 'unavailable' },
    ],
    ['JSON でないエラー', '<html></html>', 502, { kind: 'invalid_response', status: 502 }],
    ['形の違う 200', '{}', 200, { kind: 'invalid_response', status: 200 }],
    [
      '項目の欠けた 200',
      JSON.stringify({ items: [{ source_id: 'a' }] }),
      200,
      { kind: 'invalid_response', status: 200 },
    ],
  ])('%s は ApiError を投げる', async (_name, body, status, expected) => {
    respondWith(body, status)

    await expect(fetchSources()).rejects.toMatchObject(expected)
  })

  it.each(authFailuresAt('/chat/'))('$status $code は移る', async ({ status, code, url }) => {
    window.history.replaceState(null, '', '/chat/')
    respondWith(JSON.stringify({ error: { code, message: 'm', retryable: false } }), status)

    void fetchSources()

    await vi.waitFor(() => expect(leavePage).toHaveBeenCalledExactlyOnceWith(url))
  })

  it('通信できないときは network', async () => {
    vi.stubGlobal('fetch', async () => {
      throw new TypeError('Failed to fetch')
    })

    await expect(fetchSources()).rejects.toEqual({ kind: 'network' })
  })
})

// このタブの利用者はモジュールの状態で、決めると戻せないので、ファイルの最後に置く。
describe('fetchSources と利用者の切り替え', () => {
  it('guest のタブに利用者の一覧が届いたら、一覧を返さず画面を捨てる', async () => {
    checkTabUser({ username: 'guest', isGuest: true })
    vi.stubGlobal(
      'fetch',
      async () =>
        new Response(JSON.stringify(sourcesBody('private')), {
          headers: { 'x-loreley-guest': '0' },
        }),
    )
    const settled = vi.fn()

    void fetchSources().then(settled, settled)

    await vi.waitFor(() => expect(discardPage).toHaveBeenCalledOnce())
    await new Promise((resolve) => window.setTimeout(resolve, 0))
    expect(settled).not.toHaveBeenCalled()
  })
})
