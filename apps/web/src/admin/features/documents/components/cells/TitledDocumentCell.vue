<script setup lang="ts">
// 抽出失敗・要約未生成の「文書」(documents 6.2・6.4): `title`(太字。なければ「(タイトルなし)」)+`external_id`(等幅)。
// 補足行(形式)は 840〜1144px で出す(形式の列を省くため)。
import type { CellState } from '@/admin/lib/unavailable'

import type { DocumentsLayout } from '@/admin/features/documents/documentsLayout'

import TextCell from './TextCell.vue'

defineProps<{
  title: string | null
  externalId: CellState<string>
  mimeType: CellState<string>
  layout: DocumentsLayout
}>()
</script>

<template>
  <span v-if="title !== null" class="titled-document-cell__title">{{ title }}</span>
  <span v-else class="titled-document-cell__title text-on-surface-variant">(タイトルなし)</span>
  <TextCell :cell="externalId" mono class="text-on-surface-variant" />
  <span
    v-if="layout === 'compact'"
    class="titled-document-cell__sub text-caption-sm text-on-surface-variant"
  >
    <TextCell :cell="mimeType" mono />
  </span>
</template>

<style scoped>
.titled-document-cell__title {
  display: block;
  font-weight: 600;
  overflow-wrap: anywhere;
}
.titled-document-cell__sub {
  display: block;
  margin-top: 2px;
}
</style>
