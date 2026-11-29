<script setup lang="ts">
// X1 の文書の表(documents 6 章。サーバー側のページ・並べ替え)。タブごとの行型・列の定義(`columns.ts`)から描く。
// 列の省略は viewport 基準(840〜1144px は補足行へ、840px 未満は行を積む。DS 4.3・documents 10 章)。
// 行は `DocumentRowBase`(行型は列の定義だけが知る)で受ける。タブの追加(AF-29)は、定義と列を足すだけで済む。
import { computed } from 'vue'
import { useDisplay } from 'vuetify'

import AdminDataTableServer from '@/admin/components/data-table/AdminDataTableServer.vue'
import type { AdminSort } from '@/admin/components/data-table/tableModel'

import {
  toAdminColumns,
  visibleColumns,
  type DocumentColumn,
} from '@/admin/features/documents/columns'
import { documentsLayoutOf } from '@/admin/features/documents/documentsLayout'
import type { DocumentRowBase } from '@/admin/features/documents/models/documentRows'

const props = defineProps<{
  columns: readonly DocumentColumn[]
  rows: readonly DocumentRowBase[]
  /** 条件に合う全件数(窓の上限で切り詰めた値) */
  itemsLength: number
  page: number
  itemsPerPage: 25 | 50 | 100
  /** 視覚的に隠す `<caption>`(データソースとタブ、並び順を含める。DS 8) */
  caption: string
  /** 初回読み込み中: 表と同じ列構成のスケルトン */
  loading?: boolean
}>()

const sort = defineModel<AdminSort>('sort', { default: null })

const emit = defineEmits<{
  'update:page': [page: number]
  'update:itemsPerPage': [itemsPerPage: 25 | 50 | 100]
}>()

const { mobile, lgAndUp } = useDisplay()
const layout = computed(() => documentsLayoutOf({ mobile: mobile.value, lgAndUp: lgAndUp.value }))
const shown = computed(() => visibleColumns(props.columns, layout.value))
const headers = computed(() => toAdminColumns(shown.value, layout.value))
</script>

<template>
  <AdminDataTableServer
    v-model:sort="sort"
    class="documents-table"
    :columns="headers"
    :items="rows"
    item-key="rowKey"
    :caption="caption"
    :items-length="itemsLength"
    :page="page"
    :items-per-page="itemsPerPage"
    :loading="loading"
    must-sort
    @update:page="emit('update:page', $event)"
    @update:items-per-page="emit('update:itemsPerPage', $event)"
  >
    <template v-for="column in shown" :key="column.key" #[`item.${column.key}`]="{ item }">
      <component :is="column.cell" v-bind="column.cellProps(item, layout)" />
    </template>
  </AdminDataTableServer>
</template>

<style scoped>
/* 列見出しは折り返さない(「既存・新規」が途中で切れない。documents 6 章) */
.documents-table :deep(.v-data-table__th) {
  white-space: nowrap;
}
</style>
