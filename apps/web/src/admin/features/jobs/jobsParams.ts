// J1 の条件(URL のクエリ)の定義(E 5.6・jobs 1.1・1.5・#34)。`useListParams` に渡す。
// `source`(データソース)・`status`・`page`・`size`・`sort`。既定値は URL から省略する。条件の変更は `push`(戻る・再読み込み・共有で再現)。
// 不正値(範囲外の `page`、未知の `size`・`sort`・`status`)は既定値にして `replace`(正規化)。
//
// - `sort` は `queued_at`(昇順)だけを持ち、`-queued_at`(降順。API の既定の並び)は「指定なし」に畳む(既定値は省略する)。
// - `page × size ≤ 10,000`(B 2.1。API は超えると 400)を超える `page` は 1 ページ目にする。
// - API の `status=failed` にリース切れ(保存上は `running`)は含まれない。「失敗(リース切れ)」の行は `active` でしか出ない。画面で補わない。
import type { LocationQuery } from 'vue-router'

import type { JobStatus } from '@/admin/api'
import type { AdminSort } from '@/admin/components/data-table/tableModel'
import type { ListParamsDefinition } from '@/admin/composables/useListParams'
import { DEFAULT_ITEMS_PER_PAGE, isItemsPerPage, type ItemsPerPage } from '@/admin/lib/pagination'
import type { JobsQuery, JobsSort, JobsStatusFilter } from '@/admin/queries/params'

/** 取得できる窓の上限(`page × items_per_page`。B 2.1)。 */
const WINDOW_LIMIT = 10_000

/** 並べ替えの列の key(API の項目名)。 */
export const JOBS_SORT_KEY = 'queued_at'

const JOB_STATUSES: Readonly<Record<JobStatus, true>> = {
  queued: true,
  running: true,
  succeeded: true,
  partially_succeeded: true,
  failed: true,
  cancelled: true,
}

export function isJobsStatusFilter(value: unknown): value is JobsStatusFilter {
  return value === 'active' || (typeof value === 'string' && Object.hasOwn(JOB_STATUSES, value))
}

function firstString(value: LocationQuery[string]): string {
  const first = Array.isArray(value) ? value[0] : value
  return typeof first === 'string' ? first : ''
}

function parsePositiveInteger(text: string): number | null {
  if (!/^[1-9][0-9]{0,8}$/.test(text)) return null
  return Number(text)
}

function parseSize(text: string): ItemsPerPage {
  const size = parsePositiveInteger(text)
  return size !== null && isItemsPerPage(size) ? size : DEFAULT_ITEMS_PER_PAGE
}

function parsePage(text: string, size: ItemsPerPage): number {
  const page = parsePositiveInteger(text)
  return page !== null && page * size <= WINDOW_LIMIT ? page : 1
}

function parseSort(text: string): JobsSort | null {
  return text === 'queued_at' ? 'queued_at' : null
}

export const jobsParams: ListParamsDefinition<JobsQuery> = {
  parse: (query) => {
    const itemsPerPage = parseSize(firstString(query.size))
    const status = firstString(query.status)
    const sourceId = firstString(query.source)
    return {
      page: parsePage(firstString(query.page), itemsPerPage),
      itemsPerPage,
      sort: parseSort(firstString(query.sort)),
      sourceId: sourceId === '' ? null : sourceId,
      status: isJobsStatusFilter(status) ? status : null,
    }
  },
  serialize: (params) => ({
    ...(params.sourceId !== null && { source: params.sourceId }),
    ...(params.status !== null && { status: params.status }),
    ...(params.page !== 1 && { page: String(params.page) }),
    ...(params.itemsPerPage !== DEFAULT_ITEMS_PER_PAGE && { size: String(params.itemsPerPage) }),
    // `-queued_at` は既定の並び。省略する。
    ...(params.sort === 'queued_at' && { sort: params.sort }),
  }),
  navigation: 'push',
  pageKey: 'page',
  resetPageOn: ['sourceId', 'status', 'itemsPerPage'],
}

/** 表の並べ替え(列の key と向き)。指定なしは、API の既定の並び(新しい順)。 */
export function toAdminSort(sort: JobsSort | null): AdminSort {
  return { key: JOBS_SORT_KEY, order: sort === 'queued_at' ? 'asc' : 'desc' }
}

/** 表の並べ替えから URL の `sort` へ。降順(既定の並び)は「指定なし」にする。 */
export function fromAdminSort(sort: AdminSort): JobsSort | null {
  return sort !== null && sort.key === JOBS_SORT_KEY && sort.order === 'asc' ? 'queued_at' : null
}
