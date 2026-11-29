<script setup lang="ts">
// スキップの「既存・新規」(documents 6.1・7.2): 「既存」(古い内容で検索に残る)「新規」(検索に未登録)「—」(確認できません)。
// 補足文は、840〜1144px では省き、読み上げ用に残す。
import type { DocumentsLayout } from '@/admin/features/documents/documentsLayout'
import type { SkippedRow } from '@/admin/features/documents/models/documentRows'

import OutlineTag from './OutlineTag.vue'

defineProps<{ row: SkippedRow; layout: DocumentsLayout }>()
</script>

<template>
  <OutlineTag v-if="row.existence === 'existing'" tone="warning">既存</OutlineTag>
  <OutlineTag v-else-if="row.existence === 'new'">新規</OutlineTag>
  <span v-else class="text-on-surface-variant">—</span>
  <span
    class="existence-cell__note text-caption-sm text-on-surface-variant"
    :class="{ 'sr-only': layout === 'compact' }"
    >{{
      row.existence === 'existing'
        ? '古い内容で検索に残る'
        : row.existence === 'new'
          ? '検索に未登録'
          : '確認できません'
    }}</span
  >
</template>

<style scoped>
.existence-cell__note {
  display: block;
  margin-top: 2px;
  white-space: nowrap;
}
</style>
