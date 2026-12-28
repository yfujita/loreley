// Chat View の主な流れと状態(CAA 9 章の E2E)。API はモック。
import type { Page } from '@playwright/test'

import {
  answered,
  chatStatusBody,
  citation,
  deltaFrame,
  disabledStatusBody,
  doneFrame,
  statusFrame,
} from '../../support/chat/events'
import { mockChatApi } from '../../support/chat/mockApi'
import { useStreamingAnswers } from '../../support/chat/streamingFetch'
import { E2E_CHAT_BASE_URL } from '../../support/shared/e2eServer'
import { expect, test } from '../../support/shared/e2eTest'

const answerOf = (text: string, done = answered()) => ({
  events: statusFrame('searching') + deltaFrame(text) + doneFrame(done),
})

const question = (page: Page) => page.getByRole('textbox', { name: '質問' })
const exchanges = (page: Page) => page.getByRole('article')
const disclosure = (page: Page) => page.locator('#chat-disclosure')

async function ask(page: Page, text: string): Promise<void> {
  await question(page).fill(text)
  await question(page).press('Enter')
}

test('質問すると、回答と出典が出て、番号の印から出典へ移れる', async ({ page }) => {
  await mockChatApi(page, { answers: [answerOf('手当は月 5,000 円です[出典1]。')] })
  await page.goto('./')

  await expect(page).toHaveTitle('チャット - Loreley')
  await expect(
    page.getByRole('heading', { level: 1, name: '社内文書に、出典つきで答えます' }),
  ).toBeVisible()
  await expect(disclosure(page)).toContainText('llm.example.com(モデル demo-model)')
  await ask(page, '在宅勤務の手当はいくらですか?')

  await expect(exchanges(page)).toContainText('手当は月 5,000 円です')
  await expect(page.getByRole('status')).toHaveText('回答が完了しました。出典 1 件')
  await expect(page.getByRole('link', { name: /在宅勤務規程/ })).toHaveAttribute(
    'href',
    'https://wiki.example.com/pages/remote',
  )
  await page.getByRole('button', { name: '出典1: 在宅勤務規程(見本)' }).click()
  await expect(page.locator('li[data-number="1"]')).toBeFocused()
  await expect(page).toHaveURL(E2E_CHAT_BASE_URL)
})

test('追加質問は会話を引き継ぎ、「新しい会話」で最初の状態に戻る', async ({ page }) => {
  const api = await mockChatApi(page, { answers: [answerOf('回答です[出典1]。')] })
  await page.goto('./')
  await ask(page, '質問1')
  await expect(page.getByRole('status')).toContainText('回答が完了しました')

  await ask(page, '質問2')
  await expect(exchanges(page)).toHaveCount(2)
  // 画面への反映と、モックが要求を受けるのは別なので、記録を待つ。
  await expect.poll(() => api.answerRequests.length).toBe(2)
  expect(api.answerRequests[1]!.history).toEqual([
    {
      question: '質問1',
      answer: '回答です[出典1]。',
      citations: [{ document_id: citation().document_id, title: citation().title }],
    },
  ])

  await question(page).fill('書きかけ')
  await page.getByRole('button', { name: '新しい会話', exact: true }).click()

  await expect(exchanges(page)).toHaveCount(0)
  await expect(question(page)).toBeFocused()
  await expect(question(page)).toHaveValue('書きかけ')
  await expect.poll(() => api.statusRequests).toBe(2)
})

test('生成中に中止して、すぐ聞き直せる', async ({ page }) => {
  await mockChatApi(page)
  const streams = await useStreamingAnswers(page)
  await page.goto('./')
  await ask(page, '経費の締め日は?')
  await expect(exchanges(page)).toContainText('考えています')
  await streams.send(0, statusFrame('reading'))
  await expect(exchanges(page)).toContainText('文書を読んでいます')
  await streams.send(0, deltaFrame('途中の文'))
  await expect(exchanges(page)).toContainText('途中の文')

  await page.getByRole('button', { name: '中止' }).click()

  await expect(exchanges(page)).toContainText('中止しました。出典は確認できていません')
  await expect(question(page)).toHaveValue('経費の締め日は?')
  await expect(question(page)).toBeFocused()
  await expect.poll(() => streams.isAborted(0)).toBe(true)

  await question(page).press('Enter')
  await streams.send(1, deltaFrame('月末です。') + doneFrame(answered({ citations: [] })))
  await expect(exchanges(page).last()).toContainText('月末です。')
  expect((await streams.requestBody(1)).history).toEqual([])
})

