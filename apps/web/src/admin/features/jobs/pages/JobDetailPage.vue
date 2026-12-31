<script setup lang="ts">
// J2 ジョブ詳細(AF-4・5・7・8・9・10・19。jobs 2 章)。ジョブの状態・失敗の理由・警告・起動時の指定・登録結果・削除結果と、
// 状態に応じた操作(取消・再実行・ロックを解放・削除を再実行)。操作の出し分けは `jobActions` の表。
// ダイアログ(DLG-3・DLG-4・DLG-5(リース切れ版)・削除の再実行)は同じ画面に 1 つずつ置く。操作の後は invalidate で再取得される。
// 実行待ち・実行中は 10 秒ごとに自動更新し、終端になると止まる(取消の要求後も、終端になるまで続く)。
import { computed, ref } from 'vue'

import DetailCard from '@/admin/components/detail-card/DetailCard.vue'
import WarningList from '@/admin/components/warning-list/WarningList.vue'
import { useRouteTitle } from '@/admin/composables/useRouteTitle'
import JobCancelDialog from '@/admin/dialogs/job-cancel/JobCancelDialog.vue'
import JobRerunDialog from '@/admin/dialogs/job-rerun/JobRerunDialog.vue'
import LockReleaseDialog from '@/admin/dialogs/lock-release/LockReleaseDialog.vue'
import SourceDeleteRerunDialog from '@/admin/dialogs/source-delete/SourceDeleteRerunDialog.vue'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import { useFetchLatestJob } from '@/admin/queries/jobs'
import { useFetchLatestSource } from '@/admin/queries/sources'
import DetailPage from '@/admin/templates/DetailPage.vue'
import StatusTag from '@/shared/ui/StatusTag.vue'
import TimeText from '@/shared/ui/TimeText.vue'

import { describeWarning } from '@/admin/features/jobs/catalogs/warningCatalog'
import DeletionCard from '@/admin/features/jobs/components/DeletionCard.vue'
import FailureAlert from '@/admin/features/jobs/components/FailureAlert.vue'
import JobSummaryCard from '@/admin/features/jobs/components/JobSummaryCard.vue'
import LockCard from '@/admin/features/jobs/components/LockCard.vue'
import RegistrationCard from '@/admin/features/jobs/components/RegistrationCard.vue'
import { useJobDetailPage } from '@/admin/features/jobs/composables/useJobDetailPage'
import { isLeaseExpired, JOB_ACTION_ID } from '@/admin/features/jobs/jobActions'
import { deletionView } from '@/admin/features/jobs/models/deletionView'
import { cancelAfterFinishNoticeAlert, jobAlertView } from '@/admin/features/jobs/models/jobAlerts'
import { jobTypeLabel } from '@/admin/features/jobs/models/jobLabels'

const title = useRouteTitle()
const { jobId, viewState, job, actionsView, rerunOffered, statusView, autoRefreshing, reload } =
  useJobDetailPage()
// 再実行の実行直前に、最新の状態を取り直して確かめる(開いてから状態が変わっていても、古い指定で送らない)。
const fetchLatestJob = useFetchLatestJob()
const fetchLatestSource = useFetchLatestSource()

const TEXTS = computed(() => ({
  loadingLabel: 'ジョブ詳細を読み込み中',
  errorTitle: 'ジョブの詳細を取得できません',
  errorMessage: 'Admin API に接続できませんでした。しばらくしてから再試行してください。',
  notfoundTitle: 'ジョブが見つかりません',
  notfoundMessage: `ジョブ ID ${jobId.value} の記録はありません。一覧で確認してください。`,
  staleNote: 'ジョブの状態が実際と異なる可能性があります。',
}))

const cancelDialog = ref<InstanceType<typeof JobCancelDialog> | null>(null)
const rerunDialog = ref<InstanceType<typeof JobRerunDialog> | null>(null)
const releaseDialog = ref<InstanceType<typeof LockReleaseDialog> | null>(null)
const deleteRerunDialog = ref<InstanceType<typeof SourceDeleteRerunDialog> | null>(null)

const alertView = computed(() =>
  job.value === null ? null : jobAlertView(job.value, { rerunOffered: rerunOffered.value }),
)
const warnings = computed(() => (job.value?.warnings ?? []).map(describeWarning))
// ソース削除ジョブには登録結果・削除結果のカードを出さない。種別が読めないジョブは、記録があるものを出す(読めない値は「—」)。
const hasCrawlResults = computed(() => job.value?.job_type !== 'source_delete')
const deletion = computed(() =>
  job.value === null || job.value.deletion === null
    ? null
    : deletionView(job.value.deletion, job.value.status),
)
const showLockCard = computed(() => job.value !== null && isLeaseExpired(job.value))
const statusTag = computed(() => (statusView.value?.kind === 'tag' ? statusView.value : null))
const typeLabel = computed(() => (job.value === null ? null : jobTypeLabel(job.value.job_type)))

