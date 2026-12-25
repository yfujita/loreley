<script setup lang="ts">
// Chat が設定で無効(CV 2 章)。
import { useTemplateRef } from 'vue'

import { mdiInformationOutline } from '@/shared/theme/icons'
import StateBlock from '@/shared/ui/StateBlock.vue'
import StateIllustration from '@/shared/ui/StateIllustration.vue'

const root = useTemplateRef<HTMLDivElement>('root')
defineExpose({ focus: () => root.value?.focus() })
</script>

<template>
  <!-- 画面の状態が変わったときに、ここへフォーカスを移す。 -->
  <div ref="root" tabindex="-1">
    <StateBlock
      kind="empty"
      title="チャットは無効になっています"
      message="この環境では、質問に回答する機能が有効になっていません。管理者が設定で有効にすると使えます。"
    >
      <template #illustration>
        <StateIllustration face="face-think" :icon="mdiInformationOutline" tone="neutral" />
      </template>
      <v-btn href="/search/">文書を検索</v-btn>
    </StateBlock>
  </div>
</template>
