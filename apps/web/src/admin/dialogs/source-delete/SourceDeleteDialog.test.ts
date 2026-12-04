// DLG-2(要入力確認)と削除の再実行(要確認・標準)の主要な状態。実ブラウザの挙動(フォーカス・背面クリック)は E2E。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'

import {
  apiErrorResponse,
  jsonResponse,
  lockRefusals,
  networkErrorResponse,
} from '../../../../tests/support/admin/apiErrors'
import { useFetchStub } from '../../../../tests/support/admin/fetchStub'
import { jobAccepted } from '../../../../tests/support/admin/fixtures/jobs'
import { sourceDetails } from '../../../../tests/support/admin/fixtures/sources'
import type { SourceDetailResponse } from '@/admin/api'
import { mountInLayout } from '../../../../tests/support/admin/mount'
import { ROUTE_STUBS } from '../../../../tests/support/admin/routeStubs'

import SourceDeleteDialog from './SourceDeleteDialog.vue'
import SourceDeleteRerunDialog from './SourceDeleteRerunDialog.vue'

const stub = useFetchStub()
const DELETE_ROUTE = 'POST /sources/demo-handbook/delete-jobs'
const TARGET = { sourceId: 'demo-handbook', jobId: 'job-del' }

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

  it('実行すると rerun_of を付けずに送る(初回の削除。サーバーは再実行の検証をしない)', async () => {
    stub.routes({ [DELETE_ROUTE]: jsonResponse(jobAccepted.sourceDelete(), 202) })
    await openDelete()
    await typeIdentifier('demo-handbook')

    button('dlg-source-delete', 'データソースを削除')?.click()
    await flushPromises()

    expect(stub.requests).toHaveLength(1)
    expect(stub.requests[0]?.search).toBe('')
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

// 受付(202)・フォーカスは tests/e2e/admin/sources/。ここは、失敗のときに実行ボタンが消える(再実行・再送を出さない)ことを守る。
describe('SourceDeleteRerunDialog(削除の再実行。jobs 2.10)', () => {
  const testid = 'dlg-source-delete-rerun'

  async function openRerunAndRun(response: ReturnType<typeof jsonResponse>) {
    stub.routes({ [DELETE_ROUTE]: response })
    const mounted = await mountInLayout(SourceDeleteRerunDialog, { routes: ROUTE_STUBS })
    mounted.wrapper.findComponent(SourceDeleteRerunDialog).vm.open(TARGET)
    await flushPromises()
    expect(dialog(testid)?.querySelector('.confirm-dialog__band')).toBeNull()
    button(testid, '削除を再実行')?.click()
    await flushPromises()
    return mounted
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

  it('実行すると、再実行する削除ジョブの ID を rerun_of で送る(S1・S2 は確認を取り直さず、そのまま送る)', async () => {
    await openRerunAndRun(jsonResponse(jobAccepted.sourceDelete(), 202))

    expect(stub.requests).toHaveLength(1)
    expect(stub.requests[0]?.method).toBe('POST')
    expect(stub.requests[0]?.pathname).toBe('/api/admin/v1/sources/demo-handbook/delete-jobs')
    expect(stub.requests[0]?.search).toBe('?rerun_of=job-del')
    expect(isOpen(testid)).toBe(false)
  })

  it('409 delete_rerun_not_allowed: 状態が変わった旨と「再読み込み」だけを出す。実行ボタン・再試行は外す', async () => {
    const { wrapper } = await openRerunAndRun(apiErrorResponse(409, 'delete_rerun_not_allowed'))

    const alert = dialog(testid)?.querySelector('[role="alert"]')
    expect(alert?.textContent).toContain('削除を受け付けられませんでした: 状態が変わっています')
    expect(alert?.textContent).toContain(
      'データソースの状態が変わったため、この削除ジョブは再実行できません。再読み込みして、最新の状態を確認してください。',
    )
    expect(alert?.textContent).toContain('削除は実行されていません。')
    expect(alert?.textContent).not.toContain('code:')
    expect(
      [...(alert?.querySelectorAll('button, a') ?? [])].map((e) => e.textContent?.trim()),
    ).toEqual(['再読み込み'])
    expect(isOpen(testid)).toBe(true)
    expect(button(testid, '削除を再実行')).toBeUndefined()
    expect(button(testid, '再試行')).toBeUndefined()
    expect(button(testid, '閉じる')).toBeDefined()
    expect(stub.requests).toHaveLength(1)

    button(testid, '再読み込み')?.click()
    await flushPromises()
    expect(wrapper.findComponent(SourceDeleteRerunDialog).emitted('reload')).toHaveLength(1)
  })

  it('503 unavailable(状態を読めない): 削除は実行されていない一時的な障害として、「再試行」で送り直せる', async () => {
    await openRerunAndRun(apiErrorResponse(503, 'unavailable', { retryable: true }))

    expect(dialog(testid)?.querySelector('[role="alert"]')).not.toBeNull()
    expect(dialog(testid)?.textContent).not.toContain('状態が変わっています')
    expect(button(testid, '再試行')).toBeDefined()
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

// J2 から開くときだけ、実行ボタンを押した時点で現在のデータソースを取り直して確かめる(S1・S2 から開くときは確かめない)。
describe('SourceDeleteRerunDialog: J2 から開いたときの実行直前の再確認', () => {
  const testid = 'dlg-source-delete-rerun'
  const alertText = () => dialog(testid)?.querySelector('[role="alert"]')?.textContent ?? ''

  async function openFromJ2(fetchLatestSource: (id: string) => Promise<SourceDetailResponse>) {
    stub.routes({ [DELETE_ROUTE]: jsonResponse(jobAccepted.sourceDelete(), 202) })
    const { wrapper } = await mountInLayout(SourceDeleteRerunDialog, { routes: ROUTE_STUBS })
    wrapper.findComponent(SourceDeleteRerunDialog).vm.open(TARGET, fetchLatestSource)
    await flushPromises()
    button(testid, '削除を再実行')?.click()
    await flushPromises()
  }

  it('削除中で、削除ジョブがこのジョブかつ失敗: データソース ID を渡して取り直し、そのあとで送る', async () => {
    const fetchLatestSource = vi.fn(async () => sourceDetails.deletingFailed('job-del'))

    await openFromJ2(fetchLatestSource)

    expect(fetchLatestSource).toHaveBeenCalledTimes(1)
    expect(fetchLatestSource).toHaveBeenCalledWith('demo-handbook')
    expect(stub.requests).toHaveLength(1)
    expect(stub.requests[0]?.search).toBe('?rerun_of=job-del')
    expect(isOpen(testid)).toBe(false)
  })

  it('precheck を通ったあとで状態が変わり、サーバーが 409: 取り直しは 1 回だけ。送ったあとの 409 として「再読み込み」だけを出す', async () => {
    const fetchLatestSource = vi.fn(async () => sourceDetails.deletingFailed('job-del'))
    stub.routes({ [DELETE_ROUTE]: apiErrorResponse(409, 'delete_rerun_not_allowed') })
    const { wrapper } = await mountInLayout(SourceDeleteRerunDialog, { routes: ROUTE_STUBS })
    wrapper.findComponent(SourceDeleteRerunDialog).vm.open(TARGET, fetchLatestSource)
    await flushPromises()

    button(testid, '削除を再実行')?.click()
    await flushPromises()

    expect(fetchLatestSource).toHaveBeenCalledTimes(1)
    expect(stub.requests).toHaveLength(1)
    expect(stub.requests[0]?.search).toBe('?rerun_of=job-del')
    expect(alertText()).toContain('削除を受け付けられませんでした: 状態が変わっています')
    expect(alertText()).toContain('削除は実行されていません。')
    expect(alertText()).not.toContain('何も送っていません')
    expect(button(testid, '再読み込み')).toBeDefined()
    expect(button(testid, '削除を再実行')).toBeUndefined()
    expect(button(testid, '再試行')).toBeUndefined()
    expect(isOpen(testid)).toBe(true)
  })

  it.each([
    ['再登録されて active', sourceDetails.normal()],
    ['別の削除ジョブが delete_job', sourceDetails.deletingFailed('job-del-newer')],
    [
      'このジョブだが失敗していない(実行中)',
      {
        ...sourceDetails.deleting(),
        delete_job: { ...sourceDetails.deleting().delete_job!, job_id: 'job-del' },
      },
    ],
    ['status が読めない', { ...sourceDetails.deletingFailed('job-del'), status: null }],
  ])(
    '現在のデータソースが条件を満たさない(%s): 送らず、理由と詳細への導線を出す。「閉じる」だけ',
    async (_name, latest) => {
      await openFromJ2(async () => latest)

      expect(stub.requests).toEqual([])
      expect(isOpen(testid)).toBe(true)
      expect(alertText()).toContain('削除を受け付けられませんでした: 状態が変わっています')
      expect(alertText()).toContain('別の削除ジョブが記録されています')
      expect(alertText()).toContain('何も送っていません')
      expect(dialog(testid)?.querySelector('[role="alert"] a')?.textContent).toContain(
        'データソースの詳細で確認',
      )
      expect(button(testid, '削除を再実行')).toBeUndefined()
      expect(button(testid, '再試行')).toBeUndefined()
      expect(button(testid, '閉じる')).toBeDefined()
    },
  )

  it('取得が 404(削除済み): 送らない。削除済みの旨。詳細への導線も再試行も出さない', async () => {
    await openFromJ2(() =>
      Promise.reject({
        kind: 'api',
        status: 404,
        code: 'source_config_not_found',
        retryable: false,
        outcomeUnknown: false,
      }),
    )

    expect(stub.requests).toEqual([])
    expect(alertText()).toContain('データソースは既に削除されています。')
    expect(dialog(testid)?.querySelector('[role="alert"] a')).toBeNull()
    expect(button(testid, '再試行')).toBeUndefined()
  })

  it('取得に失敗(通信断): 送らない。「再試行」で取り直し、成功したら送る', async () => {
    const fetchLatestSource = vi
      .fn<(id: string) => Promise<SourceDetailResponse>>()
      .mockRejectedValueOnce({ kind: 'network' })
      .mockResolvedValueOnce(sourceDetails.deletingFailed('job-del'))

    await openFromJ2(fetchLatestSource)

    expect(stub.requests).toEqual([])
    expect(alertText()).toContain('最新の状態を確認できません')
    expect(button(testid, '削除を再実行')).toBeUndefined()

    button(testid, '再試行')?.click()
    await flushPromises()

    expect(fetchLatestSource).toHaveBeenCalledTimes(2)
    expect(stub.requests).toHaveLength(1)
    expect(isOpen(testid)).toBe(false)
  })

  it('S1・S2 から開く(確認を渡さない): 取り直さず、そのまま送る。前回の J2 の確認を引き継がない', async () => {
    stub.routes({ [DELETE_ROUTE]: jsonResponse(jobAccepted.sourceDelete(), 202) })
    const fetchLatestSource = vi.fn(async () => sourceDetails.normal())
    const { wrapper } = await mountInLayout(SourceDeleteRerunDialog, { routes: ROUTE_STUBS })
    const vm = wrapper.findComponent(SourceDeleteRerunDialog).vm
    vm.open(TARGET, fetchLatestSource)
    await flushPromises()

    vm.open(TARGET)
    await flushPromises()
    button(testid, '削除を再実行')?.click()
    await flushPromises()

    expect(fetchLatestSource).not.toHaveBeenCalled()
    expect(stub.requests).toHaveLength(1)
  })
})
