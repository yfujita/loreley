// 会話(やり取りの列)の状態遷移(CFE 5 章)。通信も Vue も知らない。どの遷移も新しい配列を返す。
import type { DoneData, Phase } from '@/chat/api'

import type { FailureKind } from './failure'

export type Exchange = {
  id: number
  question: string
  /** 送ったときの対象のデータソース。絞り込みなしは空 */
  sourceIds: readonly string[]
  /** 届いた文 */
  answer: string
} & (
  | { state: 'generating'; phase: Phase | 'writing' }
  | { state: 'completed'; result: DoneData }
  | { state: 'cancelled' }
  | { state: 'failed'; failure: FailureKind }
)

export type Conversation = readonly Exchange[]

export function startExchange(
  conversation: Conversation,
  id: number,
  question: string,
  sourceIds: readonly string[],
): Conversation {
  return [
    ...conversation,
    { id, question, sourceIds, answer: '', state: 'generating', phase: 'thinking' },
  ]
}

/** 状態が変わっても変わらない項目と、届いた文。 */
function baseOf({ id, question, sourceIds, answer }: Exchange) {
  return { id, question, sourceIds, answer }
}

/** 生成中のやり取り(同時に 1 件)だけを置き換える。 */
function updateGenerating(
  conversation: Conversation,
  update: (exchange: Exchange & { state: 'generating' }) => Exchange,
): Conversation {
  return conversation.map((exchange) =>
    exchange.state === 'generating' ? update(exchange) : exchange,
  )
}

/** 段階が変わったら、それまでの文は回答ではないので捨てる(CA 3.2)。 */
export function applyStatus(conversation: Conversation, phase: Phase): Conversation {
  return updateGenerating(conversation, (exchange) => ({ ...exchange, answer: '', phase }))
}

export function appendDelta(conversation: Conversation, text: string): Conversation {
  return updateGenerating(conversation, (exchange) => ({
    ...exchange,
    answer: exchange.answer + text,
    phase: 'writing',
  }))
}

export function completeExchange(conversation: Conversation, result: DoneData): Conversation {
  return updateGenerating(conversation, (exchange) => ({
    ...baseOf(exchange),
    state: 'completed',
    result,
  }))
}

export function failExchange(conversation: Conversation, failure: FailureKind): Conversation {
  return updateGenerating(conversation, (exchange) => ({
    ...baseOf(exchange),
    state: 'failed',
    failure,
  }))
}

export function cancelExchange(conversation: Conversation): Conversation {
  return updateGenerating(conversation, (exchange) => ({
    ...baseOf(exchange),
    state: 'cancelled',
  }))
}
