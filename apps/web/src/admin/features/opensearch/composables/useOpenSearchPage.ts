// O1 のページの状態(F 4)。取得(`useOpenSearchClusterQuery`。クエリなし)・画面の状態・URL の条件(`tab`・`q`・`state`)・
// 絞り込み後のマトリクスのモデル・リクエスト送信タブの状態(`useOpenSearchRequest`)をまとめる。
// 1 ページの列数とページ位置は、`ShardMatrix` が自分の幅から決める。絞り込みは画面側(Admin API は全件を返す)。条件を API に送らない。
//
// タブの中身は切替で描画から外れる(E 8)ので、保持する状態(クラスタ状態の Query・リクエスト送信の入力と結果)は、
// タブの中身ではなくこのページの composable に置く。
// - クラスタ状態は、クラスタ状態タブを表示したときに取得する(`?tab=request` で開いたときは取得しない)。一度表示したら、タブを
//   往復しても再取得しない(`enabled` のラッチ)。再取得は「更新」の手動だけ(画面を離れて戻ったときの挙動は変えない)
// - タブの切替は `push`(戻る・進むでタブが戻る)。`q`・`state` の変更は `replace`(履歴を増やさない)で、タブは落とさない
import { computed, ref, watch } from 'vue'

import type { ClusterStatus } from '@/admin/lib/clusterValues'
import { useListParams } from '@/admin/composables/useListParams'
import { useViewState } from '@/admin/composables/useViewState'
import { useOpenSearchClusterQuery } from '@/admin/queries/opensearch'

import { findUnassignedPrimaries } from '@/admin/features/opensearch/models/clusterNotices'
import {
  conditionKey,
  describeCondition,
  filterIndices,
  isFiltering,
  toCondition,
} from '@/admin/features/opensearch/models/indexFilter'
import { buildMatrixModel } from '@/admin/features/opensearch/models/matrixModel'
import { useOpenSearchRequest } from '@/admin/features/opensearch/composables/useOpenSearchRequest'
import { opensearchParams } from '@/admin/features/opensearch/opensearchParams'
import type { OpenSearchTabId } from '@/admin/features/opensearch/opensearchTabs'

export function useOpenSearchPage() {
  const { params, update } = useListParams(opensearchParams)

  const tab = computed(() => params.value.tab)
  const isClusterTab = computed(() => tab.value === 'cluster')
  // 一度でもクラスタ状態タブを表示したら true のまま。表示する瞬間から有効にする(ラッチを立てる watch を待たず、
  // 初回の描画で「取得していない」状態を見せない)。
  const hasShownCluster = ref(false)
  watch(
    isClusterTab,
    (isCluster) => {
      if (isCluster) hasShownCluster.value = true
    },
    { immediate: true },
  )
  const clusterEnabled = computed(() => hasShownCluster.value || isClusterTab.value)

  const query = useOpenSearchClusterQuery(clusterEnabled)
  // 空(インデックス 0 件)は `viewState` の空にしない: 概況は 0 件でも出す(マトリクスの領域だけが空になる)。
  const viewState = useViewState(query)
  const request = useOpenSearchRequest()

  const condition = computed(() => toCondition(params.value))
  const filtering = computed(() => isFiltering(condition.value))

  const response = query.data
  const visibleIndices = computed(() =>
    response.value === undefined ? [] : filterIndices(response.value.indices, condition.value),
  )
  const matrix = computed(() =>
    response.value === undefined ? null : buildMatrixModel(response.value, visibleIndices.value),
  )
  // 通知はクラスタ全体の値から作る(絞り込みの対象外)。
  const unassignedPrimaries = computed(() =>
    response.value === undefined ? [] : findUnassignedPrimaries(response.value.shards),
  )

  function selectTab(id: OpenSearchTabId): Promise<void> {
    return update({ tab: id })
  }
  function setName(value: string): Promise<void> {
    return update({ q: value.trim() }, { replace: true })
  }
  function setStates(states: ClusterStatus[]): Promise<void> {
    return update({ states }, { replace: true })
  }
  function clearCondition(): Promise<void> {
    return update({ q: '', states: [] }, { replace: true })
  }

  /** 手動の更新。取得中でも押せるが、進行中の取得をやり直さない(二重送信しない。DS 4.5)。 */
  async function refresh(): Promise<void> {
    await query.refetch({ cancelRefetch: false })
  }

  return {
    tab,
    isClusterTab,
    selectTab,
    request,
    viewState,
    response,
    params,
    filtering,
    conditionText: computed(() => describeCondition(condition.value)),
    conditionKey: computed(() => conditionKey(condition.value)),
    matrix,
    unassignedPrimaries,
    setName,
    setStates,
    clearCondition,
    refresh,
  }
}
