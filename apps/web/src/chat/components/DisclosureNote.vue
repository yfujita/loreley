<script setup lang="ts">
// 外部送信の説明(CF 3.1・CV 3.2)。Chat を使える間は常に出し、閉じる操作は置かない。
import { mdiInformationOutline } from '@/shared/theme/icons'

defineProps<{
  id: string
  llmHost: string
  llmModel: string
  /** 会話がある間に送り先が変わった */
  isDestinationChanged: boolean
}>()
</script>

<template>
  <p :id="id" class="disclosure-note">
    <v-icon class="disclosure-note__icon" :icon="mdiInformationOutline" size="16" />
    <span>
      <!-- 改行で空白が入らないように、強調と本文を続けて書く。 -->
      <strong v-if="isDestinationChanged">送り先が変わりました。</strong
      >質問、この会話のすべて、検索で見つかった社内文書の内容は
      <strong>{{ llmHost }}(モデル {{ llmModel }})</strong>
      に送られます。回答は誤ることがあるので、出典を開いて確かめてください。
    </span>
  </p>
</template>

<style scoped>
.disclosure-note {
  display: flex;
  gap: 6px;
  margin: 8px 8px 0;
  font-size: 0.75rem;
  line-height: 1.125rem;
  color: rgb(var(--v-theme-on-surface-variant));
  text-align: left;
}
.disclosure-note__icon {
  margin-top: 1px;
}
.disclosure-note strong {
  color: rgb(var(--v-theme-on-surface));
  font-weight: 600;
  overflow-wrap: anywhere;
}
@media (max-width: 599px) {
  .disclosure-note {
    margin-inline: 4px;
  }
}
</style>
