<script setup lang="ts">
// U1 のユーザー一覧の表(認証の画面仕様 5.1)。行の操作は置かず、ユーザー名のリンクから U3 に入る。
// 幅 840〜1144px は「更新日時」を隠す(DS 4.3)。840px 未満は行をカード状に積む。
import { computed } from 'vue'
import { useDisplay } from 'vuetify'

import AdminDataTable from '@/admin/components/data-table/AdminDataTable.vue'
import {
  COLUMN_PRIORITY,
  filterColumnsByPriority,
} from '@/admin/components/data-table/columnPriority'
import type { AdminColumn, AdminSort } from '@/admin/components/data-table/tableModel'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import StatusTag from '@/shared/ui/StatusTag.vue'
import TimeText from '@/shared/ui/TimeText.vue'

import type { UserRow } from '@/admin/features/users/models/userRow'

defineProps<{
  rows: readonly UserRow[]
  loading?: boolean
}>()

const sort = defineModel<AdminSort>('sort', { default: null })

const COLUMNS: readonly AdminColumn[] = [
  { key: 'username', title: 'ユーザー名', sortable: true, priority: COLUMN_PRIORITY.id },
  { key: 'roleLabel', title: 'ロール', priority: COLUMN_PRIORITY.status },
  { key: 'status', title: '状態', priority: COLUMN_PRIORITY.status },
  { key: 'sourceScopeLabel', title: '閲覧範囲', priority: COLUMN_PRIORITY.count },
  { key: 'updatedAt', title: '更新日時', sortable: true, priority: COLUMN_PRIORITY.other },
]

const { mobile, lgAndUp } = useDisplay()
const columns = computed(() =>
  mobile.value || lgAndUp.value
    ? COLUMNS
    : filterColumnsByPriority(COLUMNS, COLUMN_PRIORITY.action),
)

function rowTestid(row: UserRow): string {
  return `u1-row-${row.username}`
}
</script>

<template>
  <AdminDataTable
    v-model:sort="sort"
    class="users-table"
    :columns="columns"
    :items="rows"
    item-key="username"
    caption="ユーザー一覧"
    :row-testid="rowTestid"
    :loading="loading"
    must-sort
    data-testid="u1-users-table"
  >
    <template #[`item.username`]="{ item }">
      <span class="users-table__name" :class="{ 'users-table__name--stacked': mobile }">
        <router-link
          class="text-id users-table__link"
          :class="{ 'users-table__link--tap': mobile }"
          :to="{ name: ROUTE_NAMES.userEdit, params: { username: item.username } }"
          >{{ item.username }}</router-link
        >
        <span v-if="item.isSelf" class="text-caption-sm text-on-surface-variant">(自分)</span>
        <span v-if="item.isGuest" class="text-caption-sm text-on-surface-variant"
          >(未ログインの利用者)</span
        >
      </span>
    </template>
    <template #[`item.status`]="{ item }">
      <StatusTag kind="user" :value="item.status" />
    </template>
    <template #[`item.updatedAt`]="{ item }">
      <TimeText :value="item.updatedAt" />
    </template>
  </AdminDataTable>
</template>

<style scoped>
/* 64 文字のユーザー名があっても、ほかの列の短い語は折らない(ユーザー名の列が折り返して縮む) */
.users-table :deep(th),
.users-table :deep(td) {
  white-space: nowrap;
}
.users-table__name {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0 6px;
  min-width: 0;
}
/* カード状に積むときは値が右寄せなので、折り返した行もそろえる */
.users-table__name--stacked {
  justify-content: flex-end;
}
/* 64 文字のユーザー名は折り返す */
.users-table__link {
  overflow-wrap: anywhere;
  white-space: normal;
}
.users-table__link--tap {
  display: inline-flex;
  align-items: center;
  min-height: 44px;
}
</style>
