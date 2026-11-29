<script setup lang="ts">
// 文字列のセル。値がなければ「—」(`MissingMark`)。識別子・形式(MIME タイプ)は等幅(`mono`)。
import type { CellState } from '@/admin/lib/unavailable'

import MissingMark from './MissingMark.vue'

defineProps<{
  cell: CellState<string>
  mono?: boolean
}>()
</script>

<template>
  <span v-if="cell.kind === 'value'" :class="{ 'text-id': mono }">{{ cell.value }}</span>
  <MissingMark v-else :kind="cell.kind" />
</template>
