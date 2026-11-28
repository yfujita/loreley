<script setup lang="ts">
// S4 データソース編集(AF-1)。route のパラメータ `sourceId` で本体を `:key` する。
// Vue Router は、ルートパラメータだけが変わる遷移(`/sources/a/edit` → `/sources/b/edit`。戻る・進む・URL の直接変更)では
// 同じコンポーネントを再利用する。ID が変わったら本体を作り直し、前の ID の入力・エラー・送信状態を残さない(E 5.8)。
import { computed } from 'vue'
import { useRoute } from 'vue-router'

import SourceEditView from '@/admin/features/sources/components/SourceEditView.vue'

const route = useRoute()
const sourceId = computed(() => {
  const param = route.params.sourceId
  return Array.isArray(param) ? param.join('/') : (param ?? '')
})
</script>

<template>
  <SourceEditView :key="sourceId" :source-id="sourceId" />
</template>
