// 再取得の結果で画面の状態が変わったとき、見出し(本文の外)に出る `job` 由来の操作・状態タグが追従すること(0013 4 章)。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import { apiErrorResponse, jsonResponse } from '../../../../../tests/support/apiErrors'
import { runComposable } from '../../../../../tests/support/composableTesting'
import { useFetchStub } from '../../../../../tests/support/fetchStub'
import { jobDetails } from '../../../../../tests/support/fixtures/jobs'
import { ROUTE_STUBS } from '../../../../../tests/support/routeStubs'

import { useJobDetailPage } from './useJobDetailPage'

const stub = useFetchStub()
const ROUTE = 'GET /jobs/job-1'

async function mountPage(
  detail: ReturnType<typeof jobDetails.failedRerunnable> = jobDetails.failedRerunnable(),
  jobId = 'job-1',
) {
  stub.routes({ [`GET /jobs/${jobId}`]: jsonResponse(detail) })
  const { result } = await runComposable(() => useJobDetailPage(), {
    routes: ROUTE_STUBS,
    initialPath: `/jobs/${jobId}`,
  })
  await flushPromises()
  return result
}

const visibleActionIds = (page: Awaited<ReturnType<typeof mountPage>>) =>
  page.actionsView.value?.actions.filter((action) => action.visible).map((action) => action.id)

describe('useJobDetailPage の job(見出しの操作・タグの元)', () => {
  it('ready: job があり、状態に応じた操作とタグを出す', async () => {
    const page = await mountPage()

    expect(page.viewState.value.kind).toBe('ready')
    expect(page.job.value?.job_id).toBe(jobDetails.failedRerunnable().job_id)
    expect(visibleActionIds(page)).toEqual(['rerun'])
    expect(page.statusView.value).toEqual({ kind: 'tag', tag: 'failed', note: null })
    expect(page.autoRefreshing.value).toBe(false)
  })

  it('実行中: 自動更新の対象(「更新」と「取消」)', async () => {
    const page = await mountPage(jobDetails.running())

    expect(page.autoRefreshing.value).toBe(true)
    expect(visibleActionIds(page)).toEqual(['refresh', 'cancel'])
  })

  it('stale(再取得の失敗): 前回の job と操作を残す', async () => {
    const page = await mountPage()
    stub.routes({ [ROUTE]: apiErrorResponse(500, 'internal_error') })

    await page.reload()
    await flushPromises()

    expect(page.viewState.value.kind).toBe('stale')
    expect(page.job.value).not.toBeNull()
    expect(visibleActionIds(page)).toEqual(['rerun'])
  })

  it('ready → 再取得が 404 job_not_found(notfound): キャッシュに前回のデータがあっても、job・操作・状態タグを空にする', async () => {
    const page = await mountPage()
    stub.routes({ [ROUTE]: apiErrorResponse(404, 'job_not_found') })

    await page.reload()
    await flushPromises()

    expect(page.viewState.value.kind).toBe('notfound')
    expect(page.job.value).toBeNull()
    expect(page.actionsView.value).toBeNull()
    expect(page.statusView.value).toBeNull()
    expect(page.autoRefreshing.value).toBe(false)
  })

  it('job_id が `.`・`..` のパス値として不正なときは、取得せず notfound(別の EP に化けさせない。FMOD-U-9)', async () => {
    stub.routes({})
    const { result: page } = await runComposable(() => useJobDetailPage(), {
      routes: ROUTE_STUBS,
      initialPath: '/jobs/..',
    })
    await flushPromises()

    expect(page.jobId.value).toBe('..')
    expect(page.viewState.value.kind).toBe('notfound')
    expect(page.job.value).toBeNull()
    expect(stub.requests).toEqual([])
  })
})
