<script setup lang="ts">
// S2 データソース詳細(AF-2・AF-15・AF-8・AF-7 の入口・AF-3 の入口・AF-16 の入口。sources 1 章)。
// 設定値・ロック状態・直近のジョブ・インデックスの 4 つのカード。操作は `sourceActions` の表(削除は `⋮` のメニュー)。
// 見出しの右の先頭に「最終更新 日時+更新」(手動の再取得。#33)。
// ダイアログ(DLG-1・DLG-2・削除の再実行・DLG-5)は同じ画面に 1 つずつ置く。操作の後は invalidate でカードが再取得される。
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'

import { useRouteTitle } from '@/admin/composables/useRouteTitle'
import CrawlStartDialog from '@/admin/dialogs/crawl-start/CrawlStartDialog.vue'
import LockReleaseDialog from '@/admin/dialogs/lock-release/LockReleaseDialog.vue'
import SourceDeleteDialog from '@/admin/dialogs/source-delete/SourceDeleteDialog.vue'
import SourceDeleteRerunDialog from '@/admin/dialogs/source-delete/SourceDeleteRerunDialog.vue'
import { expectedFor } from '@/admin/lib/expectedFields'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import { topCell, UNAVAILABLE_PATH } from '@/admin/lib/unavailable'
import DetailPage from '@/admin/templates/DetailPage.vue'
import { formatDateTime } from '@/shared/lib/datetime'
import PageAlert from '@/shared/ui/PageAlert.vue'
import StatusTag from '@/shared/ui/StatusTag.vue'

import IndexCard from '@/admin/features/sources/components/IndexCard.vue'
import LastJobCard from '@/admin/features/sources/components/LastJobCard.vue'
import LockStateCard from '@/admin/features/sources/components/LockStateCard.vue'
import SourceRefreshControl from '@/admin/features/sources/components/SourceRefreshControl.vue'
import SourceSettingsCard from '@/admin/features/sources/components/SourceSettingsCard.vue'
import { useSourceDetailPage } from '@/admin/features/sources/composables/useSourceDetailPage'
import { lastCrawlView } from '@/admin/features/sources/models/lastCrawl'
import { buildSourceSettingsRows } from '@/admin/features/sources/models/settingsView'
import {
  canReleaseLock,
  DETAIL_PRIMARY_ACTION_ID,
  SOURCE_ACTION_ID,
} from '@/admin/features/sources/sourceActions'

const title = useRouteTitle()
const router = useRouter()
const {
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
} = useSourceDetailPage()

const crawlDialog = ref<InstanceType<typeof CrawlStartDialog> | null>(null)
const deleteDialog = ref<InstanceType<typeof SourceDeleteDialog> | null>(null)
const rerunDialog = ref<InstanceType<typeof SourceDeleteRerunDialog> | null>(null)
const releaseDialog = ref<InstanceType<typeof LockReleaseDialog> | null>(null)

const TEXTS = computed(() => ({
  loadingLabel: 'データソース詳細を読み込み中',
  errorTitle: 'データソースの詳細を取得できません',
  errorMessage:
    'Admin API に接続できませんでした。しばらくしてから再試行してください。解消しない場合は api コンテナの状態を確認してください。',
  notfoundTitle: 'データソースが見つかりません',
  notfoundMessage: `識別子 ${sourceId.value} のデータソースは登録されていないか、削除されました。一覧で確認してください。`,
  staleNote: 'ロック状態などが実際と異なる可能性があります。',
}))

const isDeleting = computed(() => actionState.value?.status === 'deleting')
const lastCrawl = computed(() =>
  detail.value === null
    ? null
    : lastCrawlView(
        topCell(detail.value, UNAVAILABLE_PATH.sourceDetail.lastCrawl, detail.value.last_crawl, {
          expected: false,
        }),
      ),
)
const documentCount = computed(() =>
  detail.value === null
    ? null
    : topCell(
        detail.value,
        UNAVAILABLE_PATH.sourceDetail.indexDocumentCount,
        detail.value.index.document_count,
        expectedFor('sourceDetail', 'index.document_count'),
      ),
)
const settingsRows = computed(() =>
  detail.value === null
    ? []
    : buildSourceSettingsRows(detail.value, timezoneLoading.value ? 'loading' : timezone.value),
)

// 見出しの説明「最終クロール 日時」(終了済みは終了日時、実行中は開始日時)。
const description = computed(() => {
  const view = lastCrawl.value
  if (isDeleting.value || view?.kind !== 'job' || view.time === null) return undefined
  const at = formatDateTime(view.time.iso)
  return at === null
    ? undefined
    : `最終クロール ${view.time.prefix ? `${view.time.prefix} ` : ''}${at}`
})

const deleteJobId = computed(() => detail.value?.delete_job?.job_id ?? null)
const canRelease = computed(() =>
  lockView.value === null ? false : canReleaseLock(lockView.value),
)

