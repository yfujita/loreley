<script setup lang="ts">
// 回転の印と文言(読み込み中・生成中の段階)。読み上げは画面の 1 か所で行うので、role を持たない(CV 6 章)。
defineProps<{ text: string }>()
</script>

<template>
  <p class="busy-line">
    <span class="busy-line__spinner" aria-hidden="true" />
    {{ text }}
  </p>
</template>

<style scoped>
.busy-line {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 28px;
  margin: 0;
  color: rgb(var(--v-theme-on-surface-variant));
}
.busy-line__spinner {
  flex: none;
  width: 16px;
  height: 16px;
  border: 2px solid rgb(var(--v-theme-primary-container));
  border-top-color: rgb(var(--v-theme-primary));
  border-radius: 50%;
  animation: busy-line-spin 0.9s linear infinite;
}
@keyframes busy-line-spin {
  to {
    transform: rotate(360deg);
  }
}
@media (prefers-reduced-motion: reduce) {
  .busy-line__spinner {
    animation: none;
  }
}
</style>
