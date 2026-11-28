<script setup lang="ts">
// DLG-1 の起動オプション 1 つ(強制削除モード・再書き込みモード。admin-view 7.6): 枠付きの行(チェックボックス+タイトル+1 行の説明)。
// オンにすると、その枠の色が変わり、影響の警告枠と確認チェックが開く(確認するまで実行できない)。
import ConfirmCheck from '@/admin/components/confirm-dialog/ConfirmCheck.vue'
import ConsequenceBox from '@/admin/components/confirm-dialog/ConsequenceBox.vue'

defineProps<{
  title: string
  description: string
  /** `error`=強制削除(赤)、`warning`=再書き込み(琥珀) */
  tone: 'error' | 'warning'
  consequenceTitle: string
  consequences: readonly string[]
  confirmLabel: string
  /** 実行中・拒否の後は変更できない */
  disabled?: boolean
}>()

const enabled = defineModel<boolean>('enabled', { default: false })
const confirmed = defineModel<boolean>('confirmed', { default: false })

// オプションをオフにしたら、確認も外す(次にオンにしたとき、もう一度確認させる)。
function onToggle(value: boolean | null): void {
  enabled.value = value === true
  if (!enabled.value) confirmed.value = false
}
</script>

<template>
  <div class="crawl-option" :class="enabled ? `crawl-option--on-${tone}` : undefined">
    <v-checkbox
      :model-value="enabled"
      color="primary"
      density="compact"
      hide-details
      :disabled="disabled"
      @update:model-value="onToggle"
    >
      <template #label>
        <span class="crawl-option__label">
          <span class="text-body-strong">{{ title }}</span>
          <span class="text-caption-sm text-on-surface-variant">{{ description }}</span>
        </span>
      </template>
    </v-checkbox>
    <div v-if="enabled" class="crawl-option__more">
      <ConsequenceBox :tone="tone" :title="consequenceTitle" :items="consequences" />
      <ConfirmCheck v-model="confirmed" :label="confirmLabel" :disabled="disabled" />
    </div>
  </div>
</template>

<style scoped>
.crawl-option {
  padding: 8px 12px;
  border: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
  border-radius: 4px;
}
.crawl-option--on-error {
  border-color: rgb(var(--v-theme-error));
}
.crawl-option--on-warning {
  border-color: rgb(var(--v-theme-warning));
}
.crawl-option__label {
  display: grid;
  gap: 2px;
  opacity: 1;
}
.crawl-option__more {
  display: grid;
  gap: 8px;
  margin-top: 8px;
}
</style>
