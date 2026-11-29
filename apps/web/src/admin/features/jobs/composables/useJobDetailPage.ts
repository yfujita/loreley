// J2 のページの状態(F 3.9): ジョブの詳細(EP-10。実行待ち・実行中の間だけ 10 秒ごとに自動更新)・画面の状態・操作の出し分け。
// `jobId` が `isValidPathId` で不正なとき(`.`・`..` など)は、取得せず「見つかりません」にする(E 5.3。FMOD-U-9)。
import { computed } from 'vue'
import { useRoute } from 'vue-router'

import { isValidPathId, type JobDetailResponse } from '@/admin/api'
import { useViewState } from '@/admin/composables/useViewState'
import { useJobDetailQuery } from '@/admin/queries/jobs'

import { jobActions, isLiveJob } from '@/admin/features/jobs/jobActions'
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

  const actionsView = computed(() => (job.value === null ? null : jobActions(job.value)))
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

  return { jobId, viewState, job, actionsView, statusView, autoRefreshing, reload }
}
