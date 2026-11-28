<script setup lang="ts">
// S1 のデータソース一覧の表(admin-view 7.3・7.9。クライアント側のページ・並べ替え)。
// 列: 識別子(S2 へのリンク)・実行周期・登録文書数・最終クロール・操作。
// 幅 840〜1144px は「実行周期」を隠し、約 1010px 未満は「クロール起動」をアイコンのみにする(viewport 基準。DS 4.3・7)。
// 840px 未満は行をカード状に積む(`AdminDataTable` の `mobile`)。
import { computed } from 'vue'
import { useDisplay } from 'vuetify'

import AdminDataTable from '@/admin/components/data-table/AdminDataTable.vue'
import {
  COLUMN_PRIORITY,
  filterColumnsByPriority,
} from '@/admin/components/data-table/columnPriority'
import type { AdminColumn, AdminSort } from '@/admin/components/data-table/tableModel'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import { formatCount } from '@/shared/lib/number'

import type { SourceRow } from '@/admin/features/sources/models/sourceRow'
import LastCrawlCell from './LastCrawlCell.vue'
import SourceRowActions from './SourceRowActions.vue'

defineProps<{
  rows: readonly SourceRow[]
  /** 初回読み込み中: 表と同じ列構成のスケルトン */
  loading?: boolean
}>()

const sort = defineModel<AdminSort>('sort', { default: null })

const emit = defineEmits<{ action: [id: string, row: SourceRow] }>()

const COLUMNS: readonly AdminColumn[] = [
  { key: 'sourceId', title: '識別子', sortable: true, priority: COLUMN_PRIORITY.id },
  { key: 'scheduleCron', title: '実行周期', priority: COLUMN_PRIORITY.other },
  {
    key: 'documentCount',
    title: '登録文書数',
    align: 'end',
    sortable: true,
    priority: COLUMN_PRIORITY.count,
  },
  { key: 'lastCrawl', title: '最終クロール', priority: COLUMN_PRIORITY.status },
  { key: 'actions', title: '', align: 'end', priority: COLUMN_PRIORITY.action },
]

// 840〜1144px(モバイルでなく、lg 未満): 優先順位が最も低い「実行周期」を隠す(詳細 S2 で確認できる)。
// 表のカード幅が 720px 未満(viewport 約 1010px 未満)では「クロール起動」をアイコンのみにする。
const { mobile, lgAndUp, width } = useDisplay()
const columns = computed(() =>
  mobile.value || lgAndUp.value
    ? COLUMNS
    : filterColumnsByPriority(COLUMNS, COLUMN_PRIORITY.action),
)
const iconOnly = computed(() => !mobile.value && width.value < 1010)

function rowTestid(row: SourceRow): string {
  return `s1-row-${row.sourceId}`
}
</script>

<template>
  <AdminDataTable
    v-model:sort="sort"
    class="sources-table"
    :columns="columns"
    :items="rows"
    item-key="sourceId"
    caption="データソース一覧"
    :row-testid="rowTestid"
    :loading="loading"
    must-sort
    data-testid="s1-sources-table"
  >
    <template #[`item.sourceId`]="{ item }">
      <router-link
        class="text-id"
        :class="{ 'sources-table__id-link--tap': mobile }"
        :to="{ name: ROUTE_NAMES.sourceDetail, params: { sourceId: item.sourceId } }"
        >{{ item.sourceId }}</router-link
      >
    </template>
    <template #[`item.scheduleCron`]="{ item }">
      <span v-if="item.scheduleCron !== null" class="text-id">{{ item.scheduleCron }}</span>
      <span v-else class="text-on-surface-variant">手動のみ</span>
    </template>
    <template #[`item.documentCount`]="{ item }">
      <span v-if="item.documentCountCell.kind === 'value'" class="num">{{
        formatCount(item.documentCountCell.value)
      }}</span>
      <span v-else class="text-on-surface-variant"
        >—<span class="sr-only">{{
          item.documentCountCell.kind === 'unavailable' ? '取得できません' : '読み取れません'
        }}</span></span
      >
    </template>
    <template #[`item.lastCrawl`]="{ item }">
      <LastCrawlCell :row="item" />
    </template>
    <template #[`header.actions`]>
      <span class="sr-only">操作</span>
    </template>
    <template #[`item.actions`]="{ item }">
      <SourceRowActions :row="item" :icon-only="iconOnly" @action="emit('action', $event, item)" />
    </template>
  </AdminDataTable>
</template>

<style scoped>
/* 840px 未満のカードでは、識別子のリンクのタップ領域を高さ 44px 以上にする(行の最初の押す対象) */
.sources-table__id-link--tap {
  display: inline-flex;
  align-items: center;
  min-height: 44px;
}
</style>
