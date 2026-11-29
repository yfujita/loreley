<script setup lang="ts">
// バイト数のセル(抽出失敗の「サイズ」。右揃え・等幅数字。MB / KB 表記。documents 6.2)。値がなければ「—」。
import { formatBytes } from '@/shared/lib/number'
import type { CellState } from '@/admin/lib/unavailable'

import MissingMark from './MissingMark.vue'

defineProps<{ cell: CellState<number> }>()
</script>

<template>
  <span v-if="cell.kind === 'value'" class="num">{{ formatBytes(cell.value) }}</span>
  <MissingMark v-else :kind="cell.kind" />
</template>
