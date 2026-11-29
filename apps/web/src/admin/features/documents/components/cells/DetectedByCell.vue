<script setup lang="ts">
// 原本サイズ超過の「拒否した側」(documents 6.3): 「Crawler」「Indexer」(枠線のタグ)。未知の値は記録の文字列のまま。
import type { OversizeRow } from '@/admin/features/documents/models/documentRows'

import MissingMark from './MissingMark.vue'
import OutlineTag from './OutlineTag.vue'

defineProps<{ row: OversizeRow }>()
</script>

<template>
  <MissingMark v-if="row.detectedBy === null" kind="unreadable" />
  <OutlineTag v-else-if="row.detectedBy.kind === 'crawler'">Crawler</OutlineTag>
  <OutlineTag v-else-if="row.detectedBy.kind === 'indexer'">Indexer</OutlineTag>
  <OutlineTag v-else>{{ row.detectedBy.text }}</OutlineTag>
</template>
