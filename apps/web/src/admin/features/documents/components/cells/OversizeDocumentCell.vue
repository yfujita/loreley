<script setup lang="ts">
// 原本サイズ超過の「文書」(documents 6.3): `external_id`。補足行: 「初回 日時 · ジョブ ID」(840px 以上。840px 未満は列に出す)。
import type { DocumentsLayout } from '@/admin/features/documents/documentsLayout'
import type { OversizeRow } from '@/admin/features/documents/models/documentRows'

import DateCell from './DateCell.vue'
import JobLink from './JobLink.vue'
import TextCell from './TextCell.vue'

defineProps<{ row: OversizeRow; layout: DocumentsLayout }>()
</script>

<template>
  <TextCell :cell="row.externalId" mono />
  <span
    v-if="layout !== 'stacked'"
    class="oversize-document-cell__sub text-caption-sm text-on-surface-variant"
  >
    初回 <DateCell :cell="row.firstDetectedAt" /> · <JobLink :cell="row.lastJobId" />
  </span>
</template>

<style scoped>
.oversize-document-cell__sub {
  display: block;
  margin-top: 2px;
}
</style>
