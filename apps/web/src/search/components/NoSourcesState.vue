<script setup lang="ts">
// データソースが未登録のときの状態ブロック(UI 5.8)。未入力の案内の代わりに出す。Admin への導線は出さない。
import StateIllustration from '@/search/components/StateIllustration.vue'
import { mdiDatabaseOutline } from '@/shared/theme/icons'
import StateBlock from '@/shared/ui/StateBlock.vue'
</script>

<template>
  <StateBlock
    kind="empty"
    class="no-sources"
    title="検索できるデータソースがまだありません"
    message="データソースが登録され、文書の取り込みが終わると、ここで検索できるようになります。登録は管理者が行います。"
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
