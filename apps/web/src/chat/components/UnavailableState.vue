<script setup lang="ts">
// Chat API に接続できない(CV 2 章)。`StateBlock` の error は `role="alert"` を持つ。
import { useTemplateRef } from 'vue'

import { mdiAlertCircleOutline, mdiRefresh } from '@/shared/theme/icons'
import StateBlock from '@/shared/ui/StateBlock.vue'
import StateIllustration from '@/shared/ui/StateIllustration.vue'

const emit = defineEmits<{ retry: [] }>()

const root = useTemplateRef<HTMLDivElement>('root')
defineExpose({ focus: () => root.value?.focus() })
</script>

<template>
  <!-- 画面の状態が変わったときに、ここへフォーカスを移す。 -->
  <div ref="root" tabindex="-1">
    <StateBlock
      kind="error"
      title="チャットに接続できません"
      message="時間をおいて再試行してください。"
    >
      <template #illustration>
        <StateIllustration face="face-surprised" :icon="mdiAlertCircleOutline" tone="error" />
      </template>
      <v-btn :prepend-icon="mdiRefresh" @click="emit('retry')">再試行</v-btn>
      <v-btn variant="outlined" href="/search/">文書を検索</v-btn>
    </StateBlock>
  </div>
</template>
