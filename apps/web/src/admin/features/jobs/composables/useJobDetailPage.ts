// J2 のページの状態(F 3.9): ジョブの詳細(EP-10。実行待ち・実行中の間だけ 10 秒ごとに自動更新)・画面の状態・操作の出し分け。
// `jobId` が `isValidPathId` で不正なとき(`.`・`..` など)は、取得せず「見つかりません」にする(E 5.3。FMOD-U-9)。
// ソース削除ジョブの失敗のときだけ、現在のデータソース(EP-02)も取得し、「削除を再実行」を出してよいかを確かめる
// (削除が終わって同じ ID で再登録されたデータソースを、古いジョブから削除させない)。
import { computed } from 'vue'
import { useRoute } from 'vue-router'

import { isApiError, isValidPathId, type JobDetailResponse } from '@/admin/api'
import { useViewState } from '@/admin/composables/useViewState'
import { isFailedDeleteJobOfSource } from '@/admin/lib/deleteRerun'
import { useJobDetailQuery } from '@/admin/queries/jobs'
import { useSourceDetailQuery } from '@/admin/queries/sources'

import {
  isLiveJob,
  isRerunOffered,
  jobActions,
  type DeleteRerunCheck,
} from '@/admin/features/jobs/jobActions'
import { jobStatusView } from '@/admin/features/jobs/models/jobStatus'

function routeParamText(value: string | string[] | undefined): string {
  return Array.isArray(value) ? value.join('/') : (value ?? '')
}

export function useJobDetailPage() {
  const route = useRoute()
  const jobId = computed(() => routeParamText(route.params.jobId))

  const query = useJobDetailQuery(jobId)
  const viewState = useViewState(query, {
    invalidPathId: () => !isValidPathId(jobId.value),
  })

  // 見出しの操作・状態タグは、本文(`ViewStateBody`)の外に出るので、`job` は表示してよい状態(ready・stale)のときだけ返す。
  // 再取得が 404 `job_not_found` になったとき(`notfound`)は、キャッシュに前回のデータが残っていても、それに基づく
  // 取消・再実行・ロック解放の操作や状態タグを出さない(0013 4 章)。
  const job = computed<JobDetailResponse | null>(() => {
    const kind = viewState.value.kind
    return kind === 'ready' || kind === 'stale' ? (query.data.value ?? null) : null
  })

  // 現在のデータソースの確認が要るのは、失敗したソース削除ジョブだけ(それ以外では取得しない)。
  const needsSourceCheck = computed(
    () => job.value?.job_type === 'source_delete' && job.value.status === 'failed',
  )
  const sourceQuery = useSourceDetailQuery(() => job.value?.source_id ?? '', {
    enabled: needsSourceCheck,
  })
  const deleteRerun = computed<DeleteRerunCheck>(() => {
    const current = job.value
    if (current === null || !needsSourceCheck.value) return 'checking'
    if (!isValidPathId(current.source_id)) return 'unavailable'
    const error: unknown = sourceQuery.error.value
    if (error !== null && error !== undefined) {
      return isApiError(error) && error.kind === 'api' && error.status === 404
        ? 'source-missing'
        : 'unavailable'
    }
    const source = sourceQuery.data.value
    if (source === undefined) return 'checking'
    return isFailedDeleteJobOfSource(source, current.job_id) ? 'allowed' : 'not-current'
  })

  const actionsView = computed(() =>
    job.value === null ? null : jobActions({ ...job.value, deleteRerun: deleteRerun.value }),
  )
  /** 「再実行」「削除を再実行」が押せる形で出ているか。失敗アラートの次の行動(再実行の案内)を、操作と合わせるために使う。 */
  const rerunOffered = computed(
    () => actionsView.value !== null && isRerunOffered(actionsView.value),
  )
  const statusView = computed(() =>
    job.value === null
      ? null
      : jobStatusView({
          status: job.value.status,
          stalled: job.value.stalled,
          failureReason: job.value.failure_reason,
        }),
  )
  /** 自動更新の対象(実行待ち・実行中でリース期限内)か。見出しに「自動更新 10 秒ごと」を出す。 */
  const autoRefreshing = computed(() => job.value !== null && isLiveJob(job.value))

  /** 「更新」「再試行」「再読み込み」。取得中なら、進行中の取得をやり直さない(二重送信しない。DS 4.5)。 */
  async function reload(): Promise<void> {
    await query.refetch({ cancelRefetch: false })
  }

  return { jobId, viewState, job, actionsView, rerunOffered, statusView, autoRefreshing, reload }
}
