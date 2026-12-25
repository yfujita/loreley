// 回答の配信を少しずつ進めるために、ページの `fetch` を CEP-01 の分だけ差し替える。
// `page.route` は応答を一度に返すので、生成の途中の状態を作れない。
import type { Page } from '@playwright/test'

import type { AnswerRequest } from '@/chat/api'

type StreamControl = {
  body: AnswerRequest
  isAborted: boolean
  send: (chunk: string) => void
  close: () => void
}

declare global {
  interface Window {
    chatStreams: StreamControl[]
  }
}

/** `page.goto` の前に呼ぶ。 */
export async function useStreamingAnswers(page: Page) {
  await page.addInitScript(() => {
    const originalFetch = window.fetch.bind(window)
    window.chatStreams = []
    window.fetch = (input, init) => {
      if (input !== '/api/chat/v1/answers') return originalFetch(input, init)
      const encoder = new TextEncoder()
      let controller: ReadableStreamDefaultController<Uint8Array>
      const stream = new ReadableStream<Uint8Array>({
        start: (streamController) => {
          controller = streamController
        },
      })
      const control: StreamControl = {
        body: JSON.parse(String(init?.body)),
        isAborted: false,
        send: (chunk) => controller.enqueue(encoder.encode(chunk)),
        close: () => controller.close(),
      }
      init?.signal?.addEventListener('abort', () => (control.isAborted = true))
      window.chatStreams.push(control)
      return Promise.resolve(
        new Response(stream, { headers: { 'content-type': 'text/event-stream' } }),
      )
    }
  })

  return {
    /** `index` 番目(0 始まり)の要求に配信する。 */
    async send(index: number, chunk: string): Promise<void> {
      await page.waitForFunction((i) => window.chatStreams.length > i, index)
      await page.evaluate(([i, data]) => window.chatStreams[i]!.send(data), [index, chunk] as const)
    },
    isAborted: (index: number) => page.evaluate((i) => window.chatStreams[i]!.isAborted, index),
    requestBody: (index: number) => page.evaluate((i) => window.chatStreams[i]!.body, index),
  }
}
