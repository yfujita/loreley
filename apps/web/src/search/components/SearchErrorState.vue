<script setup lang="ts">
// 検索の失敗の状態ブロック(UI 5.9)。`keyword_too_long` は入力欄に出すので、ここには渡さない。
import { computed } from 'vue'

import StateIllustration from '@/search/components/StateIllustration.vue'
import type { SearchErrorKind, SearchErrorView } from '@/search/lib/errorView'
import { mdiAlertCircleOutline, mdiRefresh } from '@/shared/theme/icons'
import StateBlock from '@/shared/ui/StateBlock.vue'

const props = defineProps<{
  error: SearchErrorView
  isRetrying: boolean
  /** データソースの一覧から選べる(414 の回復操作を切り替える) */
  canChooseSources: boolean
}>()

const emit = defineEmits<{
  retry: []
  chooseSources: []
  clearSources: []
}>()

type Content = { title: string; message: string }

const UNEXPECTED_REJECTION: Content = {
  title: '予期しないエラーが発生しました',
  message: '条件を変えて検索し直すか、ページを開き直してください。',
}

const CONTENTS: Partial<Record<SearchErrorKind, Content>> = {
  unavailable: {
    title: '検索サービスが一時的に利用できません',
    message: 'しばらくしてから再試行してください。',
  },
  unexpected_failure: {
    title: '予期しないエラーが発生しました',
    message: '時間をおいて再試行してください。続く場合は管理者に連絡してください。',
  },
  gateway_unreachable: {
    title: 'サーバーに接続できません',
    message: 'しばらくしてから再試行してください。',
  },
  no_response: {
    title: 'サーバーの応答がありません',
    message: 'しばらくしてから再試行してください。',
  },
  network: {
    title: 'サーバーに接続できません',
    message: 'ネットワークの接続を確かめてから、再試行してください。',
  },
  invalid_sources: {
    title: 'データソースの指定が正しくありません',
    message: 'データソースの選択を外して、検索し直してください。',
  },
}

const content = computed<Content>(() => {
  if (props.error.kind !== 'query_too_long') {
    return CONTENTS[props.error.kind] ?? UNEXPECTED_REJECTION
  }
  return {
    title: '検索条件が長すぎます',
    message: props.canChooseSources
      ? '選ぶデータソースを減らして、検索し直してください。'
      : 'データソースの選択を外して、検索し直してください。',
  }
})

// 条件を減らす操作。414 は、データソースを選べるかどうかで切り替わる。
const recovery = computed(() => {
  const isChoosing = props.error.kind === 'query_too_long' && props.canChooseSources
  if (isChoosing) return { label: 'データソースを選ぶ', run: () => emit('chooseSources') }
  const isClearing = props.error.kind === 'query_too_long' || props.error.kind === 'invalid_sources'
  if (isClearing) return { label: 'データソースの選択を外す', run: () => emit('clearSources') }
  return null
})

// `aria-disabled` のボタンは押せてしまうので、送信中はここで無視する。
function retry(): void {
  if (!props.isRetrying) emit('retry')
}
</script>

<template>
  <StateBlock
    kind="error"
    class="search-error"
    :title="content.title"
    :message="content.message"
    :note="error.note ?? undefined"
    :heading-level="3"
    data-testid="q1-state-error"
  >
    <template #illustration>
      <!-- 再試行で直りうる失敗は驚いた顔、同じ要求では直らない失敗はすねた顔。 -->
      <StateIllustration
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
    <!-- 操作が替わっても同じ要素のままにして、フォーカスを保つ(UI 5.9)。 -->
    <v-btn v-else-if="recovery !== null" variant="tonal" @click="recovery.run">
      {{ recovery.label }}
    </v-btn>
  </StateBlock>
</template>

<style scoped>
.search-error :deep(h3) {
  text-wrap: balance;
  word-break: auto-phrase;
}
.search-error :deep(p) {
  text-wrap: pretty;
}
</style>
