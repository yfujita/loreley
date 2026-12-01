// S2 のページの状態(F 3.9): 詳細(EP-02)・画面の状態・操作の状態・ロック状態の表示。
// 再取得は、①画面を開いたとき ②操作の後(invalidate) ③見出しの右の「更新」を押したときだけ(自動更新・フォーカス時・再接続時はしない。
// sources 1.10・#33)。「更新」の出し分け(最終更新・見つからないときは出さない)と、押した結果の通知文も、ここで決める。
// `sourceId` が `isValidPathId` で不正なときは、取得せず「見つかりません」にする(E 5.3)。
import { computed, ref, watch } from 'vue'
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

const REFRESHED_ANNOUNCEMENT = 'データソース詳細を更新しました'

/** 見出しの右の「最終更新+更新」の表示内容。 */
export type SourceRefreshView = {
  /** 最後に取得できた時刻(ミリ秒)。まだ取得できていないとき null(日時を出さない) */
  updatedAt: number | null
  /** 再取得に失敗していて、前回のデータを出しているとき(「最終更新(成功)」) */
  isStale: boolean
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

  // 対象が存在しない(見つからない)ときは、更新の対象がないので出さない。日時は、データを出している状態(ready・stale)だけ。
  const refreshView = computed<SourceRefreshView | null>(() => {
    const { kind, updatedAt } = viewState.value
    if (kind === 'notfound') return null
    const showsData = kind === 'ready' || kind === 'stale'
    return { updatedAt: showsData ? updatedAt : null, isStale: kind === 'stale' }
  })

  /** 「再読み込み」「再試行」。取得中なら、進行中の取得をやり直さない。 */
  async function reload(): Promise<void> {
    await query.refetch({ cancelRefetch: false })
  }

  // 「更新」を押した取得が成功したときだけ通知する(操作後の自動の再取得・初回の取得は通知しない。sources 1.10)。
  // 押すたびに空にしてから成功で入れ直すのは、同じ文言が続くと読み上げが落ちるため。
  const refreshAnnouncement = ref('')
  watch(sourceId, () => {
    refreshAnnouncement.value = ''
  })
  async function refresh(): Promise<void> {
    const pressedSourceId = sourceId.value
    refreshAnnouncement.value = ''
    // 取得中なら、その取得に合流する(二重取得しない。DS 4.5)。合流した取得が成功しても通知する
    const result = await query.refetch({ cancelRefetch: false })
    if (result.isSuccess && sourceId.value === pressedSourceId) {
      refreshAnnouncement.value = REFRESHED_ANNOUNCEMENT
    }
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
    refreshView,
    refreshAnnouncement,
    reload,
    refresh,
  }
}
