<script setup lang="ts">
// 結果の注意と失敗の表示(CV 4.5)。`shared/ui/PageAlert.vue` は灰色の種類がなく、失敗のアイコンも違うので、Chat で持つ。
defineProps<{
  tone: 'warning' | 'neutral' | 'error'
  icon: string
  title: string
}>()
</script>

<template>
  <div class="result-notice" :class="`result-notice--${tone}`">
    <v-icon class="result-notice__icon" :icon="icon" size="24" />
    <div class="result-notice__body">
      <p class="result-notice__title">{{ title }}</p>
      <slot />
    </div>
  </div>
</template>

<style scoped>
.result-notice {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 12px 16px;
  border-left: 4px solid;
  border-radius: 4px;
}
.result-notice--warning {
  background: rgb(var(--v-theme-warning-container));
  color: rgb(var(--v-theme-on-warning-container));
  border-color: rgb(var(--v-theme-warning));
}
.result-notice--error {
  background: rgb(var(--v-theme-error-container));
  color: rgb(var(--v-theme-on-error-container));
  border-color: rgb(var(--v-theme-error));
}
.result-notice--neutral {
  background: rgb(var(--v-theme-surface-variant));
  color: rgb(var(--v-theme-on-surface));
  border-color: rgb(var(--v-theme-line-strong));
}
.result-notice__icon {
  margin-top: 1px;
}
.result-notice__body {
  flex: 1;
  min-width: 0;
  overflow-wrap: anywhere;
}
.result-notice__body :deep(p) {
  margin: 0;
}
.result-notice__title {
  font-weight: 600;
}
</style>
