<script setup lang="ts">
// 文書の出典の行(UI 5.6・6.3)。データソース・原文の所在・更新日。結果の行とプレビューで共通。
import { computed } from 'vue'

import SourceTag from '@/search/components/SourceTag.vue'
import TimeText from '@/shared/ui/TimeText.vue'

const props = defineProps<{
  sourceId: string
  url: string | null
  path: string | null
  updatedAt: string | null
}>()

const locations = computed(() => [props.url, props.path].filter((location) => location !== null))
</script>

<template>
  <div class="document-origin">
    <span class="sr-only">出典:</span>
    <SourceTag :source-id="sourceId" />
    <!-- 所在はリンクにしない(原文へのリンクは、結果の行のタイトルだけ)。 -->
    <span v-if="locations.length > 0" class="document-origin__location">
      <span v-for="(location, index) in locations" :key="index">{{ location }}</span>
    </span>
    <span v-if="updatedAt !== null" class="document-origin__updated">
      更新 <TimeText :value="updatedAt" />
    </span>
  </div>
</template>

<style scoped>
.document-origin {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 12px;
}
.document-origin__location {
  display: grid;
  flex: 1 1 240px;
  min-width: 0;
  font-family: var(--font-mono);
  font-size: 0.8125rem;
  line-height: 1.375rem;
  color: rgb(var(--v-theme-on-surface-variant));
  overflow-wrap: anywhere;
}
.document-origin__updated {
  white-space: nowrap;
  font-size: 0.75rem;
  line-height: 1.125rem;
  color: rgb(var(--v-theme-on-surface-variant));
}

@media (max-width: 599px) {
  .document-origin {
    flex-direction: column;
    align-items: flex-start;
  }
  /* 縦並びでは、`flex-basis` が高さになる。 */
  .document-origin__location {
    flex: none;
  }
}
</style>
