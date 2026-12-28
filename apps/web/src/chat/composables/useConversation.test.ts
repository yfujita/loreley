// 送る範囲は、送信の時点の選択で固定する(CF 3.5.2)。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import { useChatFetchStub } from '../../../tests/support/chat/fetchStub'
import { useConversation } from './useConversation'

const stub = useChatFetchStub()

function createConversation(sourceIds: () => readonly string[]) {
  return useConversation({
    destination: () => ({ llmHost: 'llm.example.com', llmModel: 'demo-model' }),
    sourceIds,
    reloadStatus: async () => ({ outcome: 'enabled', isDestinationChanged: false }),
    markDisabled: () => {},
    onDestinationChanged: () => {},
    onSettled: () => {},
  })
}

describe('データソースの範囲', () => {
  it('送った後に選択が変わっても、要求とやり取りの範囲は変わらない', async () => {
    const selected = ['a', 'b']
    const conversation = createConversation(() => selected)

    void conversation.send('q')
    selected.push('c')
    await flushPromises()

    expect(stub.lastAnswer().body.source_ids).toEqual(['a', 'b'])
    conversation.cancel()
    expect(conversation.exchanges.value[0]!.sourceIds).toEqual(['a', 'b'])
  })

  it('選択がなければ、`source_ids` の項目を送らない', async () => {
    const conversation = createConversation(() => [])

    void conversation.send('q')
    await flushPromises()

    expect(Object.keys(stub.lastAnswer().body)).not.toContain('source_ids')
    expect(conversation.exchanges.value[0]!.sourceIds).toEqual([])
    conversation.cancel()
  })
})
