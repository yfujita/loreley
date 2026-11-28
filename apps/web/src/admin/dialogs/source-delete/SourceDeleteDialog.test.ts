// DLG-2(要入力確認)と削除の再実行(要確認・標準)の主要な状態。実ブラウザの挙動(フォーカス・背面クリック)は E2E。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import { jsonResponse, lockRefusals } from '../../../../tests/support/apiErrors'
import { useFetchStub } from '../../../../tests/support/fetchStub'
import { jobAccepted } from '../../../../tests/support/fixtures/jobs'
import { mountInLayout } from '../../../../tests/support/mount'
import { ROUTE_STUBS } from '../../../../tests/support/routeStubs'
import { useSnackbar } from '@/shared/ui/useSnackbar'

import SourceDeleteDialog from './SourceDeleteDialog.vue'
import SourceDeleteRerunDialog from './SourceDeleteRerunDialog.vue'

const stub = useFetchStub()
const DELETE_ROUTE = 'POST /sources/demo-handbook/delete-jobs'

const dialog = (testid: string) => document.querySelector<HTMLElement>(`[data-testid="${testid}"]`)
const isOpen = (testid: string) => dialog(testid)?.classList.contains('v-overlay--active') === true
const button = (testid: string, name: string) =>
  [...(dialog(testid)?.querySelectorAll('button') ?? [])].find(
    (b) => b.textContent?.trim() === name,
  )

async function typeIdentifier(value: string) {
  const input = dialog('dlg-source-delete')?.querySelector<HTMLInputElement>('input')
  if (input === null || input === undefined) throw new Error('入力欄がありません')
  input.value = value
  input.dispatchEvent(new Event('input', { bubbles: true }))
  await flushPromises()
  return input
}

async function openDelete(documentCount: number | null = 1284) {
  const mounted = await mountInLayout(SourceDeleteDialog, { routes: ROUTE_STUBS })
  mounted.wrapper
    .findComponent(SourceDeleteDialog)
    .vm.open({ sourceId: 'demo-handbook', documentCount })
  await flushPromises()
  return mounted
}

describe('SourceDeleteDialog(DLG-2。admin-view 7.8)', () => {
  it('見出しは識別子つき。影響の警告枠に登録文書数を出す。取得できないときは件数を書かない', async () => {
    const { wrapper } = await openDelete(1284)
    expect(dialog('dlg-source-delete')?.querySelector('h2')?.textContent).toBe(
      'データソース「demo-handbook」を削除',
    )
    expect(dialog('dlg-source-delete')?.textContent).toContain(
      '索引済みの文書(1,284 件)が検索から消えます。',
    )
    expect(dialog('dlg-source-delete')?.textContent).toContain('取り消せません')

    wrapper
      .findComponent(SourceDeleteDialog)
      .vm.open({ sourceId: 'demo-handbook', documentCount: null })
    await flushPromises()
    expect(dialog('dlg-source-delete')?.textContent).toContain('索引済みの文書が検索から消えます。')
  })

  it('識別子が完全一致するまで実行できない(理由を出す)。前後の空白は無視し、大文字小文字は区別する', async () => {
    await openDelete()

    expect(button('dlg-source-delete', 'データソースを削除')?.disabled).toBe(true)
    expect(dialog('dlg-source-delete')?.textContent).toContain('識別子を入力すると削除できます。')

    await typeIdentifier('Demo-Handbook')
    expect(button('dlg-source-delete', 'データソースを削除')?.disabled).toBe(true)
    expect(dialog('dlg-source-delete')?.textContent).toContain('識別子が一致しません')

    await typeIdentifier('  demo-handbook  ')
    expect(button('dlg-source-delete', 'データソースを削除')?.disabled).toBe(false)
    expect(dialog('dlg-source-delete')?.textContent).toContain('識別子が一致しました')
  })

  it('一致したら実行できる。受付(202)で閉じ、スナックバー(完了まで「削除中」)を出す。本文は送らない', async () => {
    stub.routes({ [DELETE_ROUTE]: jsonResponse(jobAccepted.sourceDelete(), 202) })
    await openDelete()
    await typeIdentifier('demo-handbook')

    button('dlg-source-delete', 'データソースを削除')?.click()
    await flushPromises()

    expect(stub.requests).toHaveLength(1)
    expect(stub.requests[0]?.bodyText).toBeNull()
    expect(isOpen('dlg-source-delete')).toBe(false)
    expect(useSnackbar().message.value?.text).toBe(
      'データソース「demo-handbook」の削除を受け付けました。完了まで「削除中」と表示されます。',
    )
  })

  it('Enter での送信も、一致するまで行わない(一致後は送る)', async () => {
    stub.routes({ [DELETE_ROUTE]: jsonResponse(jobAccepted.sourceDelete(), 202) })
    await openDelete()
    const input = await typeIdentifier('demo')

    input.form?.dispatchEvent(new Event('submit', { cancelable: true, bubbles: true }))
    await flushPromises()
    expect(stub.requests).toHaveLength(0)

    await typeIdentifier('demo-handbook')
    input.form?.dispatchEvent(new Event('submit', { cancelable: true, bubbles: true }))
    await flushPromises()
    expect(stub.requests).toHaveLength(1)
  })

  it('409 lock_held(別のジョブが実行中): 開いたまま内側にアラート。実行ボタンの代わりに「閉じる」。削除は実行されていない旨', async () => {
    stub.routes({ [DELETE_ROUTE]: lockRefusals.heldCrawl() })
    await openDelete()
    await typeIdentifier('demo-handbook')

    button('dlg-source-delete', 'データソースを削除')?.click()
    await flushPromises()

    const alert = dialog('dlg-source-delete')?.querySelector('[role="alert"]')
    expect(alert?.textContent).toContain('削除を受け付けられませんでした: 別のジョブが実行中です')
    expect(button('dlg-source-delete', 'データソースを削除')).toBeUndefined()
    expect(button('dlg-source-delete', '閉じる')).toBeDefined()
  })
})

describe('SourceDeleteRerunDialog(削除の再実行。jobs 2.10)', () => {
  it('要確認・標準。削除は取り消せない旨を示し、実行すると同じ EP-05 を呼ぶ', async () => {
    stub.routes({ [DELETE_ROUTE]: jsonResponse(jobAccepted.sourceDelete(), 202) })
    const { wrapper } = await mountInLayout(SourceDeleteRerunDialog, { routes: ROUTE_STUBS })
    wrapper.findComponent(SourceDeleteRerunDialog).vm.open('demo-handbook')
    await flushPromises()

    const testid = 'dlg-source-delete-rerun'
    expect(dialog(testid)?.querySelector('h2')?.textContent).toBe(
      'データソースの削除を再実行しますか',
    )
    expect(dialog(testid)?.textContent).toContain('削除は取り消せません')
    expect(dialog(testid)?.querySelector('.confirm-dialog__band')).toBeNull()

    button(testid, '削除を再実行')?.click()
    await flushPromises()

    expect(stub.requests.map((r) => `${r.method} ${r.pathname}`)).toEqual([
      'POST /api/admin/v1/sources/demo-handbook/delete-jobs',
    ])
    expect(isOpen(testid)).toBe(false)
    expect(useSnackbar().message.value?.text).toContain('削除の再実行を受け付けました')
  })
})
