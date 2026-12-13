<script setup lang="ts">
// 結果の一覧。枠を持たず、行の間は余白だけ(UI v0.2 5.6)。
import type { DocumentSearchItem } from '@/search/api'
import ResultRow from '@/search/components/ResultRow.vue'

defineProps<{
  items: readonly DocumentSearchItem[]
  /** 前の結果を残したまま、取得している */
  isBusy: boolean
}>()

const emit = defineEmits<{ preview: [item: DocumentSearchItem, trigger: HTMLElement] }>()
</script>

<template>
  <ol class="result-list" data-testid="q1-results" :aria-busy="isBusy ? 'true' : undefined">
    <li v-for="item in items" :key="item.document_id">
      <ResultRow
        :item="item"
        :is-busy="isBusy"
        @preview="(previewItem, trigger) => emit('preview', previewItem, trigger)"
      />
    </li>
  </ol>
</template>

<style scoped>
.result-list {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 40px;
  margin: 0;
  padding: 0;
  list-style: none;
}
@media (max-width: 599px) {
  .result-list {
    gap: 32px;
  }
}
</style>
