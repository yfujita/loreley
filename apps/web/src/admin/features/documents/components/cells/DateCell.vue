<script setup lang="ts">
// 日時のセル(12px。DS 4.9)。値がなければ「—」。
import type { CellState } from '@/admin/lib/unavailable'
import TimeText from '@/shared/ui/TimeText.vue'

import MissingMark from './MissingMark.vue'

defineProps<{ cell: CellState<string> }>()
</script>

<template>
  <span v-if="cell.kind === 'value'" class="date-cell"><TimeText :value="cell.value" /></span>
  <MissingMark v-else :kind="cell.kind" />
</template>

<style scoped>
.date-cell {
  font-size: 0.75rem;
  white-space: nowrap;
}
</style>
