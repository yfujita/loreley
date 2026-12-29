<script setup lang="ts">
// Chat View への導線(Search View UI v0.3)。同じタブで移り、検索の条件は引き継がない。
import { mdiMessageTextOutline } from '@/shared/theme/icons'
</script>

<template>
  <!-- 狭い幅ではアイコンだけになる(SearchShell)ので、名前を固定する。 -->
  <v-btn variant="text" href="/chat/" aria-label="チャットで質問">
    <v-icon :icon="mdiMessageTextOutline" size="18" start />
    <span class="chat-link__label">チャットで質問</span>
  </v-btn>
</template>
