// Chat View の状態遷移を、画面を通して確かめる(CF 3・4 章)。Chat API は fetch の代役。
import { flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'

import { setupVuetify } from '@/chat/app/setupVuetify'
import faceChatThinkUrl from '@/shared/assets/mascot/mascot-face-chat-think.jpg'
import faceSmileUrl from '@/shared/assets/mascot/mascot-face-smile.jpg'
import faceSurprisedUrl from '@/shared/assets/mascot/mascot-face-surprised.jpg'

import {
  answered,
  chatStatusBody,
  deltaFrame,
  disabledStatusBody,
  doneFrame,
  errorFrame,
  statusFrame,
} from '../../../tests/support/chat/events'
import { useChatFetchStub } from '../../../tests/support/chat/fetchStub'
import ChatPage from './ChatPage.vue'

const stub = useChatFetchStub()

async function settle(): Promise<void> {
  await flushPromises()
  await new Promise((resolve) => window.setTimeout(resolve, 0))
  await flushPromises()
}

async function openPage(): Promise<VueWrapper> {
  const wrapper = mount(ChatPage, {
    attachTo: document.body,
    global: { plugins: [setupVuetify()] },
  })
  await settle()
  return wrapper
}

const input = (page: VueWrapper) => page.get('textarea#chat-question')
const inputValue = (page: VueWrapper) => (input(page).element as HTMLTextAreaElement).value
const button = (page: VueWrapper, name: string) => {
  const found = page.findAll('button, a').find((element) => element.text() === name)
  if (found === undefined) throw new Error(`no button ${name}`)
  return found
}
const announcement = (page: VueWrapper) => page.get('[role="status"]').text()
const exchanges = (page: VueWrapper) => page.findAll('article')

async function ask(page: VueWrapper, question: string): Promise<void> {
  await input(page).setValue(question)
  await input(page).trigger('keydown', { key: 'Enter' })
  await settle()
}

async function reply(...frames: string[]): Promise<void> {
  stub.lastAnswer().send(frames.join(''))
  await settle()
}

async function completeOne(page: VueWrapper, question = '手当はいくらですか?'): Promise<void> {
  await ask(page, question)
  await reply(deltaFrame('5,000 円です[出典1][出典9]。'), doneFrame(answered()))
}

describe('画面の状態', () => {
  it('利用可: 送り先の説明と入力欄を出し、空白だけでは送らない', async () => {
    const page = await openPage()

    expect(page.get('#chat-disclosure').text()).toContain('llm.example.com(モデル demo-model)')
    expect(page.get('h1').text()).toBe('社内文書に、出典つきで答えます')
    await ask(page, '  　 ')
    expect(stub.answers).toHaveLength(0)
    expect(button(page, '送信').attributes('aria-disabled')).toBe('true')
  })

  it('無効: 案内だけを出し、入力欄と説明を出さない', async () => {
    stub.respondStatusWith(disabledStatusBody)
    const page = await openPage()

    expect(page.text()).toContain('チャットは無効になっています')
    expect(page.find('textarea').exists()).toBe(false)
    expect(page.find('#chat-disclosure').exists()).toBe(false)
  })

  it('利用不可: 再試行で利用可になる', async () => {
    stub.respondStatusWith({}, 502)
    const page = await openPage()
    expect(page.get('[role="alert"]').text()).toContain('チャットに接続できません')

    stub.respondStatusWith(chatStatusBody())
    await button(page, '再試行').trigger('click')
    await settle()

    expect(page.find('textarea').exists()).toBe(true)
  })
})

describe('質問と回答', () => {
  it('段階を示し、status で途中の文を捨て、完了で出典と印を出す', async () => {
    const page = await openPage()
    await ask(page, '手当はいくらですか?')

    expect(stub.lastAnswer().body).toEqual({
      question: '手当はいくらですか?',
      history: [],
      llm_host: 'llm.example.com',
      llm_model: 'demo-model',
    })
    expect(page.text()).toContain('考えています')
    expect(announcement(page)).toBe('回答を作成しています')
    expect(inputValue(page)).toBe('')

    await reply(deltaFrame('調べます'))
    expect(page.text()).toContain('回答を書いています')
    await vi.waitFor(() => expect(page.text()).toContain('調べます'))

    await reply(statusFrame('searching'))
    expect(page.text()).toContain('検索しています')
    expect(page.text()).not.toContain('調べます')

    await reply(statusFrame('reading'))
    expect(page.text()).toContain('文書を読んでいます')

    await reply(statusFrame('thinking'), deltaFrame('5,000 円です[出典1][出典9]。'))
    await vi.waitFor(() => expect(page.text()).toContain('5,000 円です。'))
    expect(page.find('button[aria-label^="出典"]').exists()).toBe(false)

    await reply(doneFrame(answered()))
    expect(page.text()).not.toContain('回答を書いています')
    expect(page.get('button[aria-label="出典1: 在宅勤務規程(見本)"]').text()).toBe('1')
    expect(page.text()).not.toContain('[出典')
    const link = page.get('li[data-number="1"] a')
    expect(link.attributes()).toMatchObject({
      href: 'https://wiki.example.com/pages/remote',
      target: '_blank',
      rel: 'noopener noreferrer',
    })
    expect(announcement(page)).toBe('回答が完了しました。出典 1 件')

    await page.get('button[aria-label^="出典1"]').trigger('click')
    expect(document.activeElement).toBe(page.get('li[data-number="1"]').element)
  })

  it('追加質問は完了したやり取りの全件を送り、「新しい会話」で空にする', async () => {
    const page = await openPage()
    await completeOne(page, 'q1')
    await completeOne(page, 'q2')
    await ask(page, 'q3')
    expect(stub.lastAnswer().body.history.map((turn) => turn.question)).toEqual(['q1', 'q2'])
    expect(stub.lastAnswer().body.history[0]!.answer).toBe('5,000 円です[出典1][出典9]。')

    await button(page, '新しい会話').trigger('click')
    await settle()

    expect(exchanges(page)).toHaveLength(0)
    expect(stub.lastAnswer().signal.aborted).toBe(true)
    expect(document.activeElement).toBe(input(page).element)
    expect(stub.statusRequests).toBe(2)

    await ask(page, 'q4')
    expect(stub.lastAnswer().body.history).toEqual([])
  })

  it.each([
    [
      '見つからない',
      answered({ outcome: 'not_found', citations: [], queries: ['献立', 'メニュー'] }),
      ['回答に使える文書が見つかりませんでした', '検索した語', 'メニュー'],
      '回答に使える文書が見つかりませんでした',
    ],
    [
      '出典なし',
      answered({ outcome: 'no_citation', citations: [] }),
      ['根拠になる文書を示せませんでした'],
      '回答が完了しました。出典 0 件。根拠になる文書を示せませんでした',
    ],
    [
      '打ち切り',
      answered({ incomplete: true }),
      ['見落としがあるかもしれません'],
      '回答が完了しました。出典 1 件。見落としがあるかもしれません',
    ],
  ])('%s', async (_name, done, texts, spoken) => {
    const page = await openPage()
    await ask(page, 'q')
    await reply(doneFrame(done))

    for (const text of texts) expect(page.text()).toContain(text)
    expect(announcement(page)).toBe(spoken)
    expect(inputValue(page)).toBe('')
  })
})

describe('話者の顔', () => {
  const faces = (page: VueWrapper) =>
    exchanges(page).map((exchange) => exchange.get('img').attributes('src'))
  const expectSpeakerName = (page: VueWrapper) =>
    expect(exchanges(page)[0]!.text()).toContain('Loreley')

  it('開いたときに、会話で使う顔の画像を先に読み込む', async () => {
    const requested: string[] = []
    vi.stubGlobal(
      'Image',
      class {
        set src(url: string) {
          requested.push(url)
        }
      },
    )

    await openPage()

    expect([...requested].sort()).toEqual([faceChatThinkUrl, faceSmileUrl, faceSurprisedUrl].sort())
  })

  it('生成中は段階が変わっても考え中の顔のままで、完了で笑顔になる', async () => {
    const page = await openPage()
    await ask(page, 'q')

    expectSpeakerName(page)
    expect(exchanges(page)[0]!.get('img').attributes('alt')).toBe('')
    expect(faces(page)).toEqual([faceChatThinkUrl])
    for (const frame of [
      statusFrame('searching'),
      statusFrame('reading'),
      deltaFrame('調べます'),
      statusFrame('thinking'),
    ]) {
      await reply(frame)
      expect(faces(page)).toEqual([faceChatThinkUrl])
    }

    await reply(doneFrame(answered()))
    expect(faces(page)).toEqual([faceSmileUrl])
    expectSpeakerName(page)
  })

  it.each([
    ['出典なし', doneFrame(answered({ outcome: 'no_citation', citations: [] })), faceSmileUrl],
    ['打ち切り', doneFrame(answered({ incomplete: true })), faceSmileUrl],
    ['見つからない', doneFrame(answered({ outcome: 'not_found' })), faceSurprisedUrl],
    [
      '見つからない(打ち切り)',
      doneFrame(answered({ outcome: 'not_found', incomplete: true, citations: [] })),
      faceSurprisedUrl,
    ],
    ['失敗', errorFrame('search_failed'), faceSurprisedUrl],
  ])('%s の顔', async (_name, frame, face) => {
    const page = await openPage()
    await ask(page, 'q')

    await reply(frame)

    expect(faces(page)).toEqual([face])
    expectSpeakerName(page)
  })

  it('中止は笑顔', async () => {
    const page = await openPage()
    await ask(page, 'q')

    await button(page, '中止').trigger('click', { detail: 1 })

    expect(faces(page)).toEqual([faceSmileUrl])
    expectSpeakerName(page)
  })

  it('409 の読み直しを待つ間は考え中で、読み直したら失敗の顔になる', async () => {
    const page = await openPage()
    const resolveStatus = holdStatus()
    await ask(page, 'q')
    stub.lastAnswer().reject(409, 'llm_destination_changed')
    await settle()
    expect(faces(page)).toEqual([faceChatThinkUrl])

    await resolveStatus(0, chatStatusBody('new.example.com'))

    expect(faces(page)).toEqual([faceSurprisedUrl])
  })

  it('次の質問をしても、過去のやり取りの顔は変わらない', async () => {
    const page = await openPage()
    await ask(page, 'q1')
    await reply(doneFrame(answered({ outcome: 'not_found', citations: [] })))
    await ask(page, 'q2')

    expect(faces(page)).toEqual([faceSurprisedUrl, faceChatThinkUrl])

    await reply(doneFrame(answered()))
    expect(faces(page)).toEqual([faceSurprisedUrl, faceSmileUrl])
  })

  it('「新しい会話」の後は、前の顔が残らない', async () => {
    const page = await openPage()
    await ask(page, 'q1')
    await reply(errorFrame('search_failed'))

    await startNewConversation(page)

    // 最初の画面の笑顔だけになる。
    expect(page.findAll('img').map((image) => image.attributes('src'))).toEqual([faceSmileUrl])
    await ask(page, 'q2')
    expect(faces(page)).toEqual([faceChatThinkUrl])
  })
})

describe('中止', () => {
  it('その場で中止にし、質問を欄に戻し、遅れて届いた応答は無視して、すぐ再質問できる', async () => {
    const page = await openPage()
    await ask(page, 'q1')
    await reply(deltaFrame('途中の文'))
    const cancelled = stub.lastAnswer()

    await button(page, '中止').trigger('click', { detail: 1 })

    // 通信の終了を待たずに、同じ操作の中で「生成中」が解除される。
    expect(page.text()).toContain('中止しました。出典は確認できていません')
    expect(button(page, '送信').exists()).toBe(true)
    expect(inputValue(page)).toBe('q1')
    expect(cancelled.signal.aborted).toBe(true)
    expect(document.activeElement).toBe(input(page).element)
    expect(announcement(page)).toBe('中止しました')

    await input(page).trigger('keydown', { key: 'Enter' })
    await settle()
    cancelled.send(deltaFrame('古い') + doneFrame(answered()))
    await settle()

    expect(stub.lastAnswer().body.history).toEqual([])
    expect(exchanges(page)).toHaveLength(2)
    expect(exchanges(page)[1]!.text()).toContain('考えています')
    expect(page.text()).not.toContain('古い')
  })

  it('ダブルクリックの 2 回目では中止しない', async () => {
    const page = await openPage()
    await input(page).setValue('q')
    await button(page, '送信').trigger('click', { detail: 1 })
    await button(page, '中止').trigger('click', { detail: 2 })
    // 回答の要求は、利用者の確認の後に出る。
    await settle()

    expect(stub.lastAnswer().signal.aborted).toBe(false)
  })

  it('生成中の下書きは、中止で質問に置き換えない', async () => {
    const page = await openPage()
    await ask(page, 'q1')
    await input(page).setValue('次の質問')

    await button(page, '中止').trigger('click', { detail: 1 })

    expect(inputValue(page)).toBe('次の質問')
  })

  it.each([
    ['変換中の Enter', { isComposing: true }],
    ['keyCode 229', { keyCode: 229 }],
    ['Shift+Enter', { shiftKey: true }],
  ])('%s では送らない', async (_name, options) => {
    const page = await openPage()
    await input(page).setValue('q')
    await input(page).trigger('keydown', { key: 'Enter', ...options })

    expect(stub.answers).toHaveLength(0)
  })

  it('画面の離脱(pagehide)で中止にする', async () => {
    const page = await openPage()
    await ask(page, 'q')

    window.dispatchEvent(new Event('pagehide'))
    await settle()

    expect(stub.lastAnswer().signal.aborted).toBe(true)
    expect(page.text()).toContain('中止しました')
  })
})

describe('失敗', () => {
  it('届いた文を残し、理由を示して質問を欄に戻し、history に含めない', async () => {
    const page = await openPage()
    await ask(page, 'q1')
    await reply(deltaFrame('途中の文'), errorFrame('search_failed'))

    expect(page.text()).toContain('途中の文')
    expect(page.text()).toContain('文書の検索か取得に失敗しました')
    expect(page.text()).toContain('質問は入力欄に戻してあります。')
    expect(page.text()).not.toContain('stub message')
    expect(inputValue(page)).toBe('q1')
    expect(announcement(page)).toBe('回答に失敗しました。文書の検索か取得に失敗しました')
    expect(stub.statusRequests).toBe(1)

    await ask(page, 'q2')
    expect(stub.lastAnswer().body.history).toEqual([])
    expect(page.text()).not.toContain('質問は入力欄に戻してあります。')
  })

  it('途中切断の後の読み直しで送り先が変わったら知らせ、次の送信で消す', async () => {
    const page = await openPage()
    await ask(page, 'q1')
    stub.respondStatusWith(chatStatusBody('new.example.com'))
    stub.lastAnswer().send(deltaFrame('途中'))
    stub.lastAnswer().close()
    await settle()

    expect(page.text()).toContain('接続が途中で切れました')
    expect(page.get('#chat-disclosure').text()).toContain('送り先が変わりました。')
    expect(announcement(page)).toBe(
      '回答に失敗しました。接続が途中で切れました。送り先が変わりました',
    )

    await ask(page, 'q2')
    expect(page.get('#chat-disclosure').text()).not.toContain('送り先が変わりました。')
    expect(stub.lastAnswer().body.llm_host).toBe('new.example.com')
  })

  it('読み直しに失敗しても、状態と送り先の表示を変えない', async () => {
    const page = await openPage()
    await ask(page, 'q1')
    stub.respondStatusWith({}, 502)
    stub.lastAnswer().failToConnect()
    await settle()

    expect(page.text()).toContain('サーバーで問題が起きました')
    expect(page.get('#chat-disclosure').text()).toContain('llm.example.com')
    expect(page.find('textarea').exists()).toBe(true)
  })
})

describe('送り先が変わっていた(409)', () => {
  async function sendToChangedDestination(page: VueWrapper): Promise<void> {
    await ask(page, 'q1')
    stub.lastAnswer().reject(409, 'llm_destination_changed')
    await settle()
  }

  it('読み直して表示を更新し、自動では再送せず、次の送信で新しい値を送る', async () => {
    const page = await openPage()
    stub.respondStatusWith(chatStatusBody('new.example.com', 'new-model'))
    await sendToChangedDestination(page)

    expect(page.text()).toContain('質問と文書の送り先が変わりました')
    expect(page.text()).toContain('入力欄の下の送り先を確かめてください')
    expect(page.get('#chat-disclosure').text()).toContain('new.example.com(モデル new-model)')
    expect(inputValue(page)).toBe('q1')
    expect(stub.answers).toHaveLength(1)
    expect(announcement(page)).toBe('回答に失敗しました。質問と文書の送り先が変わりました')

    await input(page).trigger('keydown', { key: 'Enter' })
    await settle()
    expect(stub.lastAnswer().body).toMatchObject({
      llm_host: 'new.example.com',
      llm_model: 'new-model',
    })
  })

  it('読み直せなければ表示を変えず、次も古い値を送る', async () => {
    const page = await openPage()
    stub.respondStatusWith({}, 502)
    await sendToChangedDestination(page)

    expect(page.text()).toContain('新しい送り先を読み込めませんでした')
    await input(page).trigger('keydown', { key: 'Enter' })
    await settle()
    expect(stub.lastAnswer().body.llm_host).toBe('llm.example.com')
  })

  it('読み直しで無効と分かったら、無効にする', async () => {
    const page = await openPage()
    stub.respondStatusWith(disabledStatusBody)
    await sendToChangedDestination(page)

    expect(exchanges(page)[0]!.text()).toContain('チャットは無効になっています')
    expect(page.find('textarea').exists()).toBe(false)
  })

  it('読み直しを待つ間は生成中のままで、中止が効く', async () => {
    const page = await openPage()
    let resolveStatus: (response: Response) => void = () => {}
    stub.respondStatusBy(() => new Promise((resolve) => (resolveStatus = resolve)))
    await sendToChangedDestination(page)
    expect(page.text()).toContain('考えています')

    await button(page, '中止').trigger('click', { detail: 1 })
    resolveStatus(new Response(JSON.stringify(chatStatusBody('new.example.com'))))
    await settle()

    expect(page.text()).toContain('中止しました')
    expect(page.text()).not.toContain('質問と文書の送り先が変わりました')
  })
})

describe('会話の途中で無効', () => {
  it('会話を残し、入力欄と説明を消し、「新しい会話」で無効の画面へ移る', async () => {
    const page = await openPage()
    await completeOne(page, 'q1')
    await ask(page, 'q2')
    stub.respondStatusWith(disabledStatusBody)
    stub.lastAnswer().reject(503, 'chat_disabled')
    await settle()

    expect(exchanges(page)).toHaveLength(2)
    expect(page.find('li[data-number="1"]').exists()).toBe(true)
    expect(exchanges(page)[1]!.text()).not.toContain('引き継ぎません')
    expect(page.find('textarea').exists()).toBe(false)
    expect(page.find('#chat-disclosure').exists()).toBe(false)

    await button(page, '新しい会話').trigger('click')
    await settle()

    expect(exchanges(page)).toHaveLength(0)
    expect(page.text()).toContain('この環境では、質問に回答する機能が有効になっていません')
  })

  it('生成中に無効と分かっても、回答が終わるまで入力欄を残す', async () => {
    const page = await openPage()
    await completeOne(page, 'q1')
    // 「新しい会話」の読み直しの応答を、次の質問の生成中まで遅らせる。
    let resolveStatus: (response: Response) => void = () => {}
    stub.respondStatusBy(() => new Promise((resolve) => (resolveStatus = resolve)))
    await button(page, '新しい会話').trigger('click')
    await ask(page, 'q2')
    resolveStatus(new Response(JSON.stringify(disabledStatusBody)))
    await settle()

    expect(button(page, '中止').exists()).toBe(true)

    await reply(doneFrame(answered()))
    expect(page.find('textarea').exists()).toBe(false)
  })
})

/** 後から好きな順に解決できる、状態の読み込みの応答。 */
function holdStatus() {
  const resolvers: ((body: unknown) => void)[] = []
  stub.respondStatusBy(
    () =>
      new Promise((resolve) =>
        resolvers.push((body) => resolve(new Response(JSON.stringify(body)))),
      ),
  )
  return async (index: number, body: unknown) => {
    resolvers[index]!(body)
    await settle()
  }
}

async function startNewConversation(page: VueWrapper): Promise<void> {
  await button(page, '新しい会話').trigger('click')
  await settle()
}

describe('古い要求・読み込みの結果は、後の状態を変えない', () => {
  it.each([
    ['中止', async (page: VueWrapper) => button(page, '中止').trigger('click', { detail: 1 })],
    ['新しい会話', startNewConversation],
  ])(
    '409 の読み直しを待つ間に%sして次を送ると、解決しても次の質問は生成中のまま',
    async (_name, leave) => {
      const page = await openPage()
      await completeOne(page, 'q0')
      const resolveStatus = holdStatus()
      await ask(page, 'q1')
      stub.lastAnswer().reject(409, 'llm_destination_changed')
      await settle()
      await leave(page)
      await input(page).setValue('q2')
      await input(page).trigger('keydown', { key: 'Enter' })
      await settle()

      await resolveStatus(0, chatStatusBody('new.example.com'))

      const current = exchanges(page).at(-1)!.text()
      expect(current).toContain('q2')
      expect(current).toContain('考えています')
      expect(page.text()).not.toContain('質問と文書の送り先が変わりました')
      expect(stub.lastAnswer().signal.aborted).toBe(false)
    },
  )

  it('読み直しが逆の順に届いても、後から始めた方の送り先のままにする', async () => {
    const page = await openPage()
    const resolveStatus = holdStatus()
    await completeOne(page, 'q1')
    await startNewConversation(page)
    await completeOne(page, 'q2')
    await startNewConversation(page)

    await resolveStatus(1, chatStatusBody('new.example.com'))
    await resolveStatus(0, chatStatusBody('old.example.com'))

    expect(page.get('#chat-disclosure').text()).toContain('new.example.com')
  })

  it('送信が「無効」で失敗した後に、前の読み直しの「有効」が届いても、無効のまま', async () => {
    const page = await openPage()
    await completeOne(page, 'q1')
    const resolveStatus = holdStatus()
    await startNewConversation(page)
    await ask(page, 'q2')
    stub.lastAnswer().reject(503, 'chat_disabled')
    await settle()

    await resolveStatus(0, chatStatusBody())

    expect(page.find('textarea').exists()).toBe(false)
  })
})

describe('無効になった後の「新しい会話」', () => {
  async function disableByAnswer(page: VueWrapper): Promise<void> {
    await ask(page, 'q1')
    stub.lastAnswer().reject(503, 'chat_disabled')
    await settle()
  }

  it('設定が戻っていれば入力欄が出て、そこへ移る', async () => {
    const page = await openPage()
    await disableByAnswer(page)

    await startNewConversation(page)

    expect(inputValue(page)).toBe('')
    expect(document.activeElement).toBe(input(page).element)
  })

  it('読み直せなければ無効のままで、案内へ移る', async () => {
    const page = await openPage()
    await disableByAnswer(page)
    stub.respondStatusWith({}, 502)

    await startNewConversation(page)

    expect(page.find('textarea').exists()).toBe(false)
    expect(document.activeElement).not.toBe(document.body)
    expect(document.activeElement?.textContent).toContain('チャットは無効になっています')
  })
})

describe('フォーカスを見失わない', () => {
  it('「再試行」が成功したら入力欄へ移る', async () => {
    stub.respondStatusWith({}, 502)
    const page = await openPage()
    stub.respondStatusWith(chatStatusBody())
    const retry = button(page, '再試行')
    ;(retry.element as HTMLElement).focus()

    await retry.trigger('click')
    await settle()

    expect(document.activeElement).toBe(input(page).element)
  })

  it('会話の途中で無効になって入力欄が消えたら、案内の文へ移る', async () => {
    const page = await openPage()
    await ask(page, 'q1')
    ;(input(page).element as HTMLElement).focus()
    stub.lastAnswer().reject(503, 'chat_disabled')
    await settle()

    expect(document.activeElement).toBe(page.get('.chat-page__disabled').element)
    expect(document.activeElement?.textContent).toContain('チャットは無効になっています')
  })

  it('入力欄が出ていないときは「質問は入力欄に戻してあります」を出さない', async () => {
    const page = await openPage()
    await completeOne(page, 'q0')
    const resolveStatus = holdStatus()
    await startNewConversation(page)
    await ask(page, 'q1')
    await resolveStatus(0, disabledStatusBody)

    await reply(errorFrame('search_failed'))

    expect(page.find('textarea').exists()).toBe(false)
    expect(page.text()).toContain('文書の検索か取得に失敗しました')
    expect(page.text()).not.toContain('質問は入力欄に戻してあります')
  })
})

describe('そのほかの操作', () => {
  it('生成中の Enter では送らず、下書きを残す', async () => {
    const page = await openPage()
    await ask(page, 'q1')

    await ask(page, '次の質問')

    expect(stub.answers).toHaveLength(1)
    expect(inputValue(page)).toBe('次の質問')
  })

  it('押し続けた Enter では送らない', async () => {
    const page = await openPage()
    await ask(page, 'q1')
    await button(page, '中止').trigger('click', { detail: 1 })

    await input(page).trigger('keydown', { key: 'Enter', repeat: true })
    await settle()

    expect(stub.answers).toHaveLength(1)
    expect(inputValue(page)).toBe('q1')
  })

  it('ボタンの上で押し続けた Enter は、ブラウザの click を起こさせない', async () => {
    const page = await openPage()
    await input(page).setValue('q')
    const send = button(page, '送信').element
    const press = (repeat: boolean) =>
      send.dispatchEvent(
        new KeyboardEvent('keydown', { key: 'Enter', repeat, cancelable: true, bubbles: true }),
      )

    expect(press(false)).toBe(true)
    expect(press(true)).toBe(false)
  })

  it('pagehide で中止した後に、聞き直せる', async () => {
    const page = await openPage()
    await ask(page, 'q1')
    window.dispatchEvent(new Event('pagehide'))
    await settle()

    await input(page).trigger('keydown', { key: 'Enter' })
    await settle()
    await reply(doneFrame(answered()))

    expect(stub.answers).toHaveLength(2)
    expect(exchanges(page)).toHaveLength(2)
    expect(announcement(page)).toContain('回答が完了しました')
  })

  it('「見つからない」の history は、途中の文があっても回答を空にする', async () => {
    const page = await openPage()
    await ask(page, 'q1')
    await reply(
      deltaFrame('見つかりませんでした。'),
      doneFrame(answered({ outcome: 'not_found', citations: [], queries: [] })),
    )
    expect(page.text()).not.toContain('検索した語')

    await ask(page, 'q2')

    expect(stub.lastAnswer().body.history).toEqual([{ question: 'q1', answer: '', citations: [] }])
  })
})
