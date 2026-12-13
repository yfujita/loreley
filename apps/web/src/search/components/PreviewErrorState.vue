<script setup lang="ts">
// 本文の最初の読み込みの失敗(UI 6.5)。見つからない(404)と、取得の失敗。
import { computed } from 'vue'

import { describePreviewError } from '@/search/components/errorText'
import StateIllustration from '@/search/components/StateIllustration.vue'
import type { SearchErrorView } from '@/search/lib/errorView'
import { mdiAlertCircleOutline, mdiRefresh } from '@/shared/theme/icons'
import StateBlock from '@/shared/ui/StateBlock.vue'

const props = defineProps<{
  error: SearchErrorView
  isRetrying: boolean
}>()

const emit = defineEmits<{ retry: [] }>()

const text = computed(() => describePreviewError(props.error.kind))

// `aria-disabled` のボタンは押せてしまうので、送信中はここで無視する。
function retry(): void {
  if (!props.isRetrying) emit('retry')
}
</script>

<template>
  <StateBlock
    kind="error"
    class="preview-error"
    :title="text.title"
    :message="text.message"
    :note="error.note ?? undefined"
    :heading-level="3"
    :data-testid="error.kind === 'document_not_found' ? 'q2-state-notfound' : 'q2-state-error'"
  >
    <template #illustration>
      <StateIllustration
        class="preview-error__face"
        :face="error.isRetryable ? 'face-surprised' : 'face-pout'"
        :icon="mdiAlertCircleOutline"
        tone="error"
      />
    </template>
    <v-btn
      v-if="error.isRetryable"
      variant="outlined"
      :prepend-icon="mdiRefresh"
      :aria-disabled="isRetrying ? 'true' : undefined"
      @click="retry"
    >
      {{ isRetrying ? '再試行しています' : '再試行' }}
    </v-btn>
  </StateBlock>
</template>

<style scoped>
/* ダイアログの中の顔は小さくする(UI v0.2 1.4)。 */
.preview-error__face {
  --q-face-size: 80px;
}
.preview-error :deep(h3) {
  text-wrap: balance;
  word-break: auto-phrase;
}
.preview-error :deep(p) {
  text-wrap: pretty;
}
</style>
