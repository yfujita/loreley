// CEP-01 の要求と、応答のイベントの型と形の検査(CA 2・3 章)。応答が SSE なので OpenAPI から生成できず、手で書く(CFE 4.1)。
import { readErrorBody } from '@/shared/api/apiError'
import { findShapeProblem, type ResponseShape } from '@/shared/api/responseShape'

export type Phase = 'thinking' | 'searching' | 'reading'

export type Outcome = 'answered' | 'no_citation' | 'not_found'

export type Citation = {
  number: number
  document_id: string
  source_id: string
  title: string
  url: string | null
  path: string | null
}

export type DoneData = {
  outcome: Outcome
  incomplete: boolean
  queries: string[]
  citations: Citation[]
}

export type HistoryTurn = {
  question: string
  answer: string
  citations: Pick<Citation, 'document_id' | 'title'>[]
}

export type AnswerRequest = {
  question: string
  history: HistoryTurn[]
  llm_host: string
  llm_model: string
  /** 絞り込まないときは、項目ごと送らない(空の配列は 400 になる) */
  source_ids?: string[]
}

export type ChatEvent =
  | { type: 'status'; phase: Phase }
  | { type: 'delta'; text: string }
  | { type: 'done'; data: DoneData }
  | { type: 'error'; code: string }

const PHASES: ReadonlySet<unknown> = new Set<Phase>(['thinking', 'searching', 'reading'])
const OUTCOMES: ReadonlySet<unknown> = new Set<Outcome>(['answered', 'no_citation', 'not_found'])

const DONE_SHAPE: ResponseShape = {
  fields: { outcome: 'string', incomplete: 'boolean', queries: 'string[]', citations: 'array' },
  elements: {
    citations: {
      number: 'number',
      document_id: 'string',
      source_id: 'string',
      title: 'string',
      url: 'string|null',
      path: 'string|null',
    },
  },
}

const EVENT_PARSERS: Record<ChatEvent['type'], (data: unknown) => ChatEvent | null> = {
  status: (data) => {
    if (findShapeProblem({ fields: { phase: 'string' } }, data) !== null) return null
    const { phase } = data as { phase: string }
    return PHASES.has(phase) ? { type: 'status', phase: phase as Phase } : null
  },
  delta: (data) => {
    if (findShapeProblem({ fields: { text: 'string' } }, data) !== null) return null
    return { type: 'delta', text: (data as { text: string }).text }
  },
  done: (data) => {
    if (findShapeProblem(DONE_SHAPE, data) !== null) return null
    const done = data as DoneData
    return OUTCOMES.has(done.outcome) ? { type: 'done', data: done } : null
  },
  error: (data) => {
    const body = readErrorBody(data)
    return body === null ? null : { type: 'error', code: body.code }
  },
}

function isKnownEventName(name: string): name is ChatEvent['type'] {
  return Object.hasOwn(EVENT_PARSERS, name)
}

/**
 * SSE の 1 イベントを読む。知らない種類は `'ignored'`(CA 3.2)、知っている種類で形が違えば `'invalid'`。
 */
export function parseChatEvent(name: string, data: string): ChatEvent | 'ignored' | 'invalid' {
  if (!isKnownEventName(name)) return 'ignored'

  let value: unknown
  try {
    value = JSON.parse(data)
  } catch {
    return 'invalid'
  }
  return EVENT_PARSERS[name](value) ?? 'invalid'
}
