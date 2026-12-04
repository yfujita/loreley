<script setup lang="ts">
// S1 データソース一覧(AF-2・AF-15・AF-8・AF-3 の入口・AF-16 の入口。admin-view 7 章)。
// 行の操作(クロール起動・編集・削除…・削除を再実行)は `sourceActions` の表。ダイアログ(DLG-1・DLG-2・削除の再実行)は
// 同じ画面に 1 つずつ置き、行から `open` で開く。受付・拒否の結果は、各ダイアログが扱う。
import { ref } from 'vue'
import { useRouter } from 'vue-router'

import type { AdminSort } from '@/admin/components/data-table/tableModel'
import { useRouteTitle } from '@/admin/composables/useRouteTitle'
import CrawlStartDialog from '@/admin/dialogs/crawl-start/CrawlStartDialog.vue'
import SourceDeleteDialog from '@/admin/dialogs/source-delete/SourceDeleteDialog.vue'
import SourceDeleteRerunDialog from '@/admin/dialogs/source-delete/SourceDeleteRerunDialog.vue'
import type { ActionSpec } from '@/admin/lib/actions'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import ListPage from '@/admin/templates/ListPage.vue'
import { formatCount } from '@/shared/lib/number'
import { mdiRefresh } from '@/shared/theme/icons'
import TimeText from '@/shared/ui/TimeText.vue'

import SourcesTable from '@/admin/features/sources/components/SourcesTable.vue'
import { useSourcesListPage } from '@/admin/features/sources/composables/useSourcesListPage'
import type { SourceRow } from '@/admin/features/sources/models/sourceRow'
import { SOURCE_ACTION_ID } from '@/admin/features/sources/sourceActions'

const title = useRouteTitle()
const router = useRouter()
const { viewState, rows, description, refresh } = useSourcesListPage()

const CREATE_ACTION_ID = 'create'
// 主操作は 1 つ(データソースを登録)。通常の水準(確認なし)で、登録画面(S3)へ移る。
const pageActions: readonly ActionSpec[] = [
  {
    id: CREATE_ACTION_ID,
    label: 'データソースを登録',
    visible: true,
    disabledReason: null,
    level: 'normal',
  },
]

const TEXTS = {
  loadingLabel: 'データソース一覧を読み込み中',
  emptyTitle: 'データソースがまだ登録されていません',
  emptyMessage: 'データソースを登録すると、クロールを実行して文書を検索できるようになります。',
  errorTitle: 'データソースを取得できません',
  errorMessage:
    'Admin API に接続できませんでした。しばらくしてから再試行してください。解消しない場合は api コンテナの状態を確認してください。',
  staleNote: '実際の状態と異なる可能性があります。',
}

// 幅 840px 未満は行を積み、見出しの並べ替えの代わりに、表の中の並べ替えのセレクト(Vuetify の `mobile` の標準)が出る。
const sort = ref<AdminSort>({ key: 'sourceId', order: 'asc' })

const crawlDialog = ref<InstanceType<typeof CrawlStartDialog> | null>(null)
const deleteDialog = ref<InstanceType<typeof SourceDeleteDialog> | null>(null)
const rerunDialog = ref<InstanceType<typeof SourceDeleteRerunDialog> | null>(null)

function goToCreate(): void {
  void router.push({ name: ROUTE_NAMES.sourceNew })
}

function onRowAction(actionId: string, row: SourceRow): void {
  switch (actionId) {
    case SOURCE_ACTION_ID.crawlStart:
      crawlDialog.value?.open(row.sourceId)
      return
    case SOURCE_ACTION_ID.edit:
      void router.push({ name: ROUTE_NAMES.sourceEdit, params: { sourceId: row.sourceId } })
      return
    case SOURCE_ACTION_ID.delete:
      deleteDialog.value?.open({ sourceId: row.sourceId, documentCount: row.documentCount })
      return
    case SOURCE_ACTION_ID.deleteRerun:
      // 削除ジョブの ID がなければ、何を再実行するのか決められないので開かない(失敗した削除ジョブがある行にだけ操作が出る)。
      if (row.deleteJobId === null) return
      rerunDialog.value?.open({ sourceId: row.sourceId, jobId: row.deleteJobId })
      return
  }
}
</script>

<template>
  <ListPage
    :title="title"
    :description="description"
    :actions="pageActions"
    :primary-action-id="CREATE_ACTION_ID"
    card-label="データソース一覧"
    :view-state="viewState"
    :texts="TEXTS"
    testid-prefix="s1"
    @action="goToCreate"
    @retry="refresh"
  >
    <template #toolbar>
      <span v-if="viewState.updatedAt !== null" class="text-body-strong"
        >{{ formatCount(rows.length) }} 件</span
      >
      <span class="sources-page__spacer" />
      <span v-if="viewState.updatedAt !== null" class="text-caption-sm text-on-surface-variant">
        最終更新 <TimeText :value="viewState.updatedAt" with-seconds />
      </span>
      <v-btn variant="outlined" size="small" :prepend-icon="mdiRefresh" @click="refresh"
        >更新</v-btn
      >
    </template>

    <SourcesTable v-model:sort="sort" :rows="rows" @action="onRowAction" />

    <template #loading>
      <p class="sr-only" role="status">{{ TEXTS.loadingLabel }}</p>
      <SourcesTable v-model:sort="sort" :rows="[]" loading data-testid="s1-state-loading" />
    </template>

    <template #empty-actions>
      <v-btn variant="tonal" @click="goToCreate">データソースを登録</v-btn>
    </template>
  </ListPage>

  <CrawlStartDialog ref="crawlDialog" @reload="refresh" />
  <SourceDeleteDialog ref="deleteDialog" @reload="refresh" />
  <SourceDeleteRerunDialog ref="rerunDialog" @reload="refresh" />
</template>

<style scoped>
.sources-page__spacer {
  flex: 1;
}
</style>
