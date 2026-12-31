// DLG-1 の主要な状態(管理操作の安全性): 起動オプションと水準・送る本文・受付・拒否・結果不明。
// フォーカスの閉じ込め・復帰など、実ブラウザの挙動は E2E(tests/e2e/admin/sources/)。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import { apiErrorResponse, lockRefusals } from '../../../../tests/support/admin/apiErrors'
import { useFetchStub } from '../../../../tests/support/admin/fetchStub'
import { mountInLayout } from '../../../../tests/support/admin/mount'
import { ROUTE_STUBS } from '../../../../tests/support/admin/routeStubs'

import CrawlStartDialog from './CrawlStartDialog.vue'

const stub = useFetchStub()

async function openDialog() {
  const mounted = await mountInLayout(CrawlStartDialog, { routes: ROUTE_STUBS })
  mounted.wrapper.findComponent(CrawlStartDialog).vm.open('demo-handbook')
  await flushPromises()
  return mounted
}

const dialog = () => document.querySelector<HTMLElement>('[data-testid="dlg-crawl-start"]')
const buttons = () => [...(dialog()?.querySelectorAll('button') ?? [])]
const button = (name: string) => buttons().find((b) => b.textContent?.trim() === name)
const checkbox = (label: string) =>
  [...(dialog()?.querySelectorAll<HTMLInputElement>('input[type="checkbox"]') ?? [])].find(
    (input) => document.querySelector(`label[for="${input.id}"]`)?.textContent?.includes(label),
  )

async function check(label: string) {
  checkbox(label)?.click()
  await flushPromises()
}

// DLG-1 のダイアログ固有の振る舞い。受付・拒否(lock_held・メンテナンス)・結果不明・フォーカスは tests/e2e/admin/sources/、
// 拒否の組み立ては refusal.test.ts、水準・色・確認は crawlOptions.test.ts が担う(重複して持たない)。
describe('CrawlStartDialog(DLG-1)', () => {
  it('オプションをオフにすると確認も外れ、オンにし直すとまた確認が要る', async () => {
    await openDialog()

    await check('再書き込みモード')
    await check('上記を確認しました')
    await check('再書き込みモード')
    await check('再書き込みモード')

    expect(button('再書き込みモードで起動')?.disabled).toBe(true)
  })

  it('503 crawler_unreachable(retryable): 実行ボタンが「再試行」になって残る。再度押せば、もう一度送る', async () => {
    stub.routes({
      'POST /sources/demo-handbook/crawl-jobs': apiErrorResponse(503, 'crawler_unreachable', {
        retryable: true,
      }),
    })
    await openDialog()

    button('クロールを起動')?.click()
    await flushPromises()

    expect(dialog()?.querySelector('[role="alert"]')?.textContent).toContain(
      'Crawler に接続できません',
    )
    expect(button('クロールを起動')).toBeUndefined()
    expect(button('再試行')?.disabled).toBe(false)
    button('再試行')?.click()
    await flushPromises()
    expect(stub.requests).toHaveLength(2)
  })

  it('開き直すと、指定と前回の失敗が消える', async () => {
    stub.routes({ 'POST /sources/demo-handbook/crawl-jobs': lockRefusals.heldCrawl() })
    const { wrapper } = await openDialog()
    button('クロールを起動')?.click()
    await flushPromises()
    expect(dialog()?.querySelector('[role="alert"]')).not.toBeNull()

    button('閉じる')?.click()
    await flushPromises()
    wrapper.findComponent(CrawlStartDialog).vm.open('demo-handbook')
    await flushPromises()

    expect(dialog()?.querySelector('[role="alert"]')).toBeNull()
    expect(button('クロールを起動')).toBeDefined()
  })

  it('再開を指定して拒否された後、別のソースで開くと、再開の指定はオフに戻る', async () => {
    stub.routes({ 'POST /sources/demo-handbook/crawl-jobs': lockRefusals.heldCrawl() })
    const resumeLabel = '中断したクロールがあれば途中から再開する'
    const { wrapper } = await openDialog()
    await check(resumeLabel)
    button('クロールを起動')?.click()
    await flushPromises()
    expect(stub.requests[0]?.bodyJson).toMatchObject({ resume_if_available: true })

    button('閉じる')?.click()
    await flushPromises()
    wrapper.findComponent(CrawlStartDialog).vm.open('demo-wiki')
    await flushPromises()

    expect(checkbox(resumeLabel)?.checked).toBe(false)
  })

  it('404 source_config_not_found: 「一覧を更新」を押すと、画面へ reload を通知する(再取得は画面の責務)', async () => {
    stub.routes({
      'POST /sources/demo-handbook/crawl-jobs': apiErrorResponse(404, 'source_config_not_found'),
    })
    const { wrapper } = await openDialog()
    button('クロールを起動')?.click()
    await flushPromises()

    button('一覧を更新')?.click()
    await flushPromises()

    expect(wrapper.findComponent(CrawlStartDialog).emitted('reload')).toHaveLength(1)
  })
})
