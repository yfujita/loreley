<script setup lang="ts">
// 直近のジョブ(`last_job_id`)への J2 のリンク。本文内のリンクの操作領域は高さ 24px 以上(WCAG 2.2 の 2.5.8)。
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import type { CellState } from '@/admin/lib/unavailable'

import MissingMark from './MissingMark.vue'

defineProps<{ cell: CellState<string> }>()
</script>

<template>
  <router-link
    v-if="cell.kind === 'value'"
    class="text-id job-link"
    :to="{ name: ROUTE_NAMES.jobDetail, params: { jobId: cell.value } }"
    >{{ cell.value }}</router-link
  >
  <MissingMark v-else :kind="cell.kind" />
</template>

<style scoped>
.job-link {
  display: inline-flex;
  align-items: center;
  min-height: 24px;
}
</style>