function onAction(actionId: string): void {
  const current = job.value
  if (current === null) return
  switch (actionId) {
    case JOB_ACTION_ID.refresh:
      void reload()
      return
    case JOB_ACTION_ID.cancel:
      cancelDialog.value?.open({
        jobId: current.job_id,
        sourceId: current.source_id,
        status: current.status,
      })
      return
    case JOB_ACTION_ID.rerun:
      rerunDialog.value?.open({
        jobId: current.job_id,
        sourceId: current.source_id,
        forceDelete: current.force_delete,
        rewriteMode: current.rewrite_mode,
      })
      return
    case JOB_ACTION_ID.releaseLock:
      releaseDialog.value?.open({
        sourceId: current.source_id,
        variant: 'lease-expired',
        job: { jobId: current.job_id, leaseExpiresAt: current.lease_expires_at },
      })
      return
    case JOB_ACTION_ID.deleteRerun:
      deleteRerunDialog.value?.open(
        { sourceId: current.source_id, jobId: current.job_id },
        fetchLatestSource,
      )
      return
  }
}
</script>

<template>
  <DetailPage
    :title="title"
    mono-title
    :actions="actionsView?.actions"
    :primary-action-id="actionsView?.primaryActionId"
    :view-state="viewState"
    :texts="TEXTS"
    testid-prefix="j2"
    @action="onAction"
    @retry="reload"
  >
    <template #tag>
      <StatusTag v-if="statusTag !== null" kind="job" :value="statusTag.tag" />
    </template>

    <template #description>
      <template v-if="job !== null">
        <p class="job-detail__description text-on-surface-variant">
          <template v-if="statusTag !== null && statusTag.note !== null"
            >{{ statusTag.note }} ·
          </template>
          データソース
          <router-link
            class="text-id"
            :to="{ name: ROUTE_NAMES.sourceDetail, params: { sourceId: job.source_id } }"
            >{{ job.source_id }}</router-link
          >
          <template v-if="typeLabel !== null"> の{{ typeLabel }}</template>
        </p>
        <p
          v-if="autoRefreshing && viewState.updatedAt !== null"
          class="job-detail__description text-caption-sm text-on-surface-variant"
          data-testid="j2-auto-refresh"
        >
          自動更新 10 秒ごと · 最終更新 <TimeText :value="viewState.updatedAt" with-seconds />
        </p>
        <p
          v-for="note in actionsView?.notes ?? []"
          :key="note"
          class="job-detail__description text-caption-sm text-on-surface-variant"
          data-testid="j2-action-note"
        >
          {{ note }}
        </p>
      </template>
    </template>

    <template v-if="job !== null">
      <FailureAlert
        v-if="job.cancel_after_finish_notice"
        :alert="cancelAfterFinishNoticeAlert()"
        :source-id="job.source_id"
      />
      <FailureAlert v-if="alertView !== null" :alert="alertView" :source-id="job.source_id" />

      <!-- 警告は、見落とさせないため概要の上(失敗アラートの下)に出す(jobs 2.7) -->
      <DetailCard
        v-if="warnings.length > 0"
        :title="`警告(${warnings.length} 件)`"
        testid="j2-warnings"
      >
        <WarningList :items="warnings" />
      </DetailCard>

      <JobSummaryCard :job="job" />

      <RegistrationCard
        v-if="hasCrawlResults"
        :registration="job.registration"
        :source-id="job.source_id"
        :queued="job.status === 'queued'"
        :resumed="job.resume?.mode === 'resumed'"
      />
      <DeletionCard v-if="hasCrawlResults && deletion !== null" :view="deletion" />
      <LockCard v-if="showLockCard" />
    </template>

    <template #notfound-actions>
      <v-btn variant="outlined" :to="{ name: ROUTE_NAMES.jobs }">ジョブ一覧へ戻る</v-btn>
    </template>
  </DetailPage>

  <JobCancelDialog ref="cancelDialog" @reload="reload" />
  <JobRerunDialog ref="rerunDialog" :fetch-latest-job="fetchLatestJob" @reload="reload" />
  <LockReleaseDialog ref="releaseDialog" @reload="reload" />
  <SourceDeleteRerunDialog ref="deleteRerunDialog" @reload="reload" />
</template>

<style scoped>
.job-detail__description {
  margin: 2px 0 0;
}
</style>
