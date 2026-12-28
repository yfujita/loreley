// Chat View を実バックエンド(web → chat → mcp → api)で確かめる。LLM はスタブ(tests/integration/llm-stub)。
// Nginx が付ける CSP と実際のビルドの組み合わせは、dev サーバーを使うモック E2E では確かめられない。
import { expect, test } from '../support/realBackendTest'

declare global {
  interface Window {
    cspViolations: string[]
  }
}

// スタブは質問の文を検索語にする。共有のデータソース(crawledSource)の文書の本文にある語にする。
const QUESTION = '実バックエンドのスモークテスト用の文書'

test('データソースを選んで出典まで表示でき、CSP の違反がなく、外部の画像は CSP で止まる', async ({
  page,
  crawledSource,
}) => {
  await page.addInitScript(() => {
    window.cspViolations = []
    document.addEventListener('securitypolicyviolation', (event) => {
      window.cspViolations.push(`${event.violatedDirective} ${event.blockedURI}`)
    })
  })
  const response = await page.goto('./')
  expect(response?.headers()['content-security-policy']).toBe(
    "default-src 'self'; img-src 'self' data:; connect-src 'self'; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
  )
  const question = page.getByRole('textbox', { name: '質問' })
  const heightOf = async () => (await question.boundingBox())!.height

  await test.step('入力欄は CSP の下でも行数に合わせて伸びる', async () => {
    const oneLine = await heightOf()
    await question.fill('a\nb\nc')
    await expect.poll(heightOf).toBeGreaterThan(oneLine + 40)
  })

  // 他のテストのデータソースにも同じ本文の文書があるので、選んだ範囲の出典になることを確かめられる。
  await test.step(`データソース ${crawledSource.sourceId} を選ぶ`, async () => {
    await page.getByRole('button', { name: 'データソースを選ぶ' }).click()
    await page
      .getByTestId(`q1-source-option-${crawledSource.sourceId}`)
      .getByRole('checkbox')
      .check()
    const menu = page.getByTestId('q1-source-menu')
    await menu.getByRole('button', { name: '閉じる' }).click()
    await expect(menu).toBeHidden()
  })

  await test.step('選んだデータソースの中から、回答と出典が出る', async () => {
    await question.fill(QUESTION)
    const answerRequest = page.waitForRequest('**/api/chat/v1/answers')
    await question.press('Enter')
    expect((await answerRequest).postDataJSON()).toMatchObject({
      source_ids: [crawledSource.sourceId],
    })
    await expect(page.getByRole('status')).toContainText('回答が完了しました。出典 1 件')
    await expect(page.getByRole('article')).toContainText('月末までに申請します。')
    await expect(page.getByRole('button', { name: /^出典1: / })).toBeVisible()
    await expect(page.locator('li[data-number="1"]')).toContainText(crawledSource.sourceId)
  })

  expect(await page.evaluate(() => window.cspViolations)).toEqual([])

  await test.step('差し込んだ外部の画像は、読み込まれずに CSP の違反になる', async () => {
    // Chromium は CSP で止めた要求も `request` として報告するので、失敗の理由で確かめる。
    const failures: string[] = []
    page.on('requestfailed', (request) =>
      failures.push(`${request.failure()?.errorText} ${request.url()}`),
    )
    await page.evaluate(() => {
      const image = document.createElement('img')
      image.src = 'https://csp.example.invalid/a.png'
      document.body.append(image)
    })
    await expect
      .poll(() => page.evaluate(() => window.cspViolations))
      .toEqual(['img-src https://csp.example.invalid/a.png'])
    await expect.poll(() => failures).toEqual(['csp https://csp.example.invalid/a.png'])
  })
})

test('Search View の導線から Chat View を開ける', async ({ page }) => {
  await page.goto('/search/')
  await page.getByRole('link', { name: 'チャットで質問' }).click()

  await expect(page).toHaveURL(/\/chat\/$/)
  await expect(
    page.getByRole('heading', { level: 1, name: '社内文書に、出典つきで答えます' }),
  ).toBeVisible()
})
