import { describe, expect, it, vi } from 'vitest'

import { leavePage } from '@/shared/lib/pageNavigation'

import { authFailuresAt } from '../../../tests/support/shared/authFailures'
import { fetchChatStatus } from './chatStatus'

function respondWith(body: unknown, status = 200): string[] {
  const urls: string[] = []
  vi.stubGlobal('fetch', async (request: Request) => {
    urls.push(new URL(request.url).pathname)
    return new Response(JSON.stringify(body), { status })
  })
  return urls
}

describe('fetchChatStatus(CEP-02)', () => {
  it('有効なら送り先を返す', async () => {
    const urls = respondWith({ enabled: true, llm_host: 'llm.example.com', llm_model: 'm' })

    await expect(fetchChatStatus()).resolves.toEqual({
      enabled: true,
      llmHost: 'llm.example.com',
      llmModel: 'm',
    })
    expect(urls).toEqual(['/api/chat/v1/status'])
  })

  it('無効', async () => {
    respondWith({ enabled: false, llm_host: null, llm_model: null })

    await expect(fetchChatStatus()).resolves.toEqual({ enabled: false })
  })

  it.each(authFailuresAt('/chat/'))('$status $code は移る', async ({ status, code, url }) => {
    window.history.replaceState(null, '', '/chat/')
    respondWith({ error: { code, message: 'm', retryable: false } }, status)

    void fetchChatStatus()

    await vi.waitFor(() => expect(leavePage).toHaveBeenCalledExactlyOnceWith(url))
  })

  it.each([
    ['200 以外', {}, 503],
    ['enabled がない', {}, 200],
    ['有効なのに送り先がない', { enabled: true, llm_host: null, llm_model: null }, 200],
  ])('%sは例外', async (_name, body, status) => {
    respondWith(body, status)

    await expect(fetchChatStatus()).rejects.toThrow()
  })
})
