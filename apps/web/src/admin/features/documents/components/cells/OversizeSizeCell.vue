<script setup lang="ts">
// 原本サイズ超過の「原本のサイズ」(documents 6.3): 「412.6 MB」+バイト値(等幅・12px)。
// 分からないとき(`size` なし)は「不明」+補足「サイズが分かる場合だけ表示」。
import { formatByteCount, formatBytes } from '@/shared/lib/number'

import type { OversizeRow } from '@/admin/features/documents/models/documentRows'

defineProps<{ row: OversizeRow }>()
</script>

<template>
  <div>
    <template v-if="row.size !== null">
      <span class="num">{{ formatBytes(row.size) }}</span>
      <span class="oversize-size-cell__sub text-id num text-on-surface-variant">{{
        formatByteCount(row.size)
      }}</span>
    </template>
    <template v-else>
      <span class="text-on-surface-variant">不明</span>
      <span class="oversize-size-cell__sub text-caption-sm text-on-surface-variant"
        >サイズが分かる場合だけ表示</span
      >
    </template>
  </div>
</template>

<style scoped>
.oversize-size-cell__sub {
  display: block;
  font-size: 0.75rem;
}
</style>
