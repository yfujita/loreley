// DLG-4 の主要な振る舞い: 引き継ぐ指定の提示(読み取り専用・null は「記録なし」)・水準と確認・送る本文(null は false)・
// 成功で新しいジョブの J2 へ移動・拒否。フォーカス・結果不明の見え方などの実ブラウザの挙動は tests/e2e/admin/jobs/、
// 拒否の組み立ては refusal.test.ts、水準の決定は rerunOptions.test.ts が担う(重複して持たない)。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'

import { lockRefusals } from '../../../../tests/support/admin/apiErrors'
import { useFetchStub } from '../../../../tests/support/admin/fetchStub'
import type { JobDetailResponse } from '@/admin/api'

import { jobAccepted, jobDetails } from '../../../../tests/support/admin/fixtures/jobs'
import { mountInLayout } from '../../../../tests/support/admin/mount'
import { ROUTE_STUBS } from '../../../../tests/support/admin/routeStubs'
import { jsonResponse } from '../../../../tests/support/admin/apiErrors'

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

/** 実行直前に取り直した最新のジョブ(再実行できる。指定は開いたときの対象と同じ)。 */
const latestJob = (
  next: JobRerunTarget,
  overrides: Partial<JobDetailResponse> = {},
): JobDetailResponse => ({
  ...jobDetails.failedRerunnable(),
  force_delete: next.forceDelete,
  rewrite_mode: next.rewriteMode,
  ...overrides,
})

async function openRerun(
  next: JobRerunTarget = target(),
  fetchLatestJob: (jobId: string) => Promise<JobDetailResponse> = async () => latestJob(next),
) {
  const mounted = await mountInLayout(JobRerunDialog, {
    routes: ROUTE_STUBS,
    props: { fetchLatestJob },
  })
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
    expect(dialog()?.textContent).toContain(
      '最初から実行します。中断したクロールの途中の状態は破棄されます。途中から再開するには、データソースの「クロール起動」を使ってください。',
    )
    expect(confirmCheck()).toBeNull()
    expect(dialog()?.querySelector('.confirm-dialog--warning')).toBeNull()
    expect(button('同じ指定で再実行')?.disabled).toBe(false)

    button('同じ指定で再実行')?.click()
    await flushPromises()

    expect(stub.requests).toHaveLength(1)
    expect(stub.requests[0]?.bodyJson).toEqual({
      force_delete: false,
      rewrite_mode: false,
      resume_if_available: false,
    })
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

    expect(stub.requests[0]?.bodyJson).toEqual({
      force_delete: false,
      rewrite_mode: false,
      resume_if_available: false,
    })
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
    expect(stub.requests[0]?.bodyJson).toEqual({
      force_delete: true,
      rewrite_mode: false,
      resume_if_available: false,
    })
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

    expect(stub.requests[0]?.bodyJson).toEqual({
      force_delete: false,
      rewrite_mode: true,
      resume_if_available: false,
    })
  })
})

