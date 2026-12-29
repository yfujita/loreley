<script setup lang="ts">
// 影響の警告枠(DS 4.8): 確認ダイアログで、操作の結果(消えるもの・起きること)を箇条書きで示す。
// `error` は取り返しのつかない影響(強制削除・削除)、`warning` は準備を伴う影響(再書き込み・ロック解放)。
// 色だけに頼らない(見出し文言+アイコン)。`role` は付けない(ダイアログの本文の一部)。
import { computed } from 'vue'

import { mdiAlertOutline, mdiCloseOctagonOutline } from '@/shared/theme/icons'

const props = defineProps<{
  tone: 'error' | 'warning'
  /** 見出し(「次のようになります」「取り消せません」など) */
  title: string
  /** 箇条書き。1 行 1 項目 */
  items: readonly string[]
}>()

const icon = computed(() => (props.tone === 'error' ? mdiCloseOctagonOutline : mdiAlertOutline))
</script>

<template>
  <div class="consequence-box" :class="`consequence-box--${tone}`">
    <p class="consequence-box__title">
      <v-icon :icon="icon" size="18" />
      <span>{{ title }}</span>
    </p>
    <ul>
      <li v-for="item in items" :key="item">{{ item }}</li>
    </ul>
  </div>
</template>

<style scoped>
.consequence-box {
  --container: var(--v-theme-error-container);
  --on-container: var(--v-theme-on-error-container);
  padding: 10px 14px;
  border-radius: 4px;
  background: rgb(var(--container));
  color: rgb(var(--on-container));
  font-size: 0.875rem;
}
.consequence-box--warning {
  --container: var(--v-theme-warning-container);
  --on-container: var(--v-theme-on-warning-container);
}
.consequence-box__title {
  display: flex;
  gap: 6px;
  align-items: center;
  margin: 0 0 4px;
  font-weight: 600;
}
.consequence-box ul {
  margin: 0;
  padding-left: 20px;
}
</style>
