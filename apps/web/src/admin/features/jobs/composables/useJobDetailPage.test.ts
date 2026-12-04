// 再取得の結果で画面の状態が変わったとき、見出し(本文の外)に出る `job` 由来の操作・状態タグが追従すること(0013 4 章)。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import { apiErrorResponse, jsonResponse } from '../../../../../tests/support/admin/apiErrors'
import { runComposable } from '../../../../../tests/support/admin/composableTesting'
import { useFetchStub } from '../../../../../tests/support/admin/fetchStub'
import { jobDetails } from '../../../../../tests/support/admin/fixtures/jobs'
import { sourceDetails } from '../../../../../tests/support/admin/fixtures/sources'
import { ROUTE_STUBS } from '../../../../../tests/support/admin/routeStubs'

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

describe('useJobDetailPage: 失敗したソース削除ジョブの「削除を再実行」は、現在のデータソース(EP-02)で確かめる', () => {
  const SOURCE_ROUTE = 'GET /sources/demo-handbook'
  const failedDelete = () => jobDetails.sourceDeleteFailed('job-del')

  async function mountDelete(source: Parameters<typeof stub.routes>[0][string]) {
    stub.routes({ 'GET /jobs/job-del': jsonResponse(failedDelete()), [SOURCE_ROUTE]: source })
    const { result } = await runComposable(() => useJobDetailPage(), {
      routes: ROUTE_STUBS,
      initialPath: '/jobs/job-del',
    })
    await flushPromises()
    return result
  }
  const notes = (page: Awaited<ReturnType<typeof mountDelete>>) => page.actionsView.value?.notes

  it('削除中で、削除ジョブがこのジョブかつ失敗: 「削除を再実行」を出す(再実行を案内してよい)', async () => {
    const page = await mountDelete(jsonResponse(sourceDetails.deletingFailed('job-del')))

    expect(visibleActionIds(page)).toEqual(['delete-rerun'])
    expect(notes(page)).toEqual([])
    expect(page.rerunOffered.value).toBe(true)
  })

  it('削除が完了して同じ ID で再登録された(active): 出さない。現在の状態では再実行できない旨', async () => {
    const page = await mountDelete(jsonResponse(sourceDetails.normal()))

    expect(visibleActionIds(page)).toEqual([])
    expect(notes(page)).toEqual([
      '現在のデータソースの状態では再実行できません。データソースの詳細で確認してください。',
    ])
    expect(page.rerunOffered.value).toBe(false)
  })

  it('別の削除ジョブが delete_job: 出さない', async () => {
    const page = await mountDelete(jsonResponse(sourceDetails.deletingFailed('job-del-newer')))

    expect(visibleActionIds(page)).toEqual([])
    expect(page.rerunOffered.value).toBe(false)
  })

  it('このジョブでも、削除ジョブが失敗していない(実行中): 出さない', async () => {
    const running = sourceDetails.deleting()
    const page = await mountDelete(
      jsonResponse({ ...running, delete_job: { ...running.delete_job!, job_id: 'job-del' } }),
    )

    expect(visibleActionIds(page)).toEqual([])
  })

  it('データソースがない(404): 出さない。削除済みの旨', async () => {
    const page = await mountDelete(apiErrorResponse(404, 'source_config_not_found'))

    expect(visibleActionIds(page)).toEqual([])
    expect(notes(page)).toEqual(['データソースは既に削除されています。'])
  })

  it('取得に失敗(500): 出さない。確認できない旨', async () => {
    const page = await mountDelete(apiErrorResponse(500, 'internal_error'))

    expect(visibleActionIds(page)).toEqual([])
    expect(notes(page)).toEqual([
      'データソースの状態を確認できないため、削除の再実行を表示できません。',
    ])
  })

  it('取得中: 出さない。補足も出さない(確認できてから出す)', async () => {
    const page = await mountDelete(() => new Promise<never>(() => {}))

    expect(visibleActionIds(page)).toEqual([])
    expect(notes(page)).toEqual([])
  })

  it('ソース削除ジョブでも、失敗していなければ(実行中)データソースを取得しない', async () => {
    stub.routes({
      'GET /jobs/job-del': jsonResponse({ ...jobDetails.sourceDelete(), job_id: 'job-del' }),
    })
    const { result: page } = await runComposable(() => useJobDetailPage(), {
      routes: ROUTE_STUBS,
      initialPath: '/jobs/job-del',
    })
    await flushPromises()

    expect(page.job.value?.status).toBe('running')
    expect(stub.requests.map((r) => r.pathname)).toEqual(['/api/admin/v1/jobs/job-del'])
  })

  it('クロールのジョブでは、データソースを取得しない(失敗でも)', async () => {
    const page = await mountPage()

    expect(page.rerunOffered.value).toBe(true)
    expect(stub.requests.map((r) => r.pathname)).toEqual(['/api/admin/v1/jobs/job-1'])
  })

  it('クロールの失敗でも、再実行が無効(より新しいジョブがある)なら rerunOffered は false', async () => {
    const page = await mountPage(jobDetails.failedSuperseded())

    expect(page.rerunOffered.value).toBe(false)
  })
})
