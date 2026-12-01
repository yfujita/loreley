// X1 のページの状態(F 3.9): URL の条件(`documentsParams`)・文書の一覧(EP-11)・データソースの選択肢(EP-01)・
// タブ名の件数(応答の `tab_counts`)・登録文書数(AF-15)・画面の状態・行(アダプタで行型に絞ったもの)。
// 一覧は手動更新のみ(自動更新はしない。documents 9 章)。タブごとに独立した状態を持つ(エラーはそのタブのパネルだけ)。
import { computed, ref, watch } from 'vue'

import { isValidPathId } from '@/admin/api'
import type { CountTabItem } from '@/admin/components/count-tabs/countTabs'
import type { AdminSort } from '@/admin/components/data-table/tableModel'
import { useLastPageRedirect } from '@/admin/composables/useLastPageRedirect'
import { useListParams } from '@/admin/composables/useListParams'
import { useViewState } from '@/admin/composables/useViewState'
import type { ItemsPerPage } from '@/admin/lib/pagination'
import type { ViewState } from '@/admin/lib/viewState'
import { useDocumentsQuery } from '@/admin/queries/documents'
import { useDiscardSourceQueries } from '@/admin/queries/invalidation'
import { useSourcesListQuery } from '@/admin/queries/sources'

import {
  DOCUMENT_TABS,
  documentTabByApiTab,
  documentTabByUrlId,
  type AnyDocumentTab,
} from '@/admin/features/documents/documentTabs'
import {
  documentsParams,
  fromAdminSort,
  toAdminSort,
  toDocumentsQuery,
} from '@/admin/features/documents/documentsParams'
import type { DocumentRowBase } from '@/admin/features/documents/models/documentRows'
import {
  onlySelectableSource,
  toSourceOption,
  withSelectedSource,
  type SourceOption,
} from '@/admin/features/documents/models/sourceOptions'
import {
  LOADING_COUNTS,
  toDocumentsCounts,
  UNAVAILABLE_COUNTS,
  type DocumentsCounts,
} from '@/admin/features/documents/models/tabCounts'

/** 応答が、選んだタブの行型に合わない(想定外の応答)ときの診断。`code` は API のエラーコードではなく、画面が付ける。 */
const UNEXPECTED_RESPONSE_DIAGNOSTIC = { code: 'unexpected_documents_response', status: 200 }

