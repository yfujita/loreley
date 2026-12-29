<script setup lang="ts">
// Chat View のルート。画面は 1 つなので、ルーターを持たない(CFE 1 章)。
import ChatPage from '@/chat/pages/ChatPage.vue'
import { discardPageWhenUserSwitches } from '@/shared/api/currentUser'
import { reloadWhenRestoredFromHistory } from '@/shared/lib/pageNavigation'

reloadWhenRestoredFromHistory()
discardPageWhenUserSwitches()
</script>

<template>
  <v-app>
    <ChatPage />
  </v-app>
</template>

<style>
:root {
  /* 出典のタイトルの青と、入力欄のホバーの影。Search View と同じ値(CV 8 章)。 */
  --q-title: #1a0dab;
  --q-shadow-menu: 0 4px 12px rgba(26, 37, 48, 0.16);
}
/* 地は白 */
.v-application {
  background: rgb(var(--v-theme-surface));
}
</style>
