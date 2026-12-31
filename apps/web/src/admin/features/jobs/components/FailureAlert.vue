<script setup lang="ts">
// J2 の見出しの下のアラート(失敗の理由・リース切れ・ロック解放済み・終了通知の後の取消。jobs 2.3・2.5・2.6・2.9)。
// 文面は `jobAlerts` の純関数が決める。読み込み後の情報なので `role="status"`(取得失敗の `alert` ではない。jobs 2.13)。
import { computed } from 'vue'

import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import PageAlert from '@/shared/ui/PageAlert.vue'

import type { JobAlertView } from '@/admin/features/jobs/models/jobAlerts'

const props = defineProps<{
  alert: JobAlertView
  sourceId: string
}>()

const linkTarget = computed(() => {
  switch (props.alert.link?.kind) {
    case 'source-edit':
      return { name: ROUTE_NAMES.sourceEdit, params: { sourceId: props.sourceId } }
    case 'documents':
      return { name: ROUTE_NAMES.documents, query: { source: props.sourceId } }
    case 'source-detail':
      return { name: ROUTE_NAMES.sourceDetail, params: { sourceId: props.sourceId } }
    default:
      return null
  }
})
</script>

<template>
  <PageAlert :type="alert.type" role="status" :title="alert.title" :data-testid="alert.testid">
    <p v-for="paragraph in alert.paragraphs" :key="paragraph">{{ paragraph }}</p>
    <template v-if="alert.link !== null && linkTarget !== null" #actions>
      <v-btn variant="outlined" size="small" :to="linkTarget">{{ alert.link.label }}</v-btn>
    </template>
  </PageAlert>
</template>
