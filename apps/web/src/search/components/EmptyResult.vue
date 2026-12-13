<script setup lang="ts">
// 0 件の状態ブロック(UI 5.8)。
import { computed } from 'vue'

import StateIllustration from '@/search/components/StateIllustration.vue'
import { mdiMagnify } from '@/shared/theme/icons'
import StateBlock from '@/shared/ui/StateBlock.vue'

const props = defineProps<{
  /** データソースを選んで検索した */
  hasSelection: boolean
  /** データソースが 1 件も登録されていない */
  isSourceUnregistered: boolean
}>()

const emit = defineEmits<{ clearSources: [] }>()

const message = computed(() => {
  const advice = props.hasSelection
    ? '別のキーワードで検索するか、データソースの選択を外して検索し直してください。'
    : '別のキーワードで検索し直してください。'
  return props.isSourceUnregistered
    ? `${advice}検索できるデータソースがまだ登録されていません。`
    : advice
})
</script>

<template>
  <StateBlock
    kind="empty"
    class="empty-result"
    title="条件に合う文書は見つかりませんでした"
    :message="message"
    :heading-level="3"
    data-testid="q1-state-empty"
  >
    <template #illustration>
      <StateIllustration face="face-think" :icon="mdiMagnify" tone="neutral" />
    </template>
    <v-btn v-if="hasSelection" variant="tonal" @click="emit('clearSources')">
      データソースの選択を外す
    </v-btn>
  </StateBlock>
</template>

<style scoped>
.empty-result :deep(h3) {
  text-wrap: balance;
  word-break: auto-phrase;
}
.empty-result :deep(p) {
  text-wrap: pretty;
}
</style>
