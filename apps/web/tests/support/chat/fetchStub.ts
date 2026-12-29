// Vitest 用: `fetch` を差し替え、Chat API の 2 本と、データソースの一覧(SEP-03)を代役にする。回答の配信は、テストが好きな時点で
// 送る・終える。差し替えの後始末は vite.config.ts の `unstubGlobals` が行う。
import { beforeEach, vi } from 'vitest'

import type { AnswerRequest } from '@/chat/api'

import { answerCurrentUser } from '../shared/authFetchStub'
import { chatStatusBody, defaultSourcesBody } from './events'

const encoder = new TextEncoder()

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json' },
  })
}

/** CEP-01 の要求 1 件。応答の配信をテストが進める。 */
export type PendingAnswer = {
  body: AnswerRequest
  signal: AbortSignal
  /** 200 の逐次配信を始める(`send` が呼ぶので、通常は不要) */
  open: () => void
  send: (chunk: string | Uint8Array) => void
  close: () => void
  breakStream: () => void
  /** 配信を始める前の応答(4xx・5xx など)を返す */
  respond: (response: Response) => void
  reject: (status: number, code: string) => void
  failToConnect: () => void
}

function createPendingAnswer(body: AnswerRequest, signal: AbortSignal) {
  let settle: (response: Response) => void = () => {}
  let fail: (error: unknown) => void = () => {}
  const response = new Promise<Response>((resolve, reject) => {
    settle = resolve
    fail = reject
  })
  signal.addEventListener('abort', () => fail(new DOMException('aborted', 'AbortError')))

  let controller: ReadableStreamDefaultController<Uint8Array> | null = null
  function open(): ReadableStreamDefaultController<Uint8Array> {
    if (controller !== null) return controller
    const stream = new ReadableStream<Uint8Array>({
      start: (streamController) => {
        controller = streamController
      },
    })
    settle(new Response(stream, { headers: { 'content-type': 'text/event-stream' } }))
    return controller!
  }

  const answer: PendingAnswer = {
    body,
    signal,
    open: () => void open(),
    send: (chunk) => {
      const streamController = open()
      // 呼び出し側が読むのをやめた後の送信は、実際の接続と同じく捨てる。
      try {
        streamController.enqueue(typeof chunk === 'string' ? encoder.encode(chunk) : chunk)
      } catch {
        return
      }
    },
    close: () => open().close(),
    breakStream: () => open().error(new TypeError('network error')),
    respond: (next) => settle(next),
    reject: (status, code) =>
      settle(jsonResponse({ error: { code, message: code, retryable: false } }, status)),
    failToConnect: () => fail(new TypeError('Failed to fetch')),
  }
  return { answer, response }
}

export function useChatFetchStub() {
  const answers: PendingAnswer[] = []
  let statusRequests = 0
  let respondStatus: () => Response | Promise<Response> = () => jsonResponse(chatStatusBody())
  let sourceRequests = 0
  let respondSources: () => Response | Promise<Response> = () => jsonResponse(defaultSourcesBody())

  beforeEach(() => {
    answers.length = 0
    statusRequests = 0
    respondStatus = () => jsonResponse(chatStatusBody())
    sourceRequests = 0
    respondSources = () => jsonResponse(defaultSourcesBody())
    vi.stubGlobal('fetch', async (input: RequestInfo | URL, init?: RequestInit) => {
      // 利用者メニューの `me`。回答の要求に混ぜない。
      const me = answerCurrentUser(input)
      if (me !== null) return me
      const url = input instanceof Request ? input.url : String(input)
      if (url.endsWith('/status')) {
        statusRequests++
        return respondStatus()
      }
      if (url.endsWith('/sources')) {
        sourceRequests++
        return respondSources()
      }
      const { answer, response } = createPendingAnswer(
        JSON.parse(String(init?.body)) as AnswerRequest,
        init!.signal!,
      )
      answers.push(answer)
      return response
    })
  })

  return {
    answers,
    get statusRequests() {
      return statusRequests
    },
    get sourceRequests() {
      return sourceRequests
    },
    respondSourcesWith(body: unknown, status = 200): void {
      respondSources = () => jsonResponse(body, status)
    },
    respondSourcesBy(next: () => Response | Promise<Response>): void {
      respondSources = next
    },
    /** 最後の CEP-01 の要求。 */
    lastAnswer(): PendingAnswer {
      const answer = answers.at(-1)
      if (answer === undefined) throw new Error('no answer request')
      return answer
    },
    respondStatusWith(body: unknown, status = 200): void {
      respondStatus = () => jsonResponse(body, status)
    },
    respondStatusBy(next: () => Response | Promise<Response>): void {
      respondStatus = next
    },
  }
}
