// Playwright 用の Chat API のモック。`page.route` は応答を一度に返すので、生成の途中の状態を扱う
// テストは streamingFetch.ts を使う。
import type { Page } from '@playwright/test'

import type { AnswerRequest } from '@/chat/api'

import { chatStatusBody, defaultSourcesBody } from './events'

type Mocked = { status?: number; body: unknown } | { status?: number; events: string } | 'hang'

export type ChatApiTable = {
  /** CEP-02。指定しなければ「有効」を返す */
  status?: Mocked
  /** CEP-01。要求ごとに、順に使う(最後のものは使い続ける) */
  answers?: Mocked[]
  /** SEP-03(データソースの一覧)。指定しなければ 2 件を返す */
  sources?: Mocked
}

export async function mockChatApi(page: Page, table: ChatApiTable = {}) {
  let status: Mocked = table.status ?? { body: chatStatusBody() }
  const answers = [...(table.answers ?? [])]
  const answerRequests: AnswerRequest[] = []
  let statusRequests = 0
  let sources: Mocked = table.sources ?? { body: defaultSourcesBody() }
  let sourceRequests = 0

  await page.route(
    (url) => url.pathname === '/api/search/v1/sources',
    (route) => {
      sourceRequests++
      if (sources === 'hang') return
      if ('events' in sources) return route.fallback()
      return route.fulfill({ status: sources.status ?? 200, json: sources.body })
    },
  )
  await page.route(
    (url) => url.pathname === '/api/chat/v1/status',
    (route) => {
      statusRequests++
      if (status === 'hang') return
      if ('events' in status) return route.fallback()
      return route.fulfill({ status: status.status ?? 200, json: status.body })
    },
  )
  await page.route(
    (url) => url.pathname === '/api/chat/v1/answers',
    (route) => {
      answerRequests.push(route.request().postDataJSON() as AnswerRequest)
      const mocked = answers.length > 1 ? answers.shift() : answers[0]
      if (mocked === undefined) return route.fallback()
      if (mocked === 'hang') return
      if ('body' in mocked) {
        return route.fulfill({ status: mocked.status ?? 200, json: mocked.body })
      }
      return route.fulfill({ contentType: 'text/event-stream', body: mocked.events })
    },
  )

  return {
    answerRequests,
    get statusRequests() {
      return statusRequests
    },
    setStatus(next: Mocked): void {
      status = next
    },
    get sourceRequests() {
      return sourceRequests
    },
    setSources(next: Mocked): void {
      sources = next
    },
  }
}
