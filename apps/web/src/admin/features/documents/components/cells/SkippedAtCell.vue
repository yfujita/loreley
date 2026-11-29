<script setup lang="ts">
// スキップの「初回 / 直近」(documents 6.1): 1 行目に初回、2 行目に直近(12px)。
// 840〜1144px は初回の行を省く(見出しも「直近」。省いた日時は、文書ごとの詳細がないため見られない。documents 10 章)。
import { computed } from 'vue'

import type { DocumentsLayout } from '@/admin/features/documents/documentsLayout'
import type { SkippedRow } from '@/admin/features/documents/models/documentRows'

import DateCell from './DateCell.vue'

const props = defineProps<{ row: SkippedRow; layout: DocumentsLayout }>()

const showFirst = computed(() => props.layout !== 'compact')
</script>

<template>
  <span v-if="showFirst" class="skipped-at-cell__line text-caption-sm"
    >初回 <DateCell :cell="row.firstSkippedAt"
  /></span>
  <span class="skipped-at-cell__line text-caption-sm"
    >直近 <DateCell :cell="row.lastSkippedAt"
  /></span>
</template>

<style scoped>
.skipped-at-cell__line {
  display: block;
  white-space: nowrap;
}
</style>
