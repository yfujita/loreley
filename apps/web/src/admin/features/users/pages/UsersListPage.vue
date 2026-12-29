<script setup lang="ts">
// U1 ユーザー一覧(認証の画面仕様 5.1)。
import { ref } from 'vue'
import { useRouter } from 'vue-router'

import type { AdminSort } from '@/admin/components/data-table/tableModel'
import { useRouteTitle } from '@/admin/composables/useRouteTitle'
import type { ActionSpec } from '@/admin/lib/actions'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import ListPage from '@/admin/templates/ListPage.vue'
import { formatCount } from '@/shared/lib/number'
import { mdiRefresh } from '@/shared/theme/icons'
import TimeText from '@/shared/ui/TimeText.vue'

import UsersTable from '@/admin/features/users/components/UsersTable.vue'
import { useUsersListPage } from '@/admin/features/users/composables/useUsersListPage'

const title = useRouteTitle()
const router = useRouter()
const { viewState, rows, refresh } = useUsersListPage()

const CREATE_ACTION_ID = 'create'
const pageActions: readonly ActionSpec[] = [
  {
    id: CREATE_ACTION_ID,
    label: 'ユーザーを登録',
    visible: true,
    disabledReason: null,
    level: 'normal',
  },
]

const TEXTS = {
  loadingLabel: 'ユーザー一覧を読み込み中',
  emptyTitle: 'ユーザーがいません',
  errorTitle: 'ユーザーを取得できません',
}

const sort = ref<AdminSort>({ key: 'username', order: 'asc' })

function goToCreate(): void {
  void router.push({ name: ROUTE_NAMES.userNew })
}
</script>

<template>
  <ListPage
    :title="title"
    :actions="pageActions"
    :primary-action-id="CREATE_ACTION_ID"
    card-label="ユーザー一覧"
    :view-state="viewState"
    :texts="TEXTS"
    testid-prefix="u1"
    @action="goToCreate"
    @retry="refresh"
  >
    <template #toolbar>
      <span v-if="viewState.updatedAt !== null" class="text-body-strong"
        >{{ formatCount(rows.length) }} 人</span
      >
      <span class="users-page__spacer" />
      <span v-if="viewState.updatedAt !== null" class="text-caption-sm text-on-surface-variant">
        最終更新 <TimeText :value="viewState.updatedAt" with-seconds />
      </span>
      <v-btn variant="outlined" size="small" :prepend-icon="mdiRefresh" @click="refresh"
        >更新</v-btn
      >
    </template>

    <UsersTable v-model:sort="sort" :rows="rows" />

    <template #loading>
      <p class="sr-only" role="status">{{ TEXTS.loadingLabel }}</p>
      <UsersTable v-model:sort="sort" :rows="[]" loading data-testid="u1-state-loading" />
    </template>

    <template #empty-actions>
      <v-btn variant="tonal" @click="goToCreate">ユーザーを登録</v-btn>
    </template>
  </ListPage>
</template>

<style scoped>
.users-page__spacer {
  flex: 1;
}
</style>
