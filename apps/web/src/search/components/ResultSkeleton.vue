<script setup lang="ts">
// 結果の読み込み中のスケルトン 3 件(UI 5.8)。「検索しています」は件数行の status が読み上げる。
const ROWS = [
  ['46%', '30%', '92%', '78%'],
  ['38%', '26%', '88%', '64%'],
  ['52%', '34%', '95%', '70%'],
]
</script>

<template>
  <div class="result-skeleton" aria-busy="true" data-testid="q1-state-loading">
    <div v-for="(widths, rowIndex) in ROWS" :key="rowIndex" class="result-skeleton__row">
      <span
        v-for="(width, lineIndex) in widths"
        :key="lineIndex"
        class="skeleton-line"
        :style="{ width }"
      />
    </div>
  </div>
</template>

<style scoped>
.result-skeleton {
  display: grid;
  gap: 40px;
}
.result-skeleton__row {
  display: grid;
  gap: 12px;
}
.result-skeleton__row > :first-child {
  height: 18px;
}
@media (max-width: 599px) {
  .result-skeleton {
    gap: 32px;
  }
}
</style>
