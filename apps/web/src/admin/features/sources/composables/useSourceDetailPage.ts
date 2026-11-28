// S2 のページの状態(F 3.9): 詳細(EP-02)・画面の状態・操作の状態・ロック状態の表示。
// 更新は、画面を開いたときと操作の後(invalidate)だけ(手動の更新ボタン・自動更新は置かない。sources 1.10・#33)。
// `sourceId` が `isValidPathId` で不正なときは、取得せず「見つかりません」にする(E 5.3)。
import { computed } from 'vue'
import { useRoute } from 'vue-router'

import { isValidPathId, type SourceDetailResponse } from '@/admin/api'
import { useViewState } from '@/admin/composables/useViewState'
import { lockStateView, type LockStateView } from '@/admin/lib/lockStateView'
import { topUnavailableReason, UNAVAILABLE_PATH } from '@/admin/lib/unavailable'
import { useSourceDetailQuery } from '@/admin/queries/sources'

import { sourceActions, type SourceActionState } from '@/admin/features/sources/sourceActions'
import { useCronTimezoneState } from './useCronTimezone'

function routeParamText(value: string | string[] | undefined): string {
  return Array.isArray(value) ? value.join('/') : (value ?? '')
}

export function useSourceDetailPage() {
  const route = useRoute()
  const sourceId = computed(() => routeParamText(route.params.sourceId))

  const query = useSourceDetailQuery(sourceId)
  const viewState = useViewState(query, {
    invalidPathId: () => !isValidPathId(sourceId.value),
  })
  // 見出しの操作・状態タグは、本文(`ViewStateBody`)の外に出るので、`detail` は表示してよい状態(ready・stale)のときだけ返す。
  // 再取得が 404 になったとき(`notfound`)は、キャッシュに前回のデータが残っていても、それに基づく操作・タグを出さない。
  const detail = computed<SourceDetailResponse | null>(() => {
    const kind = viewState.value.kind
    return kind === 'ready' || kind === 'stale' ? (query.data.value ?? null) : null
  })
  const { isLoading: timezoneLoading, timezone } = useCronTimezoneState()

  const actionState = computed<SourceActionState | null>(() => {
    const current = detail.value
    if (current === null) return null
    return {
      status: current.status,
      deleteJobFailed: current.delete_job?.status === 'failed',
    }
  })
  const actions = computed(() =>
    actionState.value === null ? [] : sourceActions(actionState.value),
  )

  const lockView = computed<LockStateView | null>(() => {
    const current = detail.value
    if (current === null) return null
    const lockUnavailable =
      topUnavailableReason(current, UNAVAILABLE_PATH.sourceDetail.lock) !== undefined
    return lockStateView(current.lock, lockUnavailable)
  })

  /** 「再読み込み」「再試行」。取得中なら、進行中の取得をやり直さない。 */
  async function reload(): Promise<void> {
    await query.refetch({ cancelRefetch: false })
  }

  return {
    sourceId,
    viewState,
    detail,
    actions,
    actionState,
    lockView,
    timezone,
    timezoneLoading,
    reload,
  }
}
