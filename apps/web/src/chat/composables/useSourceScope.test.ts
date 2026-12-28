// 一覧の読み込み・再試行・読み直しと、選択の扱い(CFE 5.1)。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import { effectScope } from 'vue'

import { sourcesBody } from '../../../tests/support/chat/events'
import { useChatFetchStub } from '../../../tests/support/chat/fetchStub'
import { useSourceScope } from './useSourceScope'

const stub = useChatFetchStub()

const createScope = () => effectScope().run(useSourceScope)!

async function settle(): Promise<void> {
  await flushPromises()
  await new Promise((resolve) => window.setTimeout(resolve, 0))
  await flushPromises()
}

const jsonResponse = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status })

/** 後から好きな順に解決できる、一覧の応答。 */
function holdSources() {
  const resolvers: ((response: Response) => void)[] = []
  stub.respondSourcesBy(() => new Promise((resolve) => resolvers.push(resolve)))
  return async (index: number, response: Response) => {
    resolvers[index]!(response)
    await settle()
  }
}

const listedIds = (scope: ReturnType<typeof useSourceScope>) => {
  const state = scope.listState.value
  return state.status === 'ready' ? state.sources.map((source) => source.source_id) : null
}

describe('読み込み', () => {
  it('`loadOnce` は 1 回だけ読む', async () => {
    const scope = createScope()
    expect(scope.listState.value.status).toBe('loading')

    scope.loadOnce()
    scope.loadOnce()
    await settle()

    expect(stub.sourceRequests).toBe(1)
    expect(listedIds(scope)).toEqual(['demo-handbook', 'demo-wiki'])
  })

  it('`reload` は、まだ読んでいなければ読まない', async () => {
    const scope = createScope()

    scope.reload()
    await settle()

    expect(stub.sourceRequests).toBe(0)
  })

  it('初めの失敗は error。再試行の間は失敗の表示を残し、成功したら一覧にする', async () => {
    stub.respondSourcesWith({}, 502)
    const scope = createScope()
    scope.loadOnce()
    await settle()
    expect(scope.listState.value).toEqual({
      status: 'error',
      error: { isRetryable: true, note: 'HTTP 502' },
      isRetrying: false,
    })

    const resolve = holdSources()
    void scope.retry()
    expect(scope.listState.value).toMatchObject({ status: 'error', isRetrying: true })
    await resolve(0, jsonResponse(sourcesBody('a')))

    expect(listedIds(scope)).toEqual(['a'])
  })

  it('読み直しの失敗では、前の一覧を残す', async () => {
    const scope = createScope()
    scope.loadOnce()
    await settle()
    stub.respondSourcesWith({}, 502)

    scope.reload()
    await settle()

    expect(stub.sourceRequests).toBe(2)
    expect(listedIds(scope)).toEqual(['demo-handbook', 'demo-wiki'])
  })

  it.each([
    ['成功', jsonResponse(sourcesBody('old'))],
    ['失敗', jsonResponse({}, 502)],
  ])('後から始めた読み込みの後に届いた、前の%sは捨てる', async (_name, stale) => {
    const resolve = holdSources()
    const scope = createScope()
    scope.loadOnce()
    scope.reload()

    await resolve(1, jsonResponse(sourcesBody('new')))
    await resolve(0, stale)

    expect(listedIds(scope)).toEqual(['new'])
  })
})

describe('選択', () => {
  it('一覧にない ID は、読み直しても外さず、取得できているときだけ「一覧にない」とする', async () => {
    const scope = createScope()
    scope.select(['demo-handbook', 'demo-wiki'])
    expect(scope.unlistedIds.value).toEqual([])
    scope.loadOnce()
    await settle()
    stub.respondSourcesWith(sourcesBody('demo-wiki'))

    scope.reload()
    await settle()

    expect(scope.selectedIds.value).toEqual(['demo-handbook', 'demo-wiki'])
    expect(scope.unlistedIds.value).toEqual(['demo-handbook'])
  })
})
