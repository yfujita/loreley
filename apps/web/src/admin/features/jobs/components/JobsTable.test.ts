// J1 の表(jobs 1.3): 列の省略はカードの幅で決める(920px 未満で「データソース」「種別・起動」「終了」を隠し、ジョブ ID の下に補足行。
// 720px 未満で「取消」をアイコンのみ)。実ブラウザの幅(1145〜1215px で操作列が見切れないこと)は tests/e2e/admin/jobs/。
import { flushPromises } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'
import { nextTick } from 'vue'

import { jobListItem } from '../../../../../tests/support/admin/fixtures/jobs'
import { mountInLayout } from '../../../../../tests/support/admin/mount'
import { useResizeObserverStub } from '../../../../../tests/support/shared/resizeObserverStub'
import { ROUTE_STUBS } from '../../../../../tests/support/admin/routeStubs'

import { toJobRow } from '@/admin/features/jobs/models/jobRow'
import JobsTable from './JobsTable.vue'

const observers = useResizeObserverStub()

const rows = [
  toJobRow(
    jobListItem({
      job_id: 'job-run',
      status: 'running',
      cancellable: true,
      finished_at: null,
      force_delete: true,
      rewrite_mode: true,
    }),
    { cancelBlockedReason: null },
  ),
  toJobRow(jobListItem({ job_id: 'job-ok', status: 'succeeded' }), { cancelBlockedReason: null }),
]

async function mountTable(width: number | null) {
  const mounted = await mountInLayout(JobsTable, {
    routes: ROUTE_STUBS,
    props: {
      rows,
      itemsLength: 2,
      page: 1,
      itemsPerPage: 25,
      sort: { key: 'queued_at', order: 'desc' },
    },
  })
  if (width !== null) observers.resize('.jobs-table', width)
  await nextTick()
  await flushPromises()
  return mounted
}

const headers = (wrapper: Awaited<ReturnType<typeof mountTable>>['wrapper']) =>
  wrapper.findAll('thead th').map((th) => th.text())

describe('JobsTable の列の省略(カード幅。DS 4.3・jobs 1.3)', () => {
  it('920px 以上: 全 7 列(ジョブ ID・データソース・種別・起動・状態・開始・終了・操作)。補足行なし', async () => {
    const { wrapper } = await mountTable(984)

    expect(headers(wrapper)).toEqual([
      'ジョブ ID',
      'データソース',
      '種別・起動',
      '状態',
      '開始',
      '終了',
      '操作',
    ])
    expect(wrapper.find('.jobs-table__subline').exists()).toBe(false)
  })

  it('幅を測れていない間(0)は省略しない', async () => {
    const { wrapper } = await mountTable(null)

    expect(headers(wrapper)).toHaveLength(7)
  })

  it('920px 未満: 「データソース」「種別・起動」「終了」を隠し、ジョブ ID の下に補足行(データソース · 種別(起動)と起動時の指定のタグ)を出す', async () => {
    const { wrapper } = await mountTable(919)

    expect(headers(wrapper)).toEqual(['ジョブ ID', '状態', '開始', '操作'])
    const first = wrapper.find('[data-testid="j1-row-job-run"]')
    expect(first.find('.jobs-table__subline').text()).toContain('demo-handbook · クロール(手動)')
    // 指定が「あり」のタグは、補足行にも出す(一覧から指定が消えない)
    expect(first.find('.jobs-table__subline').text()).toContain('強制削除モードあり')
    expect(first.find('.jobs-table__subline').text()).toContain('再書き込みモードあり')
    expect(
      wrapper.find('[data-testid="j1-row-job-ok"] .jobs-table__subline .option-tags').exists(),
    ).toBe(false)
  })

  it('720px 以上は「取消」が文言つき。720px 未満はアイコンのみ(名前は「取消(ジョブ ID)」のまま)', async () => {
    const wide = await mountTable(800)
    const wideButton = wide.wrapper.find('button[aria-label="取消(job-run)"]')
    expect(wideButton.text()).toBe('取消')

    const narrow = await mountTable(719)
    const narrowButton = narrow.wrapper.find('button[aria-label="取消(job-run)"]')
    expect(narrowButton.text()).toBe('')
    expect(narrowButton.attributes('title')).toBe('取消')
  })

  it('取消できない行には操作を出さず、読み上げ用の補足文を持つ。取消できる行は 1 つだけ', async () => {
    const { wrapper } = await mountTable(984)

    expect(wrapper.findAll('button[aria-label^="取消("]')).toHaveLength(1)
    expect(wrapper.find('[data-testid="j1-row-job-ok"] .sr-only').text()).toContain('操作なし')
  })

  it('ジョブ ID は J2 へのリンク、データソースは S2 へのリンク(折り返さない等幅)', async () => {
    const { wrapper } = await mountTable(984)

    const links = wrapper.findAll('[data-testid="j1-row-job-run"] a')
    expect(links.map((link) => link.attributes('href'))).toEqual([
      '/jobs/job-run',
      '/sources/demo-handbook',
    ])
  })

  it('開始: 開始日時があれば日時、なければ「受付 日時」。並べ替えの列は aria-sort', async () => {
    const queued = toJobRow(
      jobListItem({ job_id: 'job-q', status: 'queued', started_at: null, finished_at: null }),
      { cancelBlockedReason: null },
    )
    const { wrapper } = await mountInLayout(JobsTable, {
      routes: ROUTE_STUBS,
      props: {
        rows: [queued, ...rows],
        itemsLength: 3,
        page: 1,
        itemsPerPage: 25,
        sort: { key: 'queued_at', order: 'desc' },
      },
    })

    expect(wrapper.find('[data-testid="j1-row-job-q"]').text()).toContain('受付')
    expect(wrapper.find('[data-testid="j1-row-job-ok"]').text()).not.toContain('受付')
    expect(wrapper.find('thead th[aria-sort="descending"]').text()).toContain('開始')
    expect(wrapper.findAll('thead th[aria-sort]')).toHaveLength(1)
  })
})
