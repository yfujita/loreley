// DLG-4 の主要な振る舞い: 引き継ぐ指定の提示(読み取り専用・null は「記録なし」)・水準と確認・送る本文(null は false)・
// 成功で新しいジョブの J2 へ移動・拒否。フォーカス・結果不明の見え方などの実ブラウザの挙動は tests/e2e/jobs.spec.ts、
// 拒否の組み立ては refusal.test.ts、水準の決定は rerunOptions.test.ts が担う(重複して持たない)。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'

import { lockRefusals } from '../../../../tests/support/apiErrors'
import { useFetchStub } from '../../../../tests/support/fetchStub'
import { jobAccepted } from '../../../../tests/support/fixtures/jobs'
import { mountInLayout } from '../../../../tests/support/mount'
import { ROUTE_STUBS } from '../../../../tests/support/routeStubs'
import { jsonResponse } from '../../../../tests/support/apiErrors'

import JobRerunDialog, { type JobRerunTarget } from './JobRerunDialog.vue'

const stub = useFetchStub()
const CRAWL = 'POST /sources/demo-handbook/crawl-jobs'

const target = (overrides: Partial<JobRerunTarget> = {}): JobRerunTarget => ({
  jobId: 'job-5',
  sourceId: 'demo-handbook',
  forceDelete: false,
  rewriteMode: false,
  ...overrides,
})

async function openRerun(next: JobRerunTarget = target()) {
  const mounted = await mountInLayout(JobRerunDialog, { routes: ROUTE_STUBS })
  mounted.wrapper.findComponent(JobRerunDialog).vm.open(next)
  await flushPromises()
  return mounted
}

// 前のテストで閉じたダイアログが、退場の遷移の間 body に残ることがある。今開いている(最後に足された)ものを使う。
const dialog = () =>
  [...document.querySelectorAll<HTMLElement>('[data-testid="dlg-job-rerun"]')].at(-1) ?? null
const isOpen = () => dialog()?.classList.contains('v-overlay--active') === true
const button = (name: string) =>
  [...(dialog()?.querySelectorAll('button') ?? [])].find((b) => b.textContent?.trim() === name)
const confirmCheck = () => dialog()?.querySelector<HTMLInputElement>('input[type="checkbox"]')

