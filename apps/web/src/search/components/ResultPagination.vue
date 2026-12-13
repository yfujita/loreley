<script setup lang="ts">
// 何件目かの文と、ページ番号(UI 5.7)。1 ページだけのときは文だけ。
import { computed } from 'vue'
import { useDisplay } from 'vuetify'

import { lastPageOf, resultRange } from '@/search/lib/pagination'
import { formatCount } from '@/shared/lib/number'

const props = defineProps<{
  /** 今の条件のページ(URL の値) */
  page: number
  offset: number
  limit: number
  total: number
}>()

const emit = defineEmits<{ change: [page: number] }>()

const { width } = useDisplay()
// 番号は、600px 未満では 3 個(343px の幅に収める)、それ以上では 7 個。
const totalVisible = computed(() => (width.value < 600 ? 3 : 7))

const range = computed(() => resultRange(props))
const length = computed(() => lastPageOf(props.total))
</script>

<template>
  <nav class="result-pagination" aria-label="検索結果のページ" data-testid="q1-pagination">
    <p class="result-pagination__range num">
      {{ formatCount(range.first) }}–{{ formatCount(range.last) }} 件目 /
      {{ formatCount(total) }} 件
    </p>
    <!-- 外側の `nav` と二重のランドマークにしないため、ロールと名前を付けない(`aria-label=""` は文言なし)。 -->
    <v-pagination
      v-if="length > 1"
      tag="div"
      :role="undefined"
      aria-label=""
      ellipsis="…"
      :model-value="page"
      :length="length"
      :total-visible="totalVisible"
      @update:model-value="emit('change', $event)"
    >
      <template #item="{ isActive, page: label, props: itemProps }">
        <v-btn
          v-bind="itemProps"
          variant="text"
          color="on-surface"
          :aria-current="isActive ? 'page' : undefined"
        >
          {{ label }}
        </v-btn>
      </template>
    </v-pagination>
  </nav>
</template>

<style scoped>
.result-pagination {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px 16px;
}
.result-pagination__range {
  margin: 0;
  font-size: 0.75rem;
  line-height: 1.125rem;
  color: rgb(var(--v-theme-on-surface-variant));
}
.result-pagination :deep(.v-pagination__list) {
  flex-wrap: wrap;
  gap: 4px;
}
.result-pagination :deep(.v-pagination__list > li) {
  margin: 0;
}
.result-pagination :deep(.v-pagination__list .v-btn) {
  width: auto;
  min-width: 36px;
  height: 36px;
  padding: 0 6px;
  border-radius: 4px;
  font-size: 0.875rem;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}
.result-pagination :deep(.v-pagination__item--is-active .v-btn) {
  background: rgb(var(--v-theme-primary));
  color: rgb(var(--v-theme-on-primary)) !important;
}
.result-pagination :deep(.v-pagination__item--is-active .v-btn__overlay) {
  opacity: 0;
}
@media (max-width: 599px) {
  .result-pagination :deep(.v-pagination__list .v-btn) {
    min-width: 44px;
    height: 44px;
  }
}
</style>
