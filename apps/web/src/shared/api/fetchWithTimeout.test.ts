import { describe, expect, it } from 'vitest'

import { useFetchStub } from '../../../tests/support/admin/fetchStub'
import { createFetchWithTimeout } from './fetchWithTimeout'

const stub = useFetchStub()

// このテストは Response の作り直しだけを見る(タイムアウトの値と時間切れは、値を渡す API クライアント側のテストで見る)。
const fetchWithTimeout = createFetchWithTimeout(() => 45_000)

describe('タイムアウト付き fetch が返す Response', () => {
  it('本文を読み切って作り直した Response も、status・statusText・headers・本文を保つ', async () => {
    stub.respondWith(
      () =>
        new Response('{"a":1}', {
          status: 202,
          statusText: 'Accepted',
          headers: { 'content-type': 'application/json', 'x-trace': 'abc' },
        }),
    )

    const response = await fetchWithTimeout(new Request('http://localhost/api/admin/v1/meta'))

    expect(response.status).toBe(202)
    expect(response.statusText).toBe('Accepted')
    expect(response.headers.get('x-trace')).toBe('abc')
    expect(response.headers.get('content-type')).toBe('application/json')
    expect(await response.json()).toEqual({ a: 1 })
  })

  it('content-length を外して Response を作り直す(読み切った本文と食い違う値を残さない)', async () => {
    stub.respondWith({
      kind: 'response',
      status: 200,
      contentType: 'application/json',
      body: '{"a":1}',
      headers: { 'content-length': '999' },
    })

    const response = await fetchWithTimeout(new Request('http://localhost/api/admin/v1/meta'))

    expect(response.headers.has('content-length')).toBe(false)
    expect(response.headers.get('content-type')).toBe('application/json')
    expect(await response.json()).toEqual({ a: 1 })
  })

  it('本文を持てないステータス(204・304)でも、例外にならず本文は空', async () => {
    for (const status of [204, 304]) {
      stub.respondWith(() => new Response(null, { status }))

      const response = await fetchWithTimeout(new Request('http://localhost/api/admin/v1/meta'))

      expect(response.status).toBe(status)
      expect(await response.text()).toBe('')
    }
  })
})
