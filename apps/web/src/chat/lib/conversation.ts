// 会話(やり取りの列)の状態遷移(CFE 5 章)。通信も Vue も知らない。どの遷移も新しい配列を返す。
import type { DoneData, Phase } from '@/chat/api'

import type { FailureKind } from './failure'

export type Exchange = {
  id: number
  question: string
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
): Conversation {
  return [...conversation, { id, question, answer: '', state: 'generating', phase: 'thinking' }]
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
  return updateGenerating(conversation, ({ id, question, answer }) => ({
    id,
    question,
    answer,
    state: 'completed',
    result,
  }))
}

export function failExchange(conversation: Conversation, failure: FailureKind): Conversation {
  return updateGenerating(conversation, ({ id, question, answer }) => ({
    id,
    question,
    answer,
    state: 'failed',
    failure,
  }))
}

export function cancelExchange(conversation: Conversation): Conversation {
  return updateGenerating(conversation, ({ id, question, answer }) => ({
    id,
    question,
    answer,
    state: 'cancelled',
  }))
}
