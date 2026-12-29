// 送る範囲は、送信の時点の選択で固定する(CF 3.5.2)。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'

import { answered, deltaFrame, doneFrame } from '../../../tests/support/chat/events'
import { useChatFetchStub } from '../../../tests/support/chat/fetchStub'
import { useConversation } from './useConversation'

const stub = useChatFetchStub()

function createConversation(
  sourceIds: () => readonly string[],
  confirmUser: () => Promise<boolean> = async () => true,
) {
  return useConversation({
    destination: () => ({ llmHost: 'llm.example.com', llmModel: 'demo-model' }),
    sourceIds,
    reloadStatus: async () => ({ outcome: 'enabled', isDestinationChanged: false }),
    confirmUser,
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

describe('送信直前の利用者の確認', () => {
  /** 回答まで終えた会話(次の送信は履歴を含む)を作る。`confirmUser` は 2 回目の送信から使う。 */
  async function createAnsweredConversation(confirmUser: () => Promise<boolean>) {
    const conversation = createConversation(
      () => [],
      vi.fn(confirmUser).mockResolvedValueOnce(true),
    )
    void conversation.send('前の質問')
    await flushPromises()
    stub.lastAnswer().send(deltaFrame('回答です。') + doneFrame(answered()))
    await flushPromises()
    return conversation
  }

  it('履歴がなくても確かめ、利用者が替わっていたら送らない', async () => {
    const confirmUser = vi.fn(async () => false)
    const conversation = createConversation(() => [], confirmUser)

    void conversation.send('q')
    await flushPromises()

    expect(confirmUser).toHaveBeenCalledOnce()
    expect(stub.answers).toHaveLength(0)
  })

  it('利用者が替わっていたら、履歴を送らない', async () => {
    const conversation = await createAnsweredConversation(async () => false)

    void conversation.send('次の質問')
    await flushPromises()

    expect(stub.answers).toHaveLength(1)
  })

  it('利用者を確かめられなければ、送らずに失敗にする', async () => {
    const conversation = await createAnsweredConversation(async () => {
      throw new Error('unavailable')
    })

    await conversation.send('次の質問')

    expect(stub.answers).toHaveLength(1)
    expect(conversation.exchanges.value.at(-1)).toMatchObject({
      state: 'failed',
      failure: 'server',
    })
  })

  it('確かめる間に中止したら、送らない', async () => {
    let allow: (isSameUser: boolean) => void = () => {}
    const conversation = await createAnsweredConversation(
      () => new Promise<boolean>((resolve) => (allow = resolve)),
    )

    void conversation.send('次の質問')
    conversation.cancel()
    allow(true)
    await flushPromises()

    expect(stub.answers).toHaveLength(1)
  })
})
