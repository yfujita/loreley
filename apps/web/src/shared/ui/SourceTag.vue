<script setup lang="ts">
// データソースの静的なタグ(UI 5.4・5.6)。閉じるボタンは持たない。
import { mdiDatabaseOutline } from '@/shared/theme/icons'

defineProps<{ sourceId: string }>()
</script>

<template>
  <span class="source-tag">
    <v-icon class="source-tag__icon" :icon="mdiDatabaseOutline" size="14" />
    <span class="source-tag__id">{{ sourceId }}</span>
  </span>
</template>

<style scoped>
.source-tag {
  display: inline-flex;
  align-items: flex-start;
  gap: 4px;
  max-width: 100%;
  min-height: 24px;
  padding: 3px 8px 3px 6px;
  border: 1px solid rgba(var(--v-border-color), 0.4);
  border-radius: 4px;
  background: rgb(var(--v-theme-surface));
  font-family: var(--font-mono);
  font-size: 0.75rem;
  line-height: 16px;
  vertical-align: middle;
}
.source-tag__icon {
  margin-top: 1px;
  color: rgb(var(--v-theme-on-surface-variant));
}
/* 長い ID(最大 256 文字)は、省略せずタグの中で折り返す。 */
.source-tag__id {
  min-width: 0;
  overflow-wrap: anywhere;
}
</style>
