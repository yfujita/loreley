<script setup lang="ts">
// スキップの「回数」(840px 未満の積み表示だけ。840px 以上は文書の補足行に出す)。
import type { SkippedRow } from '@/admin/features/documents/models/documentRows'

defineProps<{ row: SkippedRow }>()
</script>

<template>
  <span class="text-caption-sm">{{ row.attemptsLabel }}</span>
  <span class="attempts-cell__sub text-caption-sm">{{ row.consecutiveSkipsLabel }}</span>
</template>

<style scoped>
.attempts-cell__sub {
  display: block;
}
</style>
