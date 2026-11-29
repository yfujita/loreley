<script setup lang="ts">
// 登録文書数(AF-15。documents 3 章): 20px / 600 の等幅数字+「件」。取得できないときは「—」+視覚的に隠した「取得できません」。
// 読み込み中はスケルトン。
import type { CountTabCount } from '@/admin/components/count-tabs/countTabs'
import { formatCount } from '@/shared/lib/number'

defineProps<{ count: CountTabCount }>()
</script>

<template>
  <div class="source-document-count">
    <span class="text-caption-sm text-on-surface-variant">登録文書数</span>
    <span v-if="count.kind === 'loading'" class="source-document-count__value" role="status">
      <span class="skeleton-line source-document-count__skeleton" aria-hidden="true" />
      <span class="sr-only">登録文書数を読み込み中</span>
    </span>
    <span v-else class="source-document-count__value">
      <template v-if="count.kind === 'value'">
        <span class="text-stat-value">{{ formatCount(count.value) }}</span>
        <span class="text-on-surface-variant"> 件</span>
      </template>
      <template v-else
        ><span class="text-stat-value text-on-surface-variant">—</span
        ><span class="sr-only">取得できません</span></template
      >
    </span>
  </div>
</template>

<style scoped>
.source-document-count {
  display: grid;
}
.source-document-count__skeleton {
  width: 72px;
  height: 24px;
  margin-top: 4px;
}
</style>
