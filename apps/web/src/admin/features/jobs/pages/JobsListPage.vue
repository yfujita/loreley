<script setup lang="ts">
// J1 ジョブ一覧(AF-8・AF-4 の入口。jobs 1 章)。絞り込み(データソース・状態)・ページング・並べ替えは URL のクエリと同期する。
// 行の操作は「取消」だけ(取消できる行のみ。DLG-3 を同じ画面に 1 つ置き、行から `open` で開く)。
// 取消の後は invalidate で一覧が再取得される。前回データの表示中(ページ・並べ替えの切替の取得中)は、取消を無効にする(E 5.6)。
import { computed, ref } from 'vue'

import FilterBar from '@/admin/components/filter-bar/FilterBar.vue'
import { useRouteTitle } from '@/admin/composables/useRouteTitle'
import JobCancelDialog from '@/admin/dialogs/job-cancel/JobCancelDialog.vue'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import ListPage from '@/admin/templates/ListPage.vue'
import { formatCount } from '@/shared/lib/number'
import { mdiRefresh } from '@/shared/theme/icons'
import StateBlock from '@/shared/ui/StateBlock.vue'
import TimeText from '@/shared/ui/TimeText.vue'

import JobsTable from '@/admin/features/jobs/components/JobsTable.vue'
import { useJobsListPage } from '@/admin/features/jobs/composables/useJobsListPage'
import { JOB_ROW_ACTION_ID, type JobRow } from '@/admin/features/jobs/models/jobRow'

const title = useRouteTitle()
const {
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
} = useJobsListPage()

const TEXTS = {
  loadingLabel: 'ジョブ一覧を読み込み中',
  emptyTitle: 'ジョブはまだありません',
  emptyMessage: 'データソースのクロールを起動すると、実行の履歴がここに表示されます。',
  errorTitle: 'ジョブ一覧を取得できません',
  errorMessage:
    'Admin API に接続できませんでした。しばらくしてから再試行してください。解消しない場合は api コンテナの状態を確認してください。',
  staleNote: '実行中のジョブの状態が実際と異なる可能性があります。',
}

const cancelDialog = ref<InstanceType<typeof JobCancelDialog> | null>(null)

// 絞り込みの結果が 0 件: 条件を残したまま、専用のブロックを表の代わりに出す(jobs 1.5)。
const filteredEmpty = computed(() => filtering.value && total.value === 0)

function onRowAction(actionId: string, row: JobRow): void {
  if (actionId !== JOB_ROW_ACTION_ID.cancel) return
  cancelDialog.value?.open({ jobId: row.jobId, sourceId: row.sourceId, status: row.status })
}
</script>

<template>
  <ListPage
    :title="title"
    description="クロールとデータソース削除の実行履歴です。ジョブ ID を選ぶと、結果と警告を確認できます。"
    card-label="ジョブ一覧"
    :view-state="viewState"
    :texts="TEXTS"
    testid-prefix="j1"
    @retry="refresh"
  >
    <template #filters>
      <FilterBar
        :fields="filterFields"
        :show-reset="filtering"
        @change="changeFilter"
        @reset="resetFilters"
      />
    </template>

    <template #toolbar>
      <span v-if="viewState.updatedAt !== null" class="text-body-strong"
        >{{ formatCount(total) }} 件</span
      >
      <span
        v-if="windowExceeded && windowLimit !== null"
        class="text-caption-sm text-on-surface-variant"
        >表示できるのは先頭 {{ formatCount(windowLimit) }} 件までです</span
      >
      <span class="jobs-page__spacer" />
      <span v-if="viewState.updatedAt !== null" class="text-caption-sm text-on-surface-variant">
        最終更新 <TimeText :value="viewState.updatedAt" with-seconds />
      </span>
      <v-btn variant="outlined" size="small" :prepend-icon="mdiRefresh" @click="refresh"
        >更新</v-btn
      >
    </template>

    <StateBlock
      v-if="filteredEmpty"
      kind="empty"
      title="条件に合うジョブがありません"
      message="絞り込みの条件を変えるか、解除してください。"
      data-testid="j1-state-filtered-empty"
    >
      <v-btn variant="outlined" @click="resetFilters">条件を解除</v-btn>
    </StateBlock>
    <JobsTable
      v-else
      :sort="sort"
      :rows="rows"
      :items-length="itemsLength"
      :page="params.page"
      :items-per-page="params.itemsPerPage"
      @update:sort="setSort"
      @update:page="setPage"
      @update:items-per-page="setItemsPerPage"
      @action="onRowAction"
    />

    <template #loading>
      <p class="sr-only" role="status">{{ TEXTS.loadingLabel }}</p>
      <JobsTable
        :sort="sort"
        :rows="[]"
        :items-length="0"
        :page="params.page"
        :items-per-page="params.itemsPerPage"
        loading
        data-testid="j1-state-loading"
      />
    </template>

    <template #empty-actions>
      <v-btn variant="tonal" :to="{ name: ROUTE_NAMES.sources }">データソースへ移動</v-btn>
    </template>
  </ListPage>

  <JobCancelDialog ref="cancelDialog" @reload="refresh" />
</template>

<style scoped>
.jobs-page__spacer {
  flex: 1;
}
</style>
