// J1 のページ(jobs 1 章)。実際の Query・生成クライアント・Router を通し、`fetch` だけを差し替える(E 10.1)。
// 前回データの表示中の取消の無効化(E 5.6・10.1)・URL の条件との同期・絞り込みの空の出し分けを確かめる。
// 列の省略(カード幅)・ダイアログ・ページングの実ブラウザでの挙動は tests/e2e/admin/jobs/。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import type { RouteRecordRaw } from 'vue-router'

import FilterBar from '@/admin/components/filter-bar/FilterBar.vue'
import JobsListPage from '@/admin/features/jobs/pages/JobsListPage.vue'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'

import { jsonResponse, type MockResponse } from '../../../../../tests/support/admin/apiErrors'
import { useFetchStub } from '../../../../../tests/support/admin/fetchStub'
import { jobList, jobListItem } from '../../../../../tests/support/admin/fixtures/jobs'
import { sourceList } from '../../../../../tests/support/admin/fixtures/sources'
import { mountInLayout } from '../../../../../tests/support/admin/mount'

const stub = useFetchStub()

const STUB_PAGE = { render: () => null }
const ROUTES: RouteRecordRaw[] = [
  { path: '/', name: ROUTE_NAMES.dashboard, component: STUB_PAGE },
  {
    path: '/jobs',
    name: ROUTE_NAMES.jobs,
    component: JobsListPage,
    meta: { title: 'ジョブ', template: 'list' },
  },
  { path: '/jobs/:jobId', name: ROUTE_NAMES.jobDetail, component: STUB_PAGE },
  { path: '/sources', name: ROUTE_NAMES.sources, component: STUB_PAGE },
  { path: '/sources/:sourceId', name: ROUTE_NAMES.sourceDetail, component: STUB_PAGE },
]

function deferred<T>() {
  let resolve!: (value: T) => void
  const promise = new Promise<T>((res) => {
    resolve = res
  })
  return { promise, resolve }
}

/** 取消できる行(実行中)を 1 件持つ一覧。ページを変えても同じ行を返す。 */
function runningList(total = 60) {
  return {
    ...jobList.empty(),
    items: [
      jobListItem({ job_id: 'job-run', status: 'running', cancellable: true, finished_at: null }),
    ],
    total,
  }
}

async function mountJobs(
  jobsResponse:
    MockResponse | ((search: string) => MockResponse | Promise<MockResponse>) = jsonResponse(
    runningList(),
  ),
  path = '/jobs',
) {
  stub.routes({
    'GET /sources': jsonResponse(sourceList.normal()),
    'GET /jobs': (request) =>
      typeof jobsResponse === 'function' ? jobsResponse(request.search) : jobsResponse,
  })
  const mounted = await mountInLayout(JobsListPage, {
    routes: ROUTES,
    initialPath: path,
    previousPath: '/',
  })
  await flushPromises()
  return {
    ...mounted,
    cancelButton: () => mounted.wrapper.find('button[aria-label="取消(job-run)"]'),
    query: () => mounted.router.currentRoute.value.query,
    jobsRequests: () => stub.requests.filter((r) => r.pathname.endsWith('/jobs')),
  }
}

describe('JobsListPage: 前回データの表示中は取消を無効にする(E 5.6)', () => {
  it('取得が終わっていれば、取消できる行の取消は有効', async () => {
    const page = await mountJobs()

    expect(page.cancelButton().exists()).toBe(true)
    expect(page.cancelButton().attributes('disabled')).toBeUndefined()
  })

  it('次のページを取得している間(前回の行を表示中)は取消が無効。取得が終われば有効に戻る', async () => {
    const next = deferred<MockResponse>()
    const page = await mountJobs((search) =>
      new URLSearchParams(search).get('page') === '2' ? next.promise : jsonResponse(runningList()),
    )

    await page.router.push({ query: { page: '2' } })
    await flushPromises()

    // 前回(1 ページ目)の行がまだ見えている
    expect(page.cancelButton().exists()).toBe(true)
    expect(page.cancelButton().attributes('disabled')).toBeDefined()

    next.resolve(jsonResponse({ ...runningList(), page: 2 }))
    await flushPromises()
    expect(page.cancelButton().attributes('disabled')).toBeUndefined()
  })

  it('絞り込みを変えたときは、前回の行を残さずスケルトンにする(別の条件の行を操作させない)', async () => {
    const next = deferred<MockResponse>()
    const page = await mountJobs((search) =>
      new URLSearchParams(search).get('status') === 'failed'
        ? next.promise
        : jsonResponse(runningList()),
    )

    await page.router.push({ query: { status: 'failed' } })
    await flushPromises()

    expect(page.cancelButton().exists()).toBe(false)
    next.resolve(jsonResponse(jobList.empty()))
    await flushPromises()
  })
})

