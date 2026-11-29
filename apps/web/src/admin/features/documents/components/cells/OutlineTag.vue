<script setup lang="ts">
// 枠線のタグ(DS 4.1 の `tag--outline`): 「既存」(warning)・「新規」「Crawler」「Indexer」(中立)。文言で伝える(色だけにしない)。
withDefaults(defineProps<{ tone?: 'neutral' | 'warning' }>(), { tone: 'neutral' })
</script>

<template>
  <v-chip
    class="outline-tag"
    variant="outlined"
    :color="tone === 'warning' ? 'on-warning-container' : 'on-surface-variant'"
    ><slot
  /></v-chip>
</template>

<style scoped>
/* 高さ 24px(DS 4.1。`size="small"` の既定は 26px) */
.outline-tag {
  height: 24px;
  font-size: 0.75rem;
  font-weight: 600;
  line-height: 1;
}
</style>
