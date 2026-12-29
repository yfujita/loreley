// データソースの絞り込み(CF 3.5、CV3)を、画面を通して確かめる。Chat API と一覧は fetch の代役。
import { DOMWrapper, flushPromises, mount, type VueWrapper } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import { setupVuetify } from '@/chat/app/setupVuetify'

import {
  answered,
  disabledStatusBody,
  doneFrame,
  sourcesBody,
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
const findButton = (page: VueWrapper, name: string) =>
  page.findAll('button').find((element) => element.text() === name)
const button = (page: VueWrapper, name: string) => {
  const found = findButton(page, name)
  if (found === undefined) throw new Error(`no button ${name}`)
  return found
}
const announcement = (page: VueWrapper) => page.get('p.sr-only[role="status"]').text()
const sourceRow = (page: VueWrapper) =>
  page.findAll('[role="group"]').find((group) => group.text().startsWith('データソース'))
/** 入力欄の説明として読まれる文。 */
const description = (page: VueWrapper) =>
  input(page)
    .attributes('aria-describedby')!
    .split(' ')
    .map((id) => page.get(`[id="${id}"]`).text())
const menu = () => new DOMWrapper(document.body).get('[data-testid="q1-source-menu"]')

/** メニューを開いてチェックする。閉じない。 */
async function check(page: VueWrapper, ...sourceIds: string[]): Promise<void> {
  await button(page, 'データソースを選ぶ').trigger('click')
  await settle()
  for (const sourceId of sourceIds) {
    await menu().get(`[data-testid="q1-source-option-${sourceId}"] input`).setValue(true)
  }
}

async function choose(page: VueWrapper, ...sourceIds: string[]): Promise<void> {
  await check(page, ...sourceIds)
  await menu()
    .findAll('button')
    .find((element) => element.text() === '閉じる')!
    .trigger('click')
  await settle()
}

async function ask(page: VueWrapper, question: string): Promise<void> {
  await input(page).setValue(question)
  await input(page).trigger('keydown', { key: 'Enter' })
  await settle()
}

async function complete(page: VueWrapper, question: string, done = answered()): Promise<void> {
  await ask(page, question)
  stub.lastAnswer().send(doneFrame(done))
  await settle()
}

describe('一覧の読み込み', () => {
  it('利用可と分かったら 1 回読む', async () => {
    const page = await openPage()

    expect(stub.sourceRequests).toBe(1)
    expect(sourceRow(page)?.text()).toContain('すべて')
    expect(description(page)[1]).toBe('すべてのデータソースが対象です。')
  })

  it('無効のときは読まない', async () => {
    stub.respondStatusWith(disabledStatusBody)
    await openPage()

    expect(stub.sourceRequests).toBe(0)
  })

  it('「新しい会話」で読み直す。無効になっていたら読まない', async () => {
    const page = await openPage()
    await complete(page, 'q1')
    await button(page, '新しい会話').trigger('click')
    await settle()
    expect(stub.sourceRequests).toBe(2)

    await complete(page, 'q2')
    stub.respondStatusWith(disabledStatusBody)
    await button(page, '新しい会話').trigger('click')
    await settle()
    expect(stub.sourceRequests).toBe(2)
  })

  it('失敗したら対象を示して再試行でき、質問は送れる。成功したら「選ぶ」に移る', async () => {
    stub.respondSourcesWith({}, 502)
    const page = await openPage()
    expect(page.get('[role="alert"]').text()).toContain(
      'データソースの一覧を取得できません。すべてのデータソースを対象に回答します。',
    )

    stub.respondSourcesWith(sourcesBody('demo-wiki'))
    const retry = button(page, '再試行')
    ;(retry.element as HTMLButtonElement).focus()
    await retry.trigger('click')
    await settle()

    expect(page.find('[role="alert"]').exists()).toBe(false)
    expect(document.activeElement).toBe(button(page, 'データソースを選ぶ').element)
  })

  it.each([
    ['読み込み中', () => new Promise<Response>(() => {})],
    ['取得に失敗', () => new Response('{}', { status: 502 })],
  ])('%sに送った質問には、`source_ids` の項目がない', async (_name, respond) => {
    stub.respondSourcesBy(respond)
    const page = await openPage()

    await ask(page, 'q')

    expect(Object.keys(stub.lastAnswer().body)).not.toContain('source_ids')
  })

  it('閲覧できるものが 0 件で未選択なら、行も対象の説明も出さず、その旨を出す', async () => {
    stub.respondSourcesWith(sourcesBody())
    const page = await openPage()

    expect(sourceRow(page)).toBeUndefined()
    expect(page.text()).toContain('閲覧できるデータソースがありません。')
    expect(description(page)).toHaveLength(2)

    await complete(page, 'q')
    expect(sourceRow(page)).toBeUndefined()
  })
})

describe('選択と送信', () => {
  it('選んだ範囲を後続の質問にも送り、「新しい会話」でも残す', async () => {
    const page = await openPage()
    await choose(page, 'demo-wiki', 'demo-handbook')
    expect(announcement(page)).toBe('対象のデータソースは 2 件です')
    expect(description(page)[1]).toBe('対象のデータソースは 2 件です。')

    await complete(page, 'q1')
    await complete(page, 'q2')
    expect(stub.answers.map((answer) => answer.body.source_ids)).toEqual([
      ['demo-handbook', 'demo-wiki'],
      ['demo-handbook', 'demo-wiki'],
    ])

    await button(page, '新しい会話').trigger('click')
    await settle()
    await ask(page, 'q3')
    expect(stub.lastAnswer().body.source_ids).toEqual(['demo-handbook', 'demo-wiki'])
  })

  it('「選択を外す」で項目を送らなくなり、「選ぶ」に移る', async () => {
    const page = await openPage()
    await choose(page, 'demo-wiki')

    await button(page, 'データソースの選択を外す').trigger('click')
    await settle()

    expect(announcement(page)).toBe('すべてのデータソースが対象です')
    expect(document.activeElement).toBe(button(page, 'データソースを選ぶ').element)
    await ask(page, 'q')
    expect(Object.keys(stub.lastAnswer().body)).not.toContain('source_ids')
  })

  it('メニューを開いたまま「送信」を押すと、チェックを反映して送る', async () => {
    const page = await openPage()
    await input(page).setValue('q')
    await check(page, 'demo-wiki')

    await button(page, '送信').trigger('click', { detail: 1 })
    await settle()

    expect(stub.lastAnswer().body.source_ids).toEqual(['demo-wiki'])
    expect(announcement(page)).toBe('回答を作成しています')
  })

  it('一覧にない ID は外さずに示し、そのまま送る', async () => {
    const page = await openPage()
    await choose(page, 'demo-wiki')
    await complete(page, 'q1')
    stub.respondSourcesWith(sourcesBody('demo-handbook'))

    await button(page, '新しい会話').trigger('click')
    await settle()

    expect(sourceRow(page)?.text()).toContain('demo-wiki')
    expect(sourceRow(page)?.text()).toContain('一覧にありません')
    expect(page.text()).toContain('一覧にないデータソースも、対象に含めたままです。')
    await ask(page, 'q2')
    expect(stub.lastAnswer().body.source_ids).toEqual(['demo-wiki'])
  })

  it('チェックした後に読み直しの 0 件が届いても、チェックを失わずに送る', async () => {
    const page = await openPage()
    let respond!: (response: Response) => void
    await complete(page, 'q0')
    stub.respondSourcesBy(() => new Promise<Response>((resolve) => (respond = resolve)))
    await button(page, '新しい会話').trigger('click')
    await settle()
    await check(page, 'demo-wiki')

    respond(new Response(JSON.stringify(sourcesBody())))
    await settle()

    expect(sourceRow(page)?.text()).toContain('demo-wiki')
    expect(sourceRow(page)?.text()).toContain('一覧にありません')
    expect(findButton(page, 'データソースを選ぶ')).toBeUndefined()
    expect(document.activeElement).toBe(input(page).element)
    await ask(page, 'q')
    expect(stub.lastAnswer().body.source_ids).toEqual(['demo-wiki'])
  })
})

describe('会話中', () => {
  it('変えられず、「新しい会話で対象を変更」で、選択と下書きを残して選べるようになる', async () => {
    const page = await openPage()
    await choose(page, 'demo-wiki')
    await complete(page, 'q1')

    expect(sourceRow(page)?.text()).toContain('1 件')
    expect(findButton(page, 'データソースを選ぶ')).toBeUndefined()
    expect(findButton(page, 'データソースの選択を外す')).toBeUndefined()
    await input(page).setValue('書きかけ')
    const textarea = input(page).element

    await button(page, '新しい会話で対象を変更').trigger('click')
    await settle()

    expect(page.findAll('article')).toHaveLength(0)
    // 入力欄の要素は作り直さない。
    expect(input(page).element).toBe(textarea)
    expect((textarea as HTMLTextAreaElement).value).toBe('書きかけ')
    expect(sourceRow(page)?.text()).toContain('demo-wiki')
    expect(document.activeElement).toBe(button(page, 'データソースを選ぶ').element)
    expect(announcement(page)).toBe('新しい会話を始めました。データソースを選べます')
    expect(stub.statusRequests).toBe(2)
    expect(stub.sourceRequests).toBe(2)
  })

  /** 会話を始めてから「対象を変更」を押す。一覧の読み直しは、返す関数を呼ぶまで終わらない。 */
  async function changeWithSlowReload(page: VueWrapper) {
    await complete(page, 'q1')
    let respond: (response: Response) => void = () => {}
    stub.respondSourcesBy(() => new Promise((resolve) => (respond = resolve)))
    await button(page, '新しい会話で対象を変更').trigger('click')
    await settle()
    return async () => {
      respond(new Response(JSON.stringify(sourcesBody())))
      await settle()
    }
  }

  it('読み直しで 0 件になって「選ぶ」が消えたら、入力欄に移り、「選べます」を残さない', async () => {
    const page = await openPage()
    const finishEmptyReload = await changeWithSlowReload(page)
    expect(document.activeElement).toBe(button(page, 'データソースを選ぶ').element)
    expect(announcement(page)).toBe('新しい会話を始めました。データソースを選べます')

    await finishEmptyReload()

    expect(sourceRow(page)).toBeUndefined()
    expect(document.activeElement).toBe(input(page).element)
    expect(announcement(page)).toBe('')
  })

  it('読み直しで 0 件になっても、他の要素に移っていたらフォーカスを奪わない', async () => {
    const page = await openPage()
    const finishEmptyReload = await changeWithSlowReload(page)
    const searchLink = page.get<HTMLAnchorElement>('a[href="/search/"]').element
    searchLink.focus()

    await finishEmptyReload()

    expect(document.activeElement).toBe(searchLink)
  })

  it.each([
    ['中止した', async (page: VueWrapper) => button(page, '中止').trigger('click')],
    ['失敗した', async () => stub.lastAnswer().reject(500, 'internal_error')],
  ])('%sやり取りだけでも、選べない', async (_name, end) => {
    const page = await openPage()
    await ask(page, 'q1')

    await end(page)
    await settle()

    expect(findButton(page, 'データソースを選ぶ')).toBeUndefined()
    expect(button(page, '新しい会話で対象を変更').attributes('aria-disabled')).toBeUndefined()
  })

  it('チャットが無効になると行が消え、有効に戻ると選択を残して出し直す', async () => {
    const page = await openPage()
    await choose(page, 'demo-wiki')
    await complete(page, 'q1')

    await ask(page, 'q2')
    stub.lastAnswer().reject(409, 'chat_disabled')
    await settle()
    expect(sourceRow(page)).toBeUndefined()

    await button(page, '新しい会話').trigger('click')
    await settle()

    expect(sourceRow(page)?.text()).toContain('demo-wiki')
    expect(button(page, 'データソースを選ぶ')).toBeDefined()
    await ask(page, 'q3')
    expect(stub.lastAnswer().body.source_ids).toEqual(['demo-wiki'])
  })

  it('一覧が取得できていないときは、「再試行」に移る', async () => {
    stub.respondSourcesWith({}, 502)
    const page = await openPage()
    await complete(page, 'q1')

    await button(page, '新しい会話で対象を変更').trigger('click')
    await flushPromises()

    expect(document.activeElement?.textContent).toContain('再試行')
  })

  it('生成中は押せない', async () => {
    const page = await openPage()
    await ask(page, 'q1')

    const change = button(page, '新しい会話で対象を変更')
    expect(change.attributes('aria-disabled')).toBe('true')
    expect(page.get(`[id="${change.attributes('aria-describedby')}"]`).text()).toBe(
      '回答の生成中は変更できません。',
    )
    await change.trigger('click')
    await settle()

    expect(page.findAll('article')).toHaveLength(1)
    expect(stub.lastAnswer().signal.aborted).toBe(false)
  })
})

describe('見つからなかったとき', () => {
  const NOT_FOUND = answered({ outcome: 'not_found', citations: [], queries: [] })
  const SCOPED = '選択したデータソースの中だけを探しました'

  it('絞り込んで送った質問には、そのことを添える', async () => {
    const page = await openPage()
    await choose(page, 'demo-wiki')

    await complete(page, 'q', NOT_FOUND)

    expect(page.get('article').text()).toContain(`${SCOPED}。`)
    expect(announcement(page)).toBe(`回答に使える文書が見つかりませんでした。${SCOPED}`)
  })

  it('未選択では添えない', async () => {
    const page = await openPage()

    await complete(page, 'q', NOT_FOUND)

    expect(page.text()).not.toContain(SCOPED)
    expect(announcement(page)).toBe('回答に使える文書が見つかりませんでした')
  })
})
