<script setup lang="ts">
// 「運用上の注意(登録前に確認)」(開閉式。sources v0.4 2.3.5)。閉じて始め、エラーがあっても開かない。
import { OPERATION_NOTES } from '@/admin/features/sources/form/connectors/webHelp'
</script>

<template>
  <details class="source-form__syntax web-notes" data-testid="source-form-web-notes">
    <summary>運用上の注意(登録前に確認)</summary>
    <ul class="web-notes__list text-caption-sm">
      <li v-for="note in OPERATION_NOTES" :key="note.title">
        <strong class="web-notes__title">{{ note.title }}</strong>
        <span>{{ note.detail }}</span>
      </li>
    </ul>
  </details>
</template>

<style scoped>
.web-notes__list {
  display: grid;
  gap: 8px;
  margin: 4px 0 0;
  padding-left: 20px;
}
.web-notes__title {
  display: block;
}
</style>