test('無効のときは案内だけを出し、Search View へ同じタブで移れる', async ({ page }) => {
  await mockChatApi(page, { status: { body: disabledStatusBody } })
  await page.goto('./')

  await expect(page.getByRole('heading', { name: 'チャットは無効になっています' })).toBeVisible()
  await expect(question(page)).toHaveCount(0)
  await expect(page.getByRole('link', { name: '文書を検索' }).last()).toHaveAttribute(
    'href',
    '/search/',
  )
})

test('接続できないときは再試行できる', async ({ page }) => {
  const api = await mockChatApi(page, { status: { status: 502, body: {} } })
  await page.goto('./')
  await expect(page.getByRole('alert')).toContainText('チャットに接続できません')

  api.setStatus({ body: chatStatusBody() })
  await page.getByRole('button', { name: '再試行' }).click()

  await expect(question(page)).toBeVisible()
})

test('読み込み中は、入力欄を出さない', async ({ page }) => {
  await mockChatApi(page, { status: 'hang' })
  await page.goto('./')

  await expect(page.getByText('読み込んでいます')).toBeVisible()
  await expect(question(page)).toHaveCount(0)
})

test('会話の途中で無効になったら、会話を残して入力欄を消す', async ({ page }) => {
  const api = await mockChatApi(page, {
    answers: [
      answerOf('回答です[出典1]。'),
      { status: 503, body: { error: { code: 'chat_disabled', message: '', retryable: false } } },
    ],
  })
  await page.goto('./')
  await ask(page, '質問1')
  await expect(page.getByRole('status')).toContainText('回答が完了しました')
  api.setStatus({ body: disabledStatusBody })

  await ask(page, '質問2')

  await expect(exchanges(page)).toHaveCount(2)
  await expect(question(page)).toHaveCount(0)
  await expect(disclosure(page)).toHaveCount(0)
  await page.getByRole('button', { name: '新しい会話', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'チャットは無効になっています' })).toBeVisible()
})

test('送り先が変わったら、知らせて表示を更新し、もう一度送ると新しい値を送る', async ({ page }) => {
  const api = await mockChatApi(page, {
    answers: [
      {
        status: 409,
        body: { error: { code: 'llm_destination_changed', message: '', retryable: false } },
      },
      answerOf('回答です。', answered({ citations: [] })),
    ],
  })
  await page.goto('./')
  await expect(disclosure(page)).toContainText('llm.example.com')
  api.setStatus({ body: chatStatusBody('new.example.com', 'new-model') })

  await ask(page, '質問')

  await expect(exchanges(page)).toContainText('質問と文書の送り先が変わりました')
  await expect(disclosure(page)).toContainText('送り先が変わりました。質問、この会話のすべて')
  await expect(disclosure(page)).toContainText('new.example.com(モデル new-model)')
  await expect(question(page)).toHaveValue('質問')
  expect(api.answerRequests).toHaveLength(1)

  await question(page).press('Enter')
  await expect(exchanges(page).last()).toContainText('回答です。')
  await expect.poll(() => api.answerRequests.length).toBe(2)
  expect(api.answerRequests[1]).toMatchObject({
    llm_host: 'new.example.com',
    llm_model: 'new-model',
  })
  await expect(disclosure(page)).not.toContainText('送り先が変わりました')
})

test('画像・リンク・HTML を含む回答を表示しても、外部への要求は 0 件', async ({ page }) => {
  const externalRequests: string[] = []
  page.on('request', (request) => {
    if (new URL(request.url()).origin !== new URL(E2E_CHAT_BASE_URL).origin) {
      externalRequests.push(request.url())
    }
  })
  await mockChatApi(page, {
    answers: [
      answerOf(
        '![図](https://evil.example/a.png?q=secret)\n\n<img src="https://evil.example/b.png">\n\n' +
          '[詳細](https://evil.example/c) <https://evil.example/d>\n\n回答の終わり[出典1]',
      ),
    ],
  })
  await page.goto('./')
  await ask(page, '質問')

  await expect(exchanges(page)).toContainText('回答の終わり')
  await expect(exchanges(page)).toContainText('詳細(https://evil.example/c)')
  await expect(exchanges(page).locator('img:not(.mascot-image)')).toHaveCount(0) // 話者の顔以外
  await expect(exchanges(page).locator('a')).toHaveCount(1) // 出典の 1 件だけ
  expect(externalRequests).toEqual([])
})
