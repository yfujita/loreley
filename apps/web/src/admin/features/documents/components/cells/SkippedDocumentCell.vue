<script setup lang="ts">
// スキップの「文書」(documents 6.1): `external_id`(等幅・折り返す)。補足行: 「試行 N 回 · 連続 M 回 · ジョブ ID」。
// 補足行は 840px 以上で出す(1145px 以上でも。パスを読みやすい幅に保つ)。840px 未満は「回数」「ジョブ」の列に出す。
import type { DocumentsLayout } from '@/admin/features/documents/documentsLayout'
import type { SkippedRow } from '@/admin/features/documents/models/documentRows'

import JobLink from './JobLink.vue'
import TextCell from './TextCell.vue'

defineProps<{ row: SkippedRow; layout: DocumentsLayout }>()
</script>

<template>
  <TextCell :cell="row.externalId" mono />
  <span
    v-if="layout !== 'stacked'"
    class="skipped-document-cell__sub text-caption-sm text-on-surface-variant"
  >
    {{ row.attemptsLabel }} · {{ row.consecutiveSkipsLabel }} ·
    <JobLink :cell="row.lastJobId" />
  </span>
</template>

<style scoped>
.skipped-document-cell__sub {
  display: block;
  margin-top: 2px;
}
</style>
