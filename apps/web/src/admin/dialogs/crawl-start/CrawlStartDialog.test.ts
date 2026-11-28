// DLG-1 の主要な状態(管理操作の安全性): 起動オプションと水準・送る本文・受付・拒否・結果不明。
// フォーカスの閉じ込め・復帰など、実ブラウザの挙動は E2E(tests/e2e/sources.spec.ts)。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import {
  apiErrorResponse,
  jsonResponse,
  lockRefusals,
  networkErrorResponse,
} from '../../../../tests/support/apiErrors'
import { useFetchStub } from '../../../../tests/support/fetchStub'
import { jobAccepted } from '../../../../tests/support/fixtures/jobs'
import { mountInLayout } from '../../../../tests/support/mount'
import { ROUTE_STUBS } from '../../../../tests/support/routeStubs'
import { useSnackbar } from '@/shared/ui/useSnackbar'

import CrawlStartDialog from './CrawlStartDialog.vue'

const stub = useFetchStub()

async function openDialog() {
  const mounted = await mountInLayout(CrawlStartDialog, { routes: ROUTE_STUBS })
  mounted.wrapper.findComponent(CrawlStartDialog).vm.open('demo-handbook')
  await flushPromises()
  return mounted
}

const dialog = () => document.querySelector<HTMLElement>('[data-testid="dlg-crawl-start"]')
// 閉じても、退場の遷移が終わるまで要素は残る。開いているかは、オーバーレイの active で見る。
const isOpen = () => dialog()?.classList.contains('v-overlay--active') === true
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

describe('CrawlStartDialog(DLG-1。admin-view 7.6・7.7)', () => {
  it('指定なし: 要確認・標準。両方 false を明示した本文で POST し、受付でスナックバー(ジョブ ID・ジョブを表示)を出して閉じる', async () => {
    stub.routes({
      'POST /sources/demo-handbook/crawl-jobs': jsonResponse(jobAccepted.crawl(), 202),
    })
    await openDialog()

    expect(dialog()?.querySelector('.confirm-dialog__band')).toBeNull()
    expect(button('クロールを起動')?.disabled).toBe(false)

    button('クロールを起動')?.click()
    await flushPromises()

    expect(stub.requests).toHaveLength(1)
    expect(stub.requests[0]).toMatchObject({
      method: 'POST',
      bodyJson: { force_delete: false, rewrite_mode: false },
    })
    expect(isOpen()).toBe(false)
    expect(useSnackbar().message.value).toMatchObject({
      text: 'クロールを受け付けました(ジョブ ID: job-20261122T020000Z-cccc0003)',
      action: { label: 'ジョブを表示' },
    })
  })

  it('強制削除モード: 確認チェックまで実行不可(理由を出す)。チェックすると danger のボタンで、force_delete=true を送る', async () => {
    stub.routes({
      'POST /sources/demo-handbook/crawl-jobs': jsonResponse(jobAccepted.crawl(), 202),
    })
    await openDialog()

    await check('強制削除モード')

    expect(button('強制削除モードで起動')?.disabled).toBe(true)
    expect(dialog()?.textContent).toContain('確認にチェックすると起動できます。')
    expect(dialog()?.textContent).toContain('削除された文書は検索から消え、元に戻せません。')
    expect(dialog()?.querySelector('.confirm-dialog--error')).not.toBeNull()

    await check('割合ルールを無視して削除されることを理解しました')
    expect(button('強制削除モードで起動')?.disabled).toBe(false)
    button('強制削除モードで起動')?.click()
    await flushPromises()

    expect(stub.requests[0]?.bodyJson).toEqual({ force_delete: true, rewrite_mode: false })
  })

  it('オプションをオフにすると確認も外れ、オンにし直すとまた確認が要る', async () => {
    await openDialog()

    await check('再書き込みモード')
    await check('上記を確認しました')
    await check('再書き込みモード')
    await check('再書き込みモード')

    expect(button('再書き込みモードで起動')?.disabled).toBe(true)
  })

  it('409 lock_held: 開いたまま内側に error のアラート(消えない)。指定が反映されていない旨・既存ジョブ・実行ボタンの代わりに「閉じる」', async () => {
    stub.routes({ 'POST /sources/demo-handbook/crawl-jobs': lockRefusals.heldCrawl() })
    await openDialog()
    await check('強制削除モード')
    await check('割合ルールを無視して削除されることを理解しました')

    button('強制削除モードで起動')?.click()
    await flushPromises()

    const alert = dialog()?.querySelector('[role="alert"]')
    expect(alert?.textContent).toContain('起動できませんでした: 別のジョブが実行中です')
    expect(alert?.textContent).toContain('指定した強制削除モードは反映されていません。')
    expect(alert?.textContent).toContain('ジョブを表示')
    expect(button('強制削除モードで起動')).toBeUndefined()
    expect(button('閉じる')).toBeDefined()
    expect(useSnackbar().message.value).toBeNull()
  })

  it('503 crawler_unreachable: 実行ボタンを再試行として残す。再度押せば、もう一度送る', async () => {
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
    expect(button('クロールを起動')?.disabled).toBe(false)
    button('クロールを起動')?.click()
    await flushPromises()
    expect(stub.requests).toHaveLength(2)
  })

  it('結果不明(通信断): 再試行を出さず、状態を確認する導線(ジョブ一覧・データソースの詳細)を出す', async () => {
    stub.routes({ 'POST /sources/demo-handbook/crawl-jobs': networkErrorResponse() })
    await openDialog()

    button('クロールを起動')?.click()
    await flushPromises()

    const alert = dialog()?.querySelector('[role="alert"]')
    expect(alert?.textContent).toContain('操作が実行されたか確認できません')
    expect(alert?.textContent).toContain('ジョブ一覧で確認')
    expect(button('クロールを起動')).toBeUndefined()
    expect(stub.requests).toHaveLength(1)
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
})
