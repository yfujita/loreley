<script setup lang="ts">
// 日時のセル(12px。DS 4.9)。値がなければ「—」。値がないことが正常の列は、`noneText` を文字で出す(DOC-P-1。
// 「—」は「読めない・取得できない」に使うので、見た目で区別する)。
import type { CellState } from '@/admin/lib/unavailable'
import TimeText from '@/shared/ui/TimeText.vue'

import MissingMark from './MissingMark.vue'

defineProps<{
  cell: CellState<string>
  /** 値がない(`none`)ときに、「—」の代わりに出す文字 */
  noneText?: string
}>()
</script>

<template>
  <span v-if="cell.kind === 'value'" class="date-cell"><TimeText :value="cell.value" /></span>
  <span
    v-else-if="cell.kind === 'none' && noneText !== undefined"
    class="text-on-surface-variant"
    >{{ noneText }}</span
  >
  <MissingMark v-else :kind="cell.kind" />
</template>

<style scoped>
.date-cell {
  font-size: 0.75rem;
  white-space: nowrap;
}
</style>
