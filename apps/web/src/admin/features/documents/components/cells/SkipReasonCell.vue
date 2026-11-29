<script setup lang="ts">
// スキップの「理由」(documents 6.1): 1 行目は日本語の固定文。2 行目は「取得段階 / 登録段階 · 分類名(等幅)」。
// 分類名は `_` の後で折り返す(単語の途中で切らない。最小幅 150px)。
import { computed } from 'vue'

import type { SkippedRow } from '@/admin/features/documents/models/documentRows'

import MissingMark from './MissingMark.vue'

const props = defineProps<{ row: SkippedRow }>()

const codeParts = computed(() =>
  props.row.reason.kind === 'value' && props.row.reason.code !== null
    ? props.row.reason.code.split('_')
    : [],
)
</script>

<template>
  <div v-if="row.reason.kind === 'value'">
    {{ row.reason.summary }}
    <span
      v-if="row.reason.stageLabel !== null || codeParts.length > 0"
      class="skip-reason__sub text-caption-sm text-on-surface-variant"
    >
      {{ row.reason.stageLabel }}
      <template v-if="row.reason.stageLabel !== null && codeParts.length > 0"> · </template>
      <span v-if="codeParts.length > 0" class="skip-reason__code"
        ><template v-for="(part, index) in codeParts" :key="index"
          >{{ part }}<template v-if="index < codeParts.length - 1">_<wbr /></template></template
      ></span>
    </span>
  </div>
  <MissingMark v-else kind="unreadable" />
</template>

<style scoped>
.skip-reason__sub {
  display: block;
}
/* `_` の後(`<wbr>`)でだけ折り返す。`text-id` の `overflow-wrap: anywhere` は使わない */
.skip-reason__code {
  font-family: var(--font-mono);
  font-size: 0.8125rem;
}
</style>
