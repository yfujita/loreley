// 次の質問に添える会話(CA 2 章)。
import type { HistoryTurn } from '@/chat/api'

import type { Conversation } from './conversation'

/** 完了したやり取りの全件。中止・失敗した分は、途中の文が次の回答の前提にならないように含めない(CF 3.3)。 */
export function toHistory(conversation: Conversation): HistoryTurn[] {
  return conversation.flatMap((exchange) => {
    if (exchange.state !== 'completed') return []
    const { outcome, citations } = exchange.result
    return [
      {
        question: exchange.question,
        // 印と Markdown の記号は加工せずに送る(印は Chat API が除く)。
        answer: outcome === 'not_found' ? '' : exchange.answer,
        citations: citations.map(({ document_id, title }) => ({ document_id, title })),
      },
    ]
  })
}
