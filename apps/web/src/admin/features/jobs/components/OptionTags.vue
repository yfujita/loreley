<script setup lang="ts">
// 起動時の指定が「あり」のジョブの、枠線の小さなタグ(J1。jobs 1.3。導出。ゲート C 承認済み)。「強制削除」(赤)・「再書き込み」(琥珀)。
// 一覧では幅の都合で「モード」を省いた略記。正式名は読み上げ用の文言で補う(「強制削除モードあり」)。
defineProps<{
  forceDelete: boolean
  rewriteMode: boolean
}>()
</script>

<template>
  <span v-if="forceDelete || rewriteMode" class="option-tags">
    <v-chip
      v-if="forceDelete"
      class="option-tags__tag"
      variant="outlined"
      color="on-error-container"
      >強制削除<span class="sr-only">モードあり</span></v-chip
    >
    <v-chip
      v-if="rewriteMode"
      class="option-tags__tag"
      variant="outlined"
      color="on-warning-container"
      >再書き込み<span class="sr-only">モードあり</span></v-chip
    >
  </span>
</template>

<style scoped>
.option-tags {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 4px;
  vertical-align: middle;
}
.option-tags__tag {
  height: 20px;
  padding: 0 6px;
  font-size: 0.6875rem;
  font-weight: 600;
  line-height: 1;
}
</style>
