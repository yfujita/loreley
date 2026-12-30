<script setup lang="ts">
// 閲覧できるデータソースがないときの状態ブロック(UI 5.8)。未入力の案内の代わりに出す。Admin への導線は出さない。
// データソースが未登録の場合と、区別しない(認証の設計 11 章)。
import { noSourcesAdvice } from '@/shared/lib/sourceFilter'
import StateIllustration from '@/shared/ui/StateIllustration.vue'
import { mdiDatabaseOutline } from '@/shared/theme/icons'
import StateBlock from '@/shared/ui/StateBlock.vue'

defineProps<{ isGuest: boolean }>()
</script>

<template>
  <StateBlock
    kind="empty"
    class="no-sources"
    title="閲覧できるデータソースがありません"
    :message="noSourcesAdvice(isGuest)"
    data-testid="q1-state-no-sources"
  >
    <template #illustration>
      <StateIllustration face="face-smile" :icon="mdiDatabaseOutline" tone="neutral" />
    </template>
  </StateBlock>
</template>

<style scoped>
/* `StateBlock` の上の余白(40px)より、検索欄の下を詰める(モック)。 */
.no-sources.state-block {
  padding-top: 24px;
}
.no-sources :deep(h2) {
  text-wrap: balance;
  word-break: auto-phrase;
}
.no-sources :deep(p) {
  text-wrap: pretty;
}
</style>
