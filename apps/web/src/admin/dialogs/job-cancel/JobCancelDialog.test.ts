// DLG-3 の主要な振る舞い: 実行待ち・実行中の説明、200・202 の通知、409 job_already_finished(成功扱い)、拒否の「閉じる」。
// フォーカスの閉じ込め・復帰・結果不明の見え方など、実ブラウザの挙動は tests/e2e/admin/jobs/、
// 拒否の組み立ては refusal.test.ts が担う(重複して持たない)。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import { useSnackbar } from '@/shared/ui/useSnackbar'

import { apiErrorResponse, jsonResponse } from '../../../../tests/support/admin/apiErrors'
import { useFetchStub } from '../../../../tests/support/admin/fetchStub'
import { cancelJobResponses } from '../../../../tests/support/admin/fixtures/jobs'
import { mountInLayout } from '../../../../tests/support/admin/mount'
import { ROUTE_STUBS } from '../../../../tests/support/admin/routeStubs'

import JobCancelDialog, { type JobCancelTarget } from './JobCancelDialog.vue'

const stub = useFetchStub()
const CANCEL = 'POST /jobs/job-3/cancel'

const RUNNING: JobCancelTarget = { jobId: 'job-3', sourceId: 'demo-handbook', status: 'running' }
const QUEUED: JobCancelTarget = { ...RUNNING, status: 'queued' }

async function openCancel(target: JobCancelTarget = RUNNING) {
  const mounted = await mountInLayout(JobCancelDialog, { routes: ROUTE_STUBS })
  mounted.wrapper.findComponent(JobCancelDialog).vm.open(target)
  await flushPromises()
  return mounted
}

const dialog = () => document.querySelector<HTMLElement>('[data-testid="dlg-job-cancel"]')
const isOpen = () => dialog()?.classList.contains('v-overlay--active') === true
const button = (name: string) =>
  [...(dialog()?.querySelectorAll('button') ?? [])].find((b) => b.textContent?.trim() === name)

describe('JobCancelDialog(DLG-3。要確認・標準)', () => {
  it('実行中: 取消要求が受け付けられた後、次の確認点で止まる旨。実行ボタンは「取消を要求」', async () => {
    await openCancel(RUNNING)

    expect(dialog()?.textContent).toContain('実行中のジョブ')
    expect(dialog()?.textContent).toContain('job-3')
    expect(dialog()?.textContent).toContain('demo-handbook')
    expect(dialog()?.textContent).toContain('次の確認点で止まります')
    expect(dialog()?.textContent).not.toContain('すぐに取消されます')
    expect(button('取消を要求')?.disabled).toBe(false)
    // 要確認・標準(警告の帯・確認チェックなし)
    expect(dialog()?.querySelector('.confirm-dialog--warning')).toBeNull()
    expect(dialog()?.querySelector('input[type="checkbox"]')).toBeNull()
  })

  it('実行待ち: すぐに取消される旨', async () => {
    await openCancel(QUEUED)

    expect(dialog()?.textContent).toContain('実行待ちのジョブ')
    expect(dialog()?.textContent).toContain('すぐに取消されます')
    expect(dialog()?.textContent).not.toContain('次の確認点')
  })

  it('202(要求を受け付けた): 閉じて、スナックバー「取消を要求しました。完了はこの画面の状態で確認してください」。本文なしで 1 回だけ送る', async () => {
    stub.routes({ [CANCEL]: jsonResponse(cancelJobResponses.requested(), 202) })
    await openCancel()

    button('取消を要求')?.click()
    await flushPromises()

    expect(isOpen()).toBe(false)
    expect(useSnackbar().message.value?.text).toBe(
      '取消を要求しました。完了はこの画面の状態で確認してください',
    )
    expect(stub.requests).toHaveLength(1)
    expect(stub.requests[0]).toMatchObject({
      method: 'POST',
      pathname: '/api/admin/v1/jobs/job-3/cancel',
    })
    expect(stub.requests[0]?.bodyText).toBeNull()
  })

  it('200(取り消した): スナックバー「取消しました」', async () => {
    stub.routes({ [CANCEL]: jsonResponse(cancelJobResponses.cancelled()) })
    await openCancel(QUEUED)

    button('取消を要求')?.click()
    await flushPromises()

    expect(isOpen()).toBe(false)
    expect(useSnackbar().message.value?.text).toBe('取消しました')
  })

  it('409 job_already_finished は成功として扱う: 閉じて、終端の状態を添えたスナックバー。エラーのアラートは出さない', async () => {
    stub.routes({
      [CANCEL]: apiErrorResponse(409, 'job_already_finished', { details: { status: 'succeeded' } }),
    })
    await openCancel()

    button('取消を要求')?.click()
    await flushPromises()

    expect(isOpen()).toBe(false)
    expect(useSnackbar().message.value?.text).toBe('ジョブはすでに終了しています(状態: 成功)')
  })

  it('409 job_not_cancellable: 開いたまま error のアラート。実行ボタンを「閉じる」に置き換える(再試行を出さない)', async () => {
    stub.routes({ [CANCEL]: apiErrorResponse(409, 'job_not_cancellable') })
    await openCancel()

    button('取消を要求')?.click()
    await flushPromises()

    expect(dialog()?.querySelector('[role="alert"]')?.textContent).toContain('取消できない状態です')
    expect(button('取消を要求')).toBeUndefined()
    expect(button('再試行')).toBeUndefined()
    expect(button('閉じる')).toBeDefined()
    expect(useSnackbar().message.value).toBeNull()
  })

  it('最新の状態を取得(reload)の導線は、画面へ reload を通知する', async () => {
    stub.routes({ [CANCEL]: apiErrorResponse(404, 'job_not_found') })
    const { wrapper } = await openCancel()
    button('取消を要求')?.click()
    await flushPromises()

    button('最新の状態を取得')?.click()
    await flushPromises()

    expect(wrapper.findComponent(JobCancelDialog).emitted('reload')).toHaveLength(1)
  })

  it('開き直すと、前回の失敗が消え、対象が切り替わる', async () => {
    stub.routes({ [CANCEL]: apiErrorResponse(409, 'job_not_cancellable') })
    const { wrapper } = await openCancel()
    button('取消を要求')?.click()
    await flushPromises()
    button('閉じる')?.click()
    await flushPromises()

    wrapper.findComponent(JobCancelDialog).vm.open(QUEUED)
    await flushPromises()

    expect(dialog()?.querySelector('[role="alert"]')).toBeNull()
    expect(dialog()?.textContent).toContain('実行待ちのジョブ')
  })
})