describe('JobRerunDialog(DLG-4)', () => {
  it('どちらも「なし」: 要確認・標準。確認チェックなし。実行ボタンは「同じ指定で再実行」。本文は両方 false を明示して送る', async () => {
    stub.routes({ [CRAWL]: jsonResponse(jobAccepted.crawl(), 202) })
    await openRerun()

    expect(dialog()?.textContent).toContain('job-5')
    expect(dialog()?.textContent).toContain('同じ指定で新しいジョブとして起動します')
    expect(confirmCheck()).toBeNull()
    expect(dialog()?.querySelector('.confirm-dialog--warning')).toBeNull()
    expect(button('同じ指定で再実行')?.disabled).toBe(false)

    button('同じ指定で再実行')?.click()
    await flushPromises()

    expect(stub.requests).toHaveLength(1)
    expect(stub.requests[0]?.bodyJson).toEqual({ force_delete: false, rewrite_mode: false })
  })

  it('引き継ぐ指定は読み取り専用で提示する(ダイアログ内で外せる入力はない)', async () => {
    await openRerun(target({ forceDelete: false, rewriteMode: true }))

    const text = dialog()?.textContent ?? ''
    expect(text).toContain('引き継ぐ指定')
    expect(text).toMatch(/強制削除モード:\s*なし/)
    expect(text).toMatch(/再書き込みモード:\s*あり/)
    // チェックボックスは「確認」の 1 つだけ(指定のオン・オフではない)
    expect(dialog()?.querySelectorAll('input[type="checkbox"]')).toHaveLength(1)
  })

  it('指定が null(記録なし): 「記録なし(なしとして実行)」と表示し、両方 false で送る。強制削除を推測で付けない', async () => {
    stub.routes({ [CRAWL]: jsonResponse(jobAccepted.crawl(), 202) })
    await openRerun(target({ forceDelete: null, rewriteMode: null }))

    expect(dialog()?.textContent?.match(/記録なし\(なしとして実行\)/g)).toHaveLength(2)
    expect(confirmCheck()).toBeNull()
    expect(dialog()?.querySelector('.confirm-dialog--warning')).toBeNull()

    button('同じ指定で再実行')?.click()
    await flushPromises()

    expect(stub.requests[0]?.bodyJson).toEqual({ force_delete: false, rewrite_mode: false })
  })

  it('強制削除あり: 要確認・警告つき(赤)。影響の警告枠と、確認チェック。確認するまで実行できない(理由を出す)', async () => {
    stub.routes({ [CRAWL]: jsonResponse(jobAccepted.crawl({ force_delete: true }), 202) })
    await openRerun(target({ forceDelete: true, rewriteMode: false }))

    expect(dialog()?.querySelector('.confirm-dialog--error')).not.toBeNull()
    expect(dialog()?.textContent).toContain('削除対象が割合のしきい値を超えていても削除されます。')
    expect(button('同じ指定で再実行')?.disabled).toBe(true)
    expect(dialog()?.textContent).toContain('確認にチェックすると再実行できます。')

    confirmCheck()?.click()
    await flushPromises()
    expect(button('同じ指定で再実行')?.disabled).toBe(false)

    button('同じ指定で再実行')?.click()
    await flushPromises()
    expect(stub.requests[0]?.bodyJson).toEqual({ force_delete: true, rewrite_mode: false })
  })

  it('再書き込みのみ: 警告つき(琥珀)。再書き込みの警告枠だけを出す', async () => {
    await openRerun(target({ forceDelete: false, rewriteMode: true }))

    expect(dialog()?.querySelector('.confirm-dialog--warning')).not.toBeNull()
    expect(dialog()?.textContent).toContain('全文書を書き直すため、時間がかかります。')
    expect(dialog()?.textContent).not.toContain('削除対象が割合のしきい値を超えていても')
  })

  it('202: 閉じて、新しいジョブの J2 へ移動する(J1 には戻らない)', async () => {
    stub.routes({ [CRAWL]: jsonResponse(jobAccepted.crawl(), 202) })
    const { router } = await openRerun()

    button('同じ指定で再実行')?.click()
    await flushPromises()

    expect(isOpen()).toBe(false)
    await vi.waitFor(() =>
      expect(router.currentRoute.value.fullPath).toBe('/jobs/job-20261122T020000Z-cccc0003'),
    )
  })

  it('409 lock_held: 移動せず、開いたまま error のアラート。引き継ぐ指定が反映されていない旨。「閉じる」だけ', async () => {
    stub.routes({ [CRAWL]: lockRefusals.heldCrawl() })
    const { router } = await openRerun(target({ forceDelete: true }))
    confirmCheck()?.click()
    await flushPromises()

    button('同じ指定で再実行')?.click()
    await flushPromises()

    expect(dialog()?.querySelector('[role="alert"]')?.textContent).toContain(
      '再実行できませんでした: 別のジョブが実行中です',
    )
    expect(dialog()?.querySelector('[role="alert"]')?.textContent).toContain(
      '指定した強制削除モードは反映されていません。',
    )
    expect(button('同じ指定で再実行')).toBeUndefined()
    expect(button('閉じる')).toBeDefined()
    expect(router.currentRoute.value.fullPath).toBe('/')
  })

  it('開き直すと、確認と前回の失敗が消え、対象が切り替わる', async () => {
    stub.routes({ [CRAWL]: lockRefusals.heldCrawl() })
    const { wrapper } = await openRerun(target({ forceDelete: true }))
    confirmCheck()?.click()
    await flushPromises()
    button('同じ指定で再実行')?.click()
    await flushPromises()
    button('閉じる')?.click()
    await flushPromises()

    wrapper.findComponent(JobRerunDialog).vm.open(target({ jobId: 'job-9', forceDelete: true }))
    await flushPromises()

    expect(dialog()?.querySelector('[role="alert"]')).toBeNull()
    expect(dialog()?.textContent).toContain('job-9')
    expect(confirmCheck()?.checked).toBe(false)
    expect(button('同じ指定で再実行')?.disabled).toBe(true)
  })

  it('再書き込みのみ: 送る本文は再書き込みだけ true(強制削除と取り違えない)', async () => {
    stub.routes({ [CRAWL]: jsonResponse(jobAccepted.crawl({ rewrite_mode: true }), 202) })
    await openRerun(target({ forceDelete: false, rewriteMode: true }))
    confirmCheck()?.click()
    await flushPromises()

    button('同じ指定で再実行')?.click()
    await flushPromises()

    expect(stub.requests[0]?.bodyJson).toEqual({ force_delete: false, rewrite_mode: true })
  })
})