describe('JobsListPage: URL の条件', () => {
  it('URL の条件を API の名前で取得する(source→source_id・size→items_per_page)', async () => {
    const page = await mountJobs(
      jsonResponse(jobList.empty()),
      '/jobs?source=demo&status=active&page=2&size=50&sort=queued_at',
    )

    expect(Object.fromEntries(new URLSearchParams(page.jobsRequests()[0]?.search))).toEqual({
      page: '2',
      items_per_page: '50',
      sort: 'queued_at',
      source_id: 'demo',
      status: 'active',
    })
  })

  it('不正な条件は既定値にして URL を正規化する(replace)', async () => {
    const page = await mountJobs(
      jsonResponse(jobList.empty()),
      '/jobs?page=0&size=7&sort=-queued_at&status=bogus',
    )

    await vi.waitFor(() => expect(page.query()).toEqual({}))
  })

  it('絞り込みの変更は URL に反映し(push)、1 ページ目に戻る。履歴を戻ると前の条件に戻る', async () => {
    const page = await mountJobs(jsonResponse(runningList()), '/jobs?page=2')
    const filterBar = () => page.wrapper.findComponent(FilterBar)

    filterBar().vm.$emit('change', 'status', 'failed')
    await vi.waitFor(() => expect(page.query()).toEqual({ status: 'failed' }))

    filterBar().vm.$emit('change', 'source', 'demo-handbook')
    await vi.waitFor(() =>
      expect(page.query()).toEqual({ status: 'failed', source: 'demo-handbook' }),
    )

    page.router.back()
    await vi.waitFor(() => expect(page.query()).toEqual({ status: 'failed' }))
  })

  it('データソースを変えると 1 ページ目に戻る(page を URL から外す)。他の条件は残す', async () => {
    const page = await mountJobs(jsonResponse(runningList()), '/jobs?page=3&status=failed')

    page.wrapper.findComponent(FilterBar).vm.$emit('change', 'source', 'demo-handbook')

    await vi.waitFor(() =>
      expect(page.query()).toEqual({ status: 'failed', source: 'demo-handbook' }),
    )
  })

  it('データソースの選択肢は EP-01 の識別子+「すべて」。URL で指定された値が一覧にないときも選択肢に残す', async () => {
    const page = await mountJobs(jsonResponse(jobList.empty()), '/jobs?source=gone-source')

    const source = page.wrapper.findComponent(FilterBar).props('fields')[0]
    expect(source?.options.map((option: { value: string }) => option.value)).toEqual([
      '',
      'gone-source',
      'demo-handbook',
      'demo-wiki',
    ])
    expect(source?.value).toBe('gone-source')
  })
})

describe('JobsListPage: 空の出し分け', () => {
  it('ジョブが 1 件もない: 「ジョブはまだありません」+「データソースへ移動」', async () => {
    const page = await mountJobs(jsonResponse(jobList.empty()))

    expect(page.wrapper.find('[data-testid="j1-state-empty"]').text()).toContain(
      'ジョブはまだありません',
    )
    expect(page.wrapper.text()).toContain('データソースへ移動')
  })

  it('絞り込みの結果が 0 件: 条件を残したまま「条件に合うジョブがありません」+「条件を解除」。解除で URL の条件を外す', async () => {
    const page = await mountJobs(jsonResponse(jobList.empty()), '/jobs?status=failed')

    const block = page.wrapper.find('[data-testid="j1-state-filtered-empty"]')
    expect(block.text()).toContain('条件に合うジョブがありません')
    expect(page.wrapper.find('[data-testid="j1-state-empty"]').exists()).toBe(false)
    expect(page.wrapper.findComponent(FilterBar).props('fields')[1]?.value).toBe('failed')

    await block.find('button').trigger('click')
    await vi.waitFor(() => expect(page.query()).toEqual({}))
  })
})

describe('JobsListPage: 取得できる窓の上限(window_limit。E 5.6)', () => {
  const NOTE = '表示できるのは先頭 10,000 件までです'
  const nextPageButton = (page: Awaited<ReturnType<typeof mountJobs>>) =>
    page.wrapper.find('button[aria-label="次のページ"]')

  it('窓の上限を超える: 件数は実件数のまま。ページャは 10,000 件で止め、最終ページの次へは進めない。注記を出す', async () => {
    // 25 件 × 400 ページ = 10,000 件(窓の最終ページ)
    const page = await mountJobs(
      jsonResponse({ ...jobList.overWindow(), page: 400 }),
      '/jobs?page=400',
    )

    const text = page.wrapper.text()
    expect(text).toContain('12,345 件')
    expect(text).toContain(NOTE)
    // ページャは上限の 10,000 件で数える(実件数の 12,345 を総数にしない)
    expect(text).toContain('9976–10000 / 10000 件')
    expect(nextPageButton(page).attributes('disabled')).toBeDefined()
  })

  it('窓の上限を超えていても、最終ページの手前なら次のページへ進める', async () => {
    const page = await mountJobs(jsonResponse(jobList.overWindow()), '/jobs?page=399')

    expect(page.wrapper.text()).toContain(NOTE)
    expect(nextPageButton(page).attributes('disabled')).toBeUndefined()
  })

  it('窓の内(total ≦ window_limit): 注記を出さない。ちょうど上限と同数でも出さない', async () => {
    const within = await mountJobs(jsonResponse(jobList.manyPages()))
    expect(within.wrapper.text()).toContain('240 件')
    expect(within.wrapper.text()).not.toContain('表示できるのは')
    within.wrapper.unmount()

    const exactly = await mountJobs(jsonResponse({ ...jobList.manyPages(), total: 10_000 }))
    expect(exactly.wrapper.text()).not.toContain('表示できるのは')
  })
})
