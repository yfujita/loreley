// DLG-2(要入力確認)と削除の再実行(要確認・標準)の主要な状態。実ブラウザの挙動(フォーカス・背面クリック)は E2E。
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
})

// 受付(202)・フォーカスは tests/e2e/sources.spec.ts。ここは、失敗のときに実行ボタンが消える(再実行・再送を出さない)ことを守る。
describe('SourceDeleteRerunDialog(削除の再実行。jobs 2.10)', () => {
  const testid = 'dlg-source-delete-rerun'

  async function openRerunAndRun(response: ReturnType<typeof jsonResponse>) {
    stub.routes({ [DELETE_ROUTE]: response })
    const { wrapper } = await mountInLayout(SourceDeleteRerunDialog, { routes: ROUTE_STUBS })
    wrapper.findComponent(SourceDeleteRerunDialog).vm.open('demo-handbook')
    await flushPromises()
    expect(dialog(testid)?.querySelector('.confirm-dialog__band')).toBeNull()
    button(testid, '削除を再実行')?.click()
    await flushPromises()
  }

  it('結果不明(通信断): 「操作が実行されたか確認できません」を出し、実行ボタンを外す。送るのは 1 回だけ', async () => {
    await openRerunAndRun(networkErrorResponse())

    expect(dialog(testid)?.querySelector('[role="alert"]')?.textContent).toContain(
      '操作が実行されたか確認できません',
    )
    expect(button(testid, '削除を再実行')).toBeUndefined()
    expect(button(testid, '閉じる')).toBeDefined()
    expect(stub.requests).toHaveLength(1)
  })

  it.each([
    ['lock_held', lockRefusals.heldCrawl()],
    ['maintenance_enabled', apiErrorResponse(409, 'maintenance_enabled')],
  ])('拒否(%s): 開いたまま内側にアラートを出し、実行ボタンを外す', async (_name, response) => {
    await openRerunAndRun(response)

    expect(dialog(testid)?.querySelector('[role="alert"]')).not.toBeNull()
    expect(isOpen(testid)).toBe(true)
    expect(button(testid, '削除を再実行')).toBeUndefined()
  })
})
