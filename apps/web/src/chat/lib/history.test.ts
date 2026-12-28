import { describe, expect, it } from 'vitest'

import { answered, citation } from '../../../tests/support/chat/events'
import {
  appendDelta,
  cancelExchange,
  completeExchange,
  failExchange,
  startExchange,
  type Conversation,
} from './conversation'
import { toHistory } from './history'

function ask(conversation: Conversation, question: string, answer: string): Conversation {
  const id = conversation.length + 1
  return appendDelta(startExchange(conversation, id, question, []), answer)
}

describe('toHistory', () => {
  it('完了したやり取りの全件を、印を残した回答と出典の ID・タイトルにする', () => {
    let conversation: Conversation = []
    conversation = completeExchange(ask(conversation, 'q1', 'a1[出典1]'), answered())
    conversation = cancelExchange(ask(conversation, 'q2', '途中'))
    conversation = failExchange(ask(conversation, 'q3', '途中'), 'server')
    conversation = completeExchange(
      startExchange(conversation, 4, 'q4', []),
      answered({ outcome: 'not_found', citations: [] }),
    )
    conversation = ask(conversation, 'q5', '生成中')

    expect(toHistory(conversation)).toEqual([
      {
        question: 'q1',
        answer: 'a1[出典1]',
        citations: [{ document_id: citation().document_id, title: citation().title }],
      },
      { question: 'q4', answer: '', citations: [] },
    ])
  })
})
