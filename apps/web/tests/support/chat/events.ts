// Chat API の応答(CA 3 章)のサンプル。Vitest と E2E で共有する。
import type { Citation, DoneData, Phase } from '@/chat/api'

/** SSE の 1 イベント。 */
export function sseFrame(event: string, data: unknown): string {
  return `event: ${event}\ndata: ${JSON.stringify(data)}\n\n`
}

export const statusFrame = (phase: Phase) => sseFrame('status', { phase })
export const deltaFrame = (text: string) => sseFrame('delta', { text })
export const doneFrame = (done: DoneData) => sseFrame('done', done)
export const errorFrame = (code: string) =>
  sseFrame('error', { error: { code, message: 'stub message', retryable: true } })

export function citation(overrides: Partial<Citation> = {}): Citation {
  return {
    number: 1,
    document_id: 'a'.repeat(64),
    source_id: 'demo-wiki',
    title: '在宅勤務規程(見本)',
    url: 'https://wiki.example.com/pages/remote',
    path: null,
    ...overrides,
  }
}

export function answered(overrides: Partial<DoneData> = {}): DoneData {
  return {
    outcome: 'answered',
    incomplete: false,
    queries: ['在宅勤務 手当'],
    citations: [citation()],
    ...overrides,
  }
}

export const chatStatusBody = (llmHost = 'llm.example.com', llmModel = 'demo-model') => ({
  enabled: true,
  llm_host: llmHost,
  llm_model: llmModel,
})

export const disabledStatusBody = { enabled: false, llm_host: null, llm_model: null }

/** SEP-03 `GET /api/search/v1/sources` のうち、Chat View が使う項目。 */
export const sourcesBody = (...sourceIds: string[]) => ({
  items: sourceIds.map((source_id) => ({
    source_id,
    status: 'active',
    description: null,
    document_count: 1,
  })),
})

export const defaultSourcesBody = () => sourcesBody('demo-handbook', 'demo-wiki')
