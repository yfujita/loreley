// CEP-01 の送信と、逐次配信の受信(CFE 4.2)。自動では再送しない(LLM の費用が重複するため)。
import { createParser } from 'eventsource-parser'

import { readErrorBody } from '@/shared/api/apiError'
import { leaveOnAuthError } from '@/shared/api/authRedirect'
import { normalizeFetchError } from '@/shared/api/normalizeFetchError'

import { parseChatEvent, type AnswerRequest, type DoneData, type Phase } from './events'

const ANSWERS_PATH = '/api/chat/v1/answers'
/** 応答のヘッダーを待つ上限と、バイトが届かない時間の上限(chat は無通信でも 15 秒ごとに `: ping` を送る)。 */
export const IDLE_TIMEOUT_MS = 60_000

export type StreamResult =
  | { type: 'done'; data: DoneData }
  | { type: 'error'; code: string }
  /** 応答が 200 以外。`code` は、本文が A 5.2 の JSON のときだけ */
  | { type: 'rejected'; status: number; code: string | null }
  /** 応答が始まる前の通信の失敗・時間切れと、契約と違う応答 */
  | { type: 'server' }
  /** 応答が始まった後に、終端のイベントなしに終わった */
  | { type: 'disconnected' }
  /** 呼び出し側が `signal` で中止した */
  | { type: 'aborted' }

type StreamHandlers = {
  signal: AbortSignal
  onStatus: (phase: Phase) => void
  onDelta: (text: string) => void
}

export async function streamAnswer(
  request: AnswerRequest,
  { signal, onStatus, onDelta }: StreamHandlers,
): Promise<StreamResult> {
  // 呼び出し側の中止と、無通信の時間切れの両方で、通信を閉じる。
  const connection = new AbortController()
  const closeConnection = () => connection.abort()
  if (signal.aborted) return { type: 'aborted' }
  signal.addEventListener('abort', closeConnection, { once: true })

  let idleTimer = 0
  const restartIdleTimer = () => {
    window.clearTimeout(idleTimer)
    idleTimer = window.setTimeout(closeConnection, IDLE_TIMEOUT_MS)
  }

  try {
    restartIdleTimer()
    let response: Response
    try {
      response = await fetch(ANSWERS_PATH, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify(request),
        signal: connection.signal,
      })
    } catch {
      return { type: signal.aborted ? 'aborted' : 'server' }
    }
    restartIdleTimer()

    if (response.status !== 200) {
      const rejection = await readRejectionBody(response)
      // 認証の失敗は、失敗の表示を出さずにログイン画面などへ移る。
      await leaveOnAuthError(normalizeFetchError(rejection, response))
      const code = readErrorBody(rejection)?.code ?? null
      return signal.aborted
        ? { type: 'aborted' }
        : { type: 'rejected', status: response.status, code }
    }
    const isEventStream = response.headers.get('content-type')?.startsWith('text/event-stream')
    if (!isEventStream || response.body === null) return { type: 'server' }

    const result = await readEvents(response.body, connection.signal, {
      onBytes: restartIdleTimer,
      onStatus,
      onDelta,
    })
    return signal.aborted ? { type: 'aborted' } : result
  } finally {
    window.clearTimeout(idleTimer)
    signal.removeEventListener('abort', closeConnection)
    // 終端のイベントの後も、接続が開いたままにならないようにする。
    connection.abort()
  }
}

async function readRejectionBody(response: Response): Promise<unknown> {
  try {
    return await response.json()
  } catch {
    // Nginx の HTML(413・502・504)など。
    return null
  }
}

async function readEvents(
  body: ReadableStream<Uint8Array>,
  signal: AbortSignal,
  handlers: {
    onBytes: () => void
    onStatus: (phase: Phase) => void
    onDelta: (text: string) => void
  },
): Promise<StreamResult> {
  // 終端のイベントか形の違うイベントを受け取ったら確定し、その後のイベントと通信の失敗では変えない。
  let settled: StreamResult | null = null
  const parser = createParser({
    onEvent: ({ event = 'message', data }) => {
      if (settled !== null) return
      const chatEvent = parseChatEvent(event, data)
      if (chatEvent === 'ignored') return
      if (chatEvent === 'invalid') settled = { type: 'server' }
      else if (chatEvent.type === 'status') handlers.onStatus(chatEvent.phase)
      else if (chatEvent.type === 'delta') handlers.onDelta(chatEvent.text)
      else settled = chatEvent
    },
  })

  const reader = body.getReader()
  // `stream: true` で、チャンクの境目で分かれた UTF-8 の文字を次のチャンクとつなぐ。
  const decoder = new TextDecoder()
  const cancelReader = () => void reader.cancel().catch(() => {})
  signal.addEventListener('abort', cancelReader, { once: true })
  try {
    while (settled === null && !signal.aborted) {
      const { done, value } = await reader.read()
      if (done) break
      handlers.onBytes()
      parser.feed(decoder.decode(value, { stream: true }))
    }
  } catch {
    // 読み取りの失敗は、下の途中切断として扱う。
  } finally {
    signal.removeEventListener('abort', cancelReader)
    cancelReader()
  }
  return settled ?? { type: 'disconnected' }
}
