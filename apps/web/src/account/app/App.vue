<script setup lang="ts">
// `/account/` のルート。画面の間の移動はどれもページごとの読み込みなので、ルーターを持たず、パスで画面を選ぶ。
import type { Component } from 'vue'

import LoginPage from '@/account/pages/LoginPage.vue'
import PasswordPage from '@/account/pages/PasswordPage.vue'
import TokensPage from '@/account/pages/TokensPage.vue'
import { discardPageWhenUserSwitches } from '@/shared/api/currentUser'
import { reloadWhenRestoredFromHistory } from '@/shared/lib/pageNavigation'
import AppSnackbar from '@/shared/ui/AppSnackbar.vue'

const PAGES: ReadonlyMap<string, Component> = new Map<string, Component>([
  ['/account/password', PasswordPage],
  ['/account/tokens', TokensPage],
])
// ほかのパスは、ログイン画面にする(ログイン済みなら検索画面へ移る)。
const page = PAGES.get(window.location.pathname.replace(/\/$/, '')) ?? LoginPage

reloadWhenRestoredFromHistory()
// ログイン画面は前の利用者の内容を持たないので、読み直さない(入力中の値を消さない)。
if (page !== LoginPage) discardPageWhenUserSwitches({ allowsGuest: false })
</script>

<template>
  <v-app>
    <component :is="page" />
    <AppSnackbar />
  </v-app>
</template>

<style>
:root {
  --q-shadow-menu: 0 4px 12px rgba(26, 37, 48, 0.16);
}
/* 地は白。Search・Chat と同じ。 */
.v-application {
  background: rgb(var(--v-theme-surface));
}
</style>
