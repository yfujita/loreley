import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import {
  answered,
  deltaFrame,
  doneFrame,
  errorFrame,
  sseFrame,
  statusFrame,
} from '../../../tests/support/chat/events'
import { useChatFetchStub } from '../../../tests/support/chat/fetchStub'
import { authFailuresAt } from '../../../tests/support/shared/authFailures'
import { leavePage } from '@/shared/lib/pageNavigation'

import { IDLE_TIMEOUT_MS, streamAnswer } from './answerStream'

const stub = useChatFetchStub()

const REQUEST = {
  question: '手当はいくらですか?',
  history: [],
  llm_host: 'llm.example.com',
  llm_model: 'demo-model',
}

function start() {
  const controller = new AbortController()
  const received: string[] = []
  const result = streamAnswer(REQUEST, {
    signal: controller.signal,
    onStatus: (phase) => received.push(`status:${phase}`),
    onDelta: (text) => received.push(`delta:${text}`),
  })
  return { controller, received, result, answer: stub.lastAnswer() }
}

const flush = () => new Promise((resolve) => window.setTimeout(resolve, 0))

describe('streamAnswer: 受信', () => {
  const STREAM = [
    ': ping\n\n',
    statusFrame('searching'),
    sseFrame('unknown', { anything: true }),
    statusFrame('thinking'),
    deltaFrame('在宅勤務の'),
    deltaFrame('手当'),
    doneFrame(answered()),
  ].join('')

  it.each([
    ['LF', STREAM],
    ['CRLF', STREAM.replaceAll('\n', '\r\n')],
  ])('%s の配信を 1 バイトずつ(日本語の途中を含む)受けても読める', async (_name, stream) => {
    const { answer, received, result } = start()
    for (const byte of new TextEncoder().encode(stream)) answer.send(new Uint8Array([byte]))

    await expect(result).resolves.toEqual({ type: 'done', data: answered() })
    expect(received).toEqual([
      'status:searching',
      'status:thinking',
      'delta:在宅勤務の',
      'delta:手当',
    ])
  })

  it('要求を JSON で送り、完了したら接続を閉じる', async () => {
    const { answer, result } = start()
    answer.send(doneFrame(answered()))
    await result

    expect(answer.body).toEqual(REQUEST)
    expect(answer.signal.aborted).toBe(true)
  })

  it('error イベントは code を返す', async () => {
    const { answer, result } = start()
    answer.send(errorFrame('search_failed'))

    await expect(result).resolves.toEqual({ type: 'error', code: 'search_failed' })
  })

  it('終端のイベントの後の通信の失敗と、後続のイベントでは結果を変えない', async () => {
    const { answer, received, result } = start()
    answer.send(doneFrame(answered()) + deltaFrame('後'))
    // 同じ tick で壊すと、読まれる前のデータが捨てられる。
    await flush()
    answer.breakStream()

    await expect(result).resolves.toMatchObject({ type: 'done' })
    expect(received).toEqual([])
  })

  it.each([
    ['done の項目が足りない', sseFrame('done', { outcome: 'answered' })],
    ['done の outcome が知らない値', sseFrame('done', { ...answered(), outcome: 'other' })],
    ['出典の番号が文字列', sseFrame('done', { ...answered(), citations: [{ number: '1' }] })],
    ['status の phase が知らない値', sseFrame('status', { phase: 'other' })],
    ['delta の text がない', sseFrame('delta', {})],
    ['error の code がない', sseFrame('error', { error: {} })],
    ['data が JSON でない', 'event: delta\ndata: {\n\n'],
  ])('形が違う(%s)は server にして読むのをやめる', async (_name, frame) => {
    const { answer, result } = start()
    answer.send(frame)

    await expect(result).resolves.toEqual({ type: 'server' })
    expect(answer.signal.aborted).toBe(true)
  })

  it.each([
    ['終端のイベントがないまま終わる', 'close'],
    ['読み取りが失敗する', 'breakStream'],
  ] as const)('%s と disconnected', async (_name, end) => {
    const { answer, result } = start()
    answer.send(deltaFrame('途中'))
    await flush()
    answer[end]()

    await expect(result).resolves.toEqual({ type: 'disconnected' })
  })
})

describe('streamAnswer: 開始前の失敗', () => {
  it('JSON のエラーは status と code を返す', async () => {
    const { answer, result } = start()
    answer.reject(409, 'llm_destination_changed')

    await expect(result).resolves.toEqual({
      type: 'rejected',
      status: 409,
      code: 'llm_destination_changed',
    })
  })

  it('HTML のエラーは status だけを返す', async () => {
    const { answer, result } = start()
    answer.respond(new Response('<html></html>', { status: 413 }))

    await expect(result).resolves.toEqual({ type: 'rejected', status: 413, code: null })
  })

  it('200 でも逐次配信でなければ server', async () => {
    const { answer, result } = start()
    answer.respond(new Response('{}', { headers: { 'content-type': 'application/json' } }))

    await expect(result).resolves.toEqual({ type: 'server' })
  })

  it('接続できなければ server', async () => {
    const { answer, result } = start()
    answer.failToConnect()

    await expect(result).resolves.toEqual({ type: 'server' })
  })
})

describe('streamAnswer: 認証の失敗', () => {
  it.each(authFailuresAt('/chat/'))('$status $code は、結果を返さずに移る', async (failure) => {
    window.history.replaceState(null, '', '/chat/')
    const { answer } = start()
    answer.reject(failure.status, failure.code)

    await vi.waitFor(() => expect(leavePage).toHaveBeenCalledExactlyOnceWith(failure.url))
  })
})

describe('streamAnswer: 時間切れと中止', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })
  afterEach(() => {
    vi.useRealTimers()
  })

  it('応答のヘッダーが 60 秒届かなければ server', async () => {
    const { result } = start()
    await vi.advanceTimersByTimeAsync(IDLE_TIMEOUT_MS)

    await expect(result).resolves.toEqual({ type: 'server' })
  })

  it('配信中に 60 秒 1 バイトも届かなければ disconnected。コメント行でも数え直す', async () => {
    const { answer, result } = start()
    answer.open()
    await vi.advanceTimersByTimeAsync(IDLE_TIMEOUT_MS - 1)
    answer.send(': ping\n\n')
    await vi.advanceTimersByTimeAsync(IDLE_TIMEOUT_MS - 1)
    expect(answer.signal.aborted).toBe(false)

    await vi.advanceTimersByTimeAsync(1)

    await expect(result).resolves.toEqual({ type: 'disconnected' })
    expect(answer.signal.aborted).toBe(true)
  })

  it.each([
    ['応答の前', false],
    ['配信中', true],
  ])('%sに中止すると aborted で、接続を閉じる', async (_name, isStreaming) => {
    const { controller, answer, result } = start()
    if (isStreaming) answer.send(deltaFrame('途中'))
    await vi.advanceTimersByTimeAsync(0)

    controller.abort()

    await expect(result).resolves.toEqual({ type: 'aborted' })
    expect(answer.signal.aborted).toBe(true)
  })
})