describe('JobRerunDialog: 実行直前に最新のジョブを取り直して確かめる(開いてから状態が変わっていても、古い指定で送らない)', () => {
  const alertText = () => dialog()?.querySelector('[role="alert"]')?.textContent ?? ''

  async function run(
    fetchLatestJob: (jobId: string) => Promise<JobDetailResponse>,
    next = target(),
  ) {
    const opened = await openRerun(next, fetchLatestJob)
    button('同じ指定で再実行')?.click()
    await flushPromises()
    return opened
  }

  it('rerunnable=true: ジョブ ID を渡して取り直し、そのあとで送る', async () => {
    stub.routes({ [CRAWL]: jsonResponse(jobAccepted.crawl(), 202) })
    const fetchLatestJob = vi.fn(async () => latestJob(target()))

    await run(fetchLatestJob)

    expect(fetchLatestJob).toHaveBeenCalledTimes(1)
    expect(fetchLatestJob).toHaveBeenCalledWith('job-5')
    expect(stub.requests).toHaveLength(1)
    expect(stub.requests[0]?.pathname).toContain('/crawl-jobs')
  })

  it.each([
    [
      'superseded',
      '新しいジョブがあるため再実行できません。データソースからクロールを起動してください。',
    ],
    ['stalled', 'ロックを解放すると再実行できます。'],
    ['source_deleting', 'データソースは削除中のため、再実行できません。'],
    ['source_missing', 'データソースが登録されていないため、再実行できません。'],
    ['not_failed', '再実行できない状態になっています。最新の状態を確認してください。'],
    [null, '再実行できない状態になっています。最新の状態を確認してください。'],
  ] as const)('rerunnable=false(%s): 送らず、理由を出す。「閉じる」だけ', async (reason, text) => {
    await run(async () => latestJob(target(), { rerunnable: false, rerun_blocked_reason: reason }))

    expect(stub.requests).toEqual([])
    expect(isOpen()).toBe(true)
    expect(alertText()).toContain('再実行できませんでした: 状態が変わっています')
    expect(alertText()).toContain(text)
    expect(alertText()).toContain('何も送っていません')
    expect(button('同じ指定で再実行')).toBeUndefined()
    expect(button('再試行')).toBeUndefined()
    expect(button('閉じる')).toBeDefined()
  })

  it('rerunnable=null(確認できない): 送らない', async () => {
    await run(async () => latestJob(target(), { rerunnable: null, rerun_blocked_reason: null }))

    expect(stub.requests).toEqual([])
    expect(alertText()).toContain('再実行できない状態になっています。')
  })

  it.each([
    ['強制削除', { force_delete: true }],
    ['再書き込み', { rewrite_mode: true }],
    ['記録なし(null)', { force_delete: null }],
  ] as const)(
    '表示している指定と最新の記録が食い違う(%s): 送らず、開き直すよう促す',
    async (_name, overrides) => {
      await run(async () => latestJob(target(), overrides))

      expect(stub.requests).toEqual([])
      expect(alertText()).toContain('引き継ぐ指定が、ジョブの最新の記録と異なります')
      expect(button('同じ指定で再実行')).toBeUndefined()
    },
  )

  it('取得に失敗(通信断): 送らず、再試行できる(「再試行」)。再試行で取り直し、成功したら送る', async () => {
    stub.routes({ [CRAWL]: jsonResponse(jobAccepted.crawl(), 202) })
    const fetchLatestJob = vi
      .fn<(jobId: string) => Promise<JobDetailResponse>>()
      .mockRejectedValueOnce({ kind: 'network' })
      .mockResolvedValueOnce(latestJob(target()))
    await run(fetchLatestJob)

    expect(stub.requests).toEqual([])
    expect(alertText()).toContain('再実行できませんでした: 最新の状態を確認できません')
    expect(alertText()).toContain('何も送っていません')
    expect(button('同じ指定で再実行')).toBeUndefined()

    button('再試行')?.click()
    await flushPromises()

    expect(fetchLatestJob).toHaveBeenCalledTimes(2)
    expect(stub.requests).toHaveLength(1)
    expect(isOpen()).toBe(false)
  })

  it('取得が 404(ジョブの記録がない): 送らない。再試行は出さず「閉じる」だけ', async () => {
    await run(() =>
      Promise.reject({
        kind: 'api',
        status: 404,
        code: 'job_not_found',
        retryable: false,
        outcomeUnknown: false,
      }),
    )

    expect(stub.requests).toEqual([])
    expect(alertText()).toContain('ジョブの記録が見つかりません')
    expect(button('再試行')).toBeUndefined()
    expect(button('閉じる')).toBeDefined()
  })

  it('取り直しの間も実行中。連打しても取り直しは 1 回', async () => {
    let release: (job: JobDetailResponse) => void = () => {}
    const fetchLatestJob = vi.fn(
      () => new Promise<JobDetailResponse>((resolve) => (release = resolve)),
    )
    stub.routes({ [CRAWL]: jsonResponse(jobAccepted.crawl(), 202) })
    await openRerun(target(), fetchLatestJob)

    button('同じ指定で再実行')?.click()
    await flushPromises()
    button('同じ指定で再実行')?.click()
    await flushPromises()

    expect(fetchLatestJob).toHaveBeenCalledTimes(1)
    release(latestJob(target()))
    await flushPromises()
    expect(stub.requests).toHaveLength(1)
  })
})
