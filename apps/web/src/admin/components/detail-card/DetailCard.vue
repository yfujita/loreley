<script setup lang="ts">
// 詳細画面のカード(DS 6.2): 見出し(`h2`)+本文(`KeyValueList` など)+末尾のリンク(任意)。
// S2 の 4 つのカード・J2 のカードが共有する。`aria-labelledby` は見出しに結ぶ。
import { useId } from 'vue'

defineProps<{
  title: string
  /** `data-testid`(DS 9。`s2-lock-card` など) */
  testid?: string
}>()

const headingId = useId()
</script>

<template>
  <section class="detail-card" :aria-labelledby="headingId" :data-testid="testid">
    <h2 :id="headingId" class="text-section-title detail-card__title">{{ title }}</h2>
    <slot />
    <div v-if="$slots.footer" class="detail-card__footer">
      <slot name="footer" />
    </div>
  </section>
</template>

<style scoped>
.detail-card {
  min-width: 0;
  background: rgb(var(--v-theme-surface));
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 8px;
  overflow: hidden;
}
.detail-card__title {
  margin: 0;
  padding: 12px 16px;
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
.detail-card__footer {
  padding: 10px 16px;
  border-top: 1px solid rgba(var(--v-border-color), 0.08);
}
</style>
