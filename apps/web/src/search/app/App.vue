<script setup lang="ts">
// Search のルート。画面の形は pages の `SearchShell` が持つ(SFE v0.2 4.3)。
import { discardPageWhenUserSwitches } from '@/shared/api/currentUser'
import { reloadWhenRestoredFromHistory } from '@/shared/lib/pageNavigation'

reloadWhenRestoredFromHistory()
discardPageWhenUserSwitches()
</script>

<template>
  <v-app>
    <router-view />
  </v-app>
</template>

<style>
/*
 * Search のアプリの全体に効く値(SFE v0.2 4.4)。共有のテーマの色にはしない(テーマは Admin と 1 組に保つ)。
 * `:root` に置くのは、body 直下に描かれるメニュー・ダイアログにも届くようにするため。
 */
:root {
  /* 結果とプレビューのタイトルの青(UI v0.2 10 章) */
  --q-title: #1a0dab;
  /* DS 2.5 のメニューの影 */
  --q-shadow-menu: 0 4px 12px rgba(26, 37, 48, 0.16);
}
/* 地は白(UI v0.2 10 章) */
.v-application {
  background: rgb(var(--v-theme-surface));
}
</style>
