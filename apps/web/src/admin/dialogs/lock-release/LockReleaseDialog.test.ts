// DLG-5(要確認・警告つき): 確認チェック・variant ごとの警告枠・released の扱い・解放できない理由。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import { jsonResponse, lockRefusals } from '../../../../tests/support/apiErrors'
import { useFetchStub } from '../../../../tests/support/fetchStub'
import { releaseLockResponses } from '../../../../tests/support/fixtures/jobs'
import { mountInLayout } from '../../../../tests/support/mount'
import { ROUTE_STUBS } from '../../../../tests/support/routeStubs'
import { useSnackbar } from '@/shared/ui/useSnackbar'

import LockReleaseDialog, { type LockReleaseTarget } from './LockReleaseDialog.vue'

const stub = useFetchStub()
const RELEASE_ROUTE = 'DELETE /sources/demo-handbook/lock'
const TESTID = 'dlg-lock-release'

const dialog = () => document.querySelector<HTMLElement>(`[data-testid="${TESTID}"]`)
const isOpen = () => dialog()?.classList.contains('v-overlay--active') === true
const button = (name: string) =>
  [...(dialog()?.querySelectorAll('button') ?? [])].find((b) => b.textContent?.trim() === name)

const ORPHAN: LockReleaseTarget = { sourceId: 'demo-handbook', variant: 'orphan' }
const LEASE_EXPIRED: LockReleaseTarget = {
  sourceId: 'demo-handbook',
  variant: 'lease-expired',
  job: { jobId: 'job-stalled', leaseExpiresAt: '2026-11-19T02:10:00.000Z' },
}

async function openRelease(target: LockReleaseTarget) {
  const mounted = await mountInLayout(LockReleaseDialog, { routes: ROUTE_STUBS })
  mounted.wrapper.findComponent(LockReleaseDialog).vm.open(target)
  await flushPromises()
  return mounted
}

async function confirmAndRelease() {
  dialog()?.querySelector<HTMLInputElement>('input[type="checkbox"]')?.click()
  await flushPromises()
  button('ロックを解放')?.click()
  await flushPromises()
}

describe('LockReleaseDialog(DLG-5。sources 1.5・jobs 2.10)', () => {
  it('確認チェックまで解放できない(理由を出す)。warning の帯・ボタン', async () => {
    await openRelease(ORPHAN)

    expect(button('ロックを解放')?.disabled).toBe(true)
    expect(dialog()?.textContent).toContain('確認にチェックすると解放できます。')
    expect(dialog()?.querySelector('.confirm-dialog--warning')).not.toBeNull()

    dialog()?.querySelector<HTMLInputElement>('input[type="checkbox"]')?.click()
    await flushPromises()
    expect(button('ロックを解放')?.disabled).toBe(false)
  })

  it('孤児ロック版: ジョブの状態は変わらず、ジョブは起動されない旨', async () => {
    await openRelease(ORPHAN)

    expect(dialog()?.textContent).toContain('動いているジョブのないロックが残っています')
    expect(dialog()?.textContent).toContain('ジョブの状態は変わりません')
    expect(dialog()?.textContent).toContain('ジョブは起動されません')
  })

  it('リース切れのジョブ版: ジョブ ID・リース期限と、「失敗(ロック解放済み)」になる旨。期限が読めないときは日時を書かない', async () => {
    const { wrapper } = await openRelease(LEASE_EXPIRED)
    expect(dialog()?.textContent).toContain('job-stalled')
    expect(dialog()?.textContent).toContain('リース期限(2026-11-19 11:10)を過ぎて止まっています')
    expect(dialog()?.textContent).toContain('ジョブは「失敗(ロック解放済み)」になります')

    // 開き直す(同じダイアログのインスタンス)
    wrapper
      .findComponent(LockReleaseDialog)
      .vm.open({ ...LEASE_EXPIRED, job: { jobId: 'job-stalled', leaseExpiresAt: null } })
    await flushPromises()
    expect(dialog()?.textContent).toContain('は、リース期限を過ぎて止まっています。')
  })

  it('released=true: 閉じて、スナックバー「ロックを解放しました」', async () => {
    stub.routes({ [RELEASE_ROUTE]: jsonResponse(releaseLockResponses.released()) })
    await openRelease(ORPHAN)

    await confirmAndRelease()

    expect(stub.requests[0]?.bodyText).toBeNull()
    expect(isOpen()).toBe(false)
    expect(useSnackbar().message.value?.text).toBe('ロックを解放しました')
  })

  it('released=false: 成功の文言にしない。閉じず、info のアラート「解放するロックがありませんでした」。スナックバーなし', async () => {
    stub.routes({ [RELEASE_ROUTE]: jsonResponse(releaseLockResponses.notReleased()) })
    await openRelease(LEASE_EXPIRED)

    await confirmAndRelease()

    expect(isOpen()).toBe(true)
    expect(dialog()?.querySelector('[role="alert"]')?.textContent).toContain(
      '解放するロックがありませんでした',
    )
    expect(useSnackbar().message.value).toBeNull()
    expect(button('ロックを解放')).toBeUndefined()
    expect(button('閉じる')).toBeDefined()
  })

  it('409 lock_in_use: 開いたまま、解放できない理由を内側のアラートに出す(スナックバーなし)', async () => {
    stub.routes({ [RELEASE_ROUTE]: lockRefusals.releaseInUseRunning() })
    await openRelease(LEASE_EXPIRED)

    await confirmAndRelease()

    expect(isOpen()).toBe(true)
    expect(dialog()?.querySelector('[role="alert"]')?.textContent).toContain(
      '解放できませんでした: ジョブが実行中です',
    )
    expect(useSnackbar().message.value).toBeNull()
  })
})