export function useDocumentsPage() {
  const { params, update } = useListParams(documentsParams)
  const sourcesQuery = useSourcesListQuery()
  const sourcesViewState = useViewState(sourcesQuery)

  const sourceId = computed(() => params.value.sourceId)
  const tab = computed<AnyDocumentTab>(() => documentTabByApiTab(params.value.tab))

  // ---- データソースの選択 ----
  const listedSources = computed<SourceOption[]>(() =>
    (sourcesQuery.data.value?.items ?? []).map(toSourceOption),
  )
  const sourceOptions = computed(() => withSelectedSource(listedSources.value, sourceId.value))

  // 登録が 1 件だけのときは、そのデータソースを自動で選ぶ(documents 2 章)。利用者の操作ではないので履歴を積まない。
  watch(
    [sourceId, listedSources],
    () => {
      if (sourceId.value !== null) return
      const only = onlySelectableSource(listedSources.value)
      if (only !== null) void update({ sourceId: only.sourceId }, { replace: true })
    },
    { immediate: true },
  )

  // ---- 文書の一覧 ----
  const discardSourceQueries = useDiscardSourceQueries()
  const query = useDocumentsQuery(sourceId, () => toDocumentsQuery(params.value))
  const queryViewState = useViewState(query, {
    isEmpty: (data) => data.total === 0,
    invalidPathId: () => sourceId.value !== null && !isValidPathId(sourceId.value),
  })

  // アダプタ: 応答の `items`(判別子のない 4 型の union)を、選んだタブの行型にする。合わなければ null(想定外の応答)。
  const adaptedRows = computed<readonly DocumentRowBase[] | null>(() => {
    const data = query.data.value
    return data === undefined ? null : tab.value.adapt(data)
  })

  const viewState = computed<ViewState>(() => {
    const state = queryViewState.value
    const hasContent = state.kind === 'ready' || state.kind === 'stale' || state.kind === 'empty'
    if (!hasContent || adaptedRows.value !== null) return state
    // 想定外の応答は、診断つきのエラーブロック(再試行できる)にする。
    return {
      ...state,
      kind: 'error',
      isRefreshing: false,
      canRetry: true,
      diagnostic: UNEXPECTED_RESPONSE_DIAGNOSTIC,
    }
  })

  // 見出し(タブ・件数)は本文の外に出るので、行・件数は表示してよい状態(ready・stale)のときだけ返す。
  // 再取得が 404 `source_config_not_found`(`notfound`)になったとき、キャッシュに前回のデータが残っていても、
  // それに基づくタブ・件数・行を出さない(0013 4 章)。
  const rows = computed<readonly DocumentRowBase[]>(() => {
    const kind = viewState.value.kind
    return kind === 'ready' || kind === 'stale' ? (adaptedRows.value ?? []) : []
  })
  const showTabs = computed(() => sourceId.value !== null && !isNotFound.value)

  const isNotFound = computed(() => viewState.value.kind === 'notfound')
  /** 応答のデータ。`notfound` では、キャッシュに前回のデータが残っていても使わない(件数・ページングも同じ)。 */
  const shownData = computed(() => (isNotFound.value ? undefined : query.data.value))

  const total = computed(() => shownData.value?.total ?? 0)
  const windowLimit = computed(() => shownData.value?.window_limit ?? null)
  /** 表のページングが数える件数。取得できる窓(`window_limit`)を超える範囲へは移動させない。 */
  const itemsLength = computed(() =>
    windowLimit.value === null ? total.value : Math.min(total.value, windowLimit.value),
  )
  const windowExceeded = computed(
    () => windowLimit.value !== null && total.value > windowLimit.value,
  )

  // 件数が減って範囲外になった `page`(ブックマーク・共有 URL)は、取得結果が確定したら最終ページへ置き換える。
  useLastPageRedirect({
    // 最新の取得が成功して完了したときだけ。キャッシュの表示中(再取得中)・取得失敗(前回のデータを残している)・仮表示・
    // 見つからない(404)・想定外の応答の件数では直さない。
    settledItemsLength: computed(() =>
      !query.isSuccess.value ||
      query.isFetching.value ||
      query.isPlaceholderData.value ||
      shownData.value === undefined ||
      adaptedRows.value === null
        ? null
        : itemsLength.value,
    ),
    page: computed(() => params.value.page),
    itemsPerPage: computed(() => params.value.itemsPerPage),
    replacePage: (page) => update({ page }, { replace: true }),
  })

  // ---- 件数(タブ名・登録文書数) ----
  // 応答の `tab_counts`・`document_count` を使う。タブの切替で次のタブを取得している間は、データソースが同じ間だけ、
  // 前回の値を残す(別のデータソースの件数を見せない。E 5.6)。
  const kept = ref<{ sourceId: string; counts: DocumentsCounts } | null>(null)
  // 保存の元は、`notfound` のデータを除いた `shownData`(`query.data` は、404 のあとも古い成功データを保つ)。
  // 404 のキャッシュが残ったまま再マウントしたとき、最初から `notfound` で `isNotFound` の watch が発火しない場合でも、
  // 古い件数を保存しない。
  watch(
    shownData,
    (data) => {
      if (data !== undefined && sourceId.value !== null) {
        kept.value = { sourceId: sourceId.value, counts: toDocumentsCounts(data) }
      }
    },
    { immediate: true },
  )
  // 見つからなくなったデータソースの件数は、後で見つかるようになったときに引き継がない(再登録された別のデータソース)。
  // この watch は immediate にしない: セットアップ中は、自分のクエリがまだ表示中(active)と数えられず、
  // `discardSourceQueries`(表示していないものだけを破棄)が、表示するクエリ自身を消すおそれがある。
  // 別タブ・別ページのキャッシュも破棄する(戻る・タブ移動で、古い表・件数が再取得の完了まで見えないように。0019 6 章)。
  watch(isNotFound, (notFound) => {
    if (!notFound) return
    kept.value = null
    if (sourceId.value !== null) discardSourceQueries(sourceId.value)
  })
  const keptCounts = computed(() =>
    kept.value !== null && kept.value.sourceId === sourceId.value ? kept.value.counts : null,
  )

  const counts = computed<DocumentsCounts>(() => {
    const data = shownData.value
    if (data !== undefined) return toDocumentsCounts(data)
    const previous = keptCounts.value
    if (queryViewState.value.kind !== 'error') return previous ?? LOADING_COUNTS
    // そのタブの取得に失敗した(データなし): そのタブの数字は「—」。ほかのタブは前回の値のまま。
    if (previous === null) return UNAVAILABLE_COUNTS
    return {
      ...previous,
      tabs: { ...previous.tabs, [tab.value.apiTab]: { kind: 'unavailable' } },
    }
  })

  const tabItems = computed<CountTabItem[]>(() =>
    DOCUMENT_TABS.map((definition) => ({
      id: definition.id,
      label: definition.label,
      count: counts.value.tabs[definition.apiTab],
    })),
  )

  const sort = computed<AdminSort>(() => toAdminSort(tab.value, params.value.sort))

  // ---- 操作 ----
  function selectSource(id: string): Promise<void> {
    return update({ sourceId: id === '' ? null : id })
  }
  /** タブを切り替える。1 ページ目に戻り(`resetPageOn`)、並べ替えは解除する(列がタブごとに違う)。 */
  function selectTab(id: string): Promise<void> {
    const next = documentTabByUrlId(id)
    if (next === undefined || next.apiTab === params.value.tab) return Promise.resolve()
    return update({ tab: next.apiTab, sort: null })
  }
  function setPage(page: number): Promise<void> {
    return update({ page })
  }
  function setItemsPerPage(itemsPerPage: ItemsPerPage): Promise<void> {
    return update({ itemsPerPage })
  }
  function setSort(next: AdminSort): Promise<void> {
    return update({ sort: fromAdminSort(tab.value, next) })
  }

  /** 手動の更新。取得中でも押せるが、進行中の取得をやり直さない(二重送信しない。DS 4.5)。 */
  async function refresh(): Promise<void> {
    await query.refetch({ cancelRefetch: false })
  }
  async function refreshSources(): Promise<void> {
    await sourcesQuery.refetch({ cancelRefetch: false })
  }

  return {
    params,
    tab,
    sourceId,
    sourcesViewState,
    sourceOptions,
    viewState,
    showTabs,
    rows,
    total,
    itemsLength,
    windowLimit,
    windowExceeded,
    counts,
    tabItems,
    sort,
    selectSource,
    selectTab,
    setPage,
    setItemsPerPage,
    setSort,
    refresh,
    refreshSources,
  }
}