function onAction(actionId: string): void {
  switch (actionId) {
    case SOURCE_ACTION_ID.crawlStart:
      crawlDialog.value?.open(sourceId.value)
      return
    case SOURCE_ACTION_ID.edit:
      void router.push({ name: ROUTE_NAMES.sourceEdit, params: { sourceId: sourceId.value } })
      return
    case SOURCE_ACTION_ID.delete:
      deleteDialog.value?.open({
        sourceId: sourceId.value,
        documentCount: detail.value?.index.document_count ?? null,
      })
      return
    case SOURCE_ACTION_ID.deleteRerun:
      // 削除ジョブの ID がなければ、何を再実行するのか決められないので開かない。
      if (deleteJobId.value === null) return
      rerunDialog.value?.open({ sourceId: sourceId.value, jobId: deleteJobId.value })
      return
  }
}

function openReleaseDialog(): void {
  const view = lockView.value
  const lock = detail.value?.lock
  if (view === null || lock === undefined || lock === null) return
  if (view.kind === 'lease-expired' && lock.job !== null) {
    releaseDialog.value?.open({
      sourceId: sourceId.value,
      variant: 'lease-expired',
      job: { jobId: lock.job.job_id, leaseExpiresAt: lock.job.lease_expires_at },
    })
    return
  }
  releaseDialog.value?.open({ sourceId: sourceId.value, variant: 'orphan' })
}
</script>

<template>
  <DetailPage
    :title="title"
    mono-title
    :description="description"
    :actions="actions"
    :primary-action-id="DETAIL_PRIMARY_ACTION_ID"
    :actions-menu-label="`${sourceId} のその他の操作`"
    :view-state="viewState"
    :texts="TEXTS"
    testid-prefix="s2"
    @action="onAction"
    @retry="reload"
  >
    <template v-if="refreshView !== null" #actions-lead>
      <SourceRefreshControl
        :updated-at="refreshView.updatedAt"
        :is-stale="refreshView.isStale"
        :announcement="refreshAnnouncement"
        @refresh="refresh"
      />
    </template>

    <template #tag>
      <StatusTag v-if="isDeleting" kind="source" value="deleting" />
      <StatusTag
        v-else-if="lastCrawl?.kind === 'job' && actionState?.status !== null"
        kind="job"
        :value="lastCrawl.tag"
      />
    </template>

    <template
      v-if="detail !== null && lockView !== null && lastCrawl !== null && documentCount !== null"
    >
      <PageAlert
        v-if="isDeleting"
        type="warning"
        role="status"
        title="このデータソースは削除中です"
      >
        <p v-if="detail.delete_job?.status === 'failed'">
          削除ジョブ
          <router-link
            v-if="deleteJobId !== null"
            class="text-id"
            :to="{ name: ROUTE_NAMES.jobDetail, params: { jobId: deleteJobId } }"
            >{{ deleteJobId }}</router-link
          >
          が失敗しました。削除が終わるまで、クロールの起動と設定の更新はできません。「削除を再実行」で再開してください。
        </p>
        <p v-else>
          削除ジョブ
          <router-link
            v-if="deleteJobId !== null"
            class="text-id"
            :to="{ name: ROUTE_NAMES.jobDetail, params: { jobId: deleteJobId } }"
            >{{ deleteJobId }}</router-link
          >
          の完了を待ってください。削除が終わるまで、クロールの起動と設定の更新はできません。
        </p>
      </PageAlert>

      <div class="source-detail__columns">
        <SourceSettingsCard class="source-detail__settings" :rows="settingsRows" />
        <div class="source-detail__side">
          <LockStateCard
            class="source-detail__lock"
            :view="lockView"
            :lock="detail.lock"
            :can-release="canRelease"
            :deleting="isDeleting"
            @release="openReleaseDialog"
            @reload="reload"
          />
          <LastJobCard class="source-detail__job" :source-id="sourceId" :view="lastCrawl" />
          <IndexCard
            class="source-detail__index"
            :source-id="sourceId"
            :document-count="documentCount"
          />
        </div>
      </div>
    </template>

    <template #notfound-actions>
      <v-btn variant="outlined" :to="{ name: ROUTE_NAMES.sources }">データソース一覧へ戻る</v-btn>
    </template>
  </DetailPage>

  <CrawlStartDialog ref="crawlDialog" @reload="reload" />
  <SourceDeleteDialog ref="deleteDialog" @reload="reload" />
  <SourceDeleteRerunDialog ref="rerunDialog" @reload="reload" />
  <LockReleaseDialog ref="releaseDialog" @reload="reload" />
</template>

<style scoped>
/* 幅 1145px 以上: 2 列(左: 設定値 / 右: ロック状態・直近のジョブ・インデックス)。
   それ未満は 1 列で、順序はロック状態 → 直近のジョブ → 設定値 → インデックス(状態の判断に要るものを上に。sources 1.2)。
   右の列を `display: contents` にして、1 列のときだけ 4 つのカードを `order` で並べ替える。 */
.source-detail__columns {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 16px;
  align-items: start;
}
.source-detail__side {
  display: contents;
}
.source-detail__lock {
  order: 1;
}
.source-detail__job {
  order: 2;
}
.source-detail__settings {
  order: 3;
}
.source-detail__index {
  order: 4;
}
@media (min-width: 1145px) {
  .source-detail__columns {
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  }
  .source-detail__side {
    display: grid;
    gap: 16px;
    grid-column: 2;
    grid-row: 1;
  }
  .source-detail__settings {
    grid-column: 1;
    grid-row: 1;
    order: 0;
  }
  .source-detail__lock,
  .source-detail__job,
  .source-detail__index {
    order: 0;
  }
}
</style>
