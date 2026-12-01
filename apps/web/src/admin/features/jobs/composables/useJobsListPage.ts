// J1 のページの状態(F 3.9): URL の条件(`jobsParams`)・ジョブの一覧(EP-09)・画面の状態・行モデル・絞り込みの選択肢(EP-01)。
// 一覧は手動更新のみ(自動更新はしない。ジョブの進行は J2 で見る。jobs 1.7)。
import { computed } from 'vue'

import type { FilterField, FilterOption } from '@/admin/components/filter-bar/FilterBar.vue'
import { useLastPageRedirect } from '@/admin/composables/useLastPageRedirect'
import { useListParams } from '@/admin/composables/useListParams'
import { useViewState } from '@/admin/composables/useViewState'
import type { ItemsPerPage } from '@/admin/lib/pagination'
import { useJobsListQuery } from '@/admin/queries/jobs'
import { useSourcesListQuery } from '@/admin/queries/sources'
import type { JobsSort } from '@/admin/queries/params'

import {
  fromAdminSort,
  isJobsStatusFilter,
  jobsParams,
  toAdminSort,
} from '@/admin/features/jobs/jobsParams'
import { CANCEL_BLOCKED_WHILE_REFRESHING, toJobRow } from '@/admin/features/jobs/models/jobRow'
import type { AdminSort } from '@/admin/components/data-table/tableModel'

const ALL = ''

const STATUS_OPTIONS: readonly FilterOption[] = [
  { title: 'すべて', value: ALL },
  { title: '実行待ち・実行中', value: 'active' },
  { title: '実行待ち', value: 'queued' },
  { title: '実行中', value: 'running' },
  { title: '成功', value: 'succeeded' },
  { title: '一部成功', value: 'partially_succeeded' },
  { title: '失敗', value: 'failed' },
  { title: '取消', value: 'cancelled' },
]

export const FILTER_KEY = { source: 'source', status: 'status' } as const

export function useJobsListPage() {
  const { params, update } = useListParams(jobsParams)
  const query = useJobsListQuery(params)
  const sourcesQuery = useSourcesListQuery()

  // 空は「ジョブが 1 件もない」ときだけ。絞り込みの結果が 0 件のときは表の位置に専用のブロックを出す(条件を残す)。
  const filtering = computed(() => params.value.sourceId !== null || params.value.status !== null)
  const viewState = useViewState(query, {
    isEmpty: (data) => data.total === 0 && !filtering.value,
  })

  // 前回データの表示中(ページ・並べ替えの切替の取得中)は、行の取消を無効にする(E 5.6)。
  const rows = computed(() =>
    (query.data.value?.items ?? []).map((item) =>
      toJobRow(item, {
        cancelBlockedReason: query.isPlaceholderData.value ? CANCEL_BLOCKED_WHILE_REFRESHING : null,
      }),
    ),
  )
  const total = computed(() => query.data.value?.total ?? 0)
  const windowLimit = computed(() => query.data.value?.window_limit ?? null)
  /** 表のページングが数える件数。取得できる窓(`window_limit`)を超える範囲へは移動させない。 */
  const itemsLength = computed(() =>
    windowLimit.value === null ? total.value : Math.min(total.value, windowLimit.value),
  )
  const windowExceeded = computed(
    () => windowLimit.value !== null && total.value > windowLimit.value,
  )

  // 件数が減って範囲外になった `page`(ブックマーク・共有 URL)は、取得結果が確定したら最終ページへ置き換える。
  useLastPageRedirect({
    // 最新の取得が成功して完了したときだけ。キャッシュの表示中(再取得中)・取得失敗(前回のデータを残している)・仮表示の件数では直さない。
    settledItemsLength: computed(() =>
      !query.isSuccess.value ||
      query.isFetching.value ||
      query.isPlaceholderData.value ||
      query.data.value === undefined
        ? null
        : itemsLength.value,
    ),
    page: computed(() => params.value.page),
    itemsPerPage: computed(() => params.value.itemsPerPage),
    replacePage: (page) => update({ page }, { replace: true }),
  })

  // 選択肢は EP-01 のデータソース。取得できない間・失敗したときも、URL で指定された値は選べる形で残す。
  const sourceOptions = computed<FilterOption[]>(() => {
    const ids = (sourcesQuery.data.value?.items ?? []).map((item) => item.source_id)
    const selected = params.value.sourceId
    const withSelected = selected !== null && !ids.includes(selected) ? [selected, ...ids] : ids
    return [
      { title: 'すべて', value: ALL },
      ...withSelected.map((id): FilterOption => ({ title: id, value: id })),
    ]
  })

  const filterFields = computed<FilterField[]>(() => [
    {
      key: FILTER_KEY.source,
      label: 'データソース',
      options: sourceOptions.value,
      value: params.value.sourceId ?? ALL,
      testid: 'j1-filter-source',
    },
    {
      key: FILTER_KEY.status,
      label: '状態',
      options: STATUS_OPTIONS,
      value: params.value.status ?? ALL,
      testid: 'j1-filter-status',
    },
  ])

  const sort = computed<AdminSort>(() => toAdminSort(params.value.sort))

  function changeFilter(key: string, value: string): Promise<void> {
    if (key === FILTER_KEY.source) return update({ sourceId: value === ALL ? null : value })
    if (key === FILTER_KEY.status) {
      return update({ status: isJobsStatusFilter(value) ? value : null })
    }
    return Promise.resolve()
  }
  function resetFilters(): Promise<void> {
    return update({ sourceId: null, status: null })
  }
  function setPage(page: number): Promise<void> {
    return update({ page })
  }
  function setItemsPerPage(itemsPerPage: ItemsPerPage): Promise<void> {
    return update({ itemsPerPage })
  }
  function setSort(next: AdminSort): Promise<void> {
    const nextSort: JobsSort | null = fromAdminSort(next)
    return update({ sort: nextSort })
  }

  /** 手動の更新。取得中でも押せるが、進行中の取得をやり直さない(二重送信しない。DS 4.5)。 */
  async function refresh(): Promise<void> {
    await query.refetch({ cancelRefetch: false })
  }

  return {
    params,
    viewState,
    rows,
    total,
    itemsLength,
    windowLimit,
    windowExceeded,
    filtering,
    filterFields,
    sort,
    changeFilter,
    resetFilters,
    setPage,
    setItemsPerPage,
    setSort,
    refresh,
  }
}
