<script setup lang="ts">
// `/account/` の画面の形(認証の画面仕様 2 章)。ログインと要変更のときは上部バーなしの 1 列、ほかは上部バーつき。
import { mdiMagnify } from '@/shared/theme/icons'
import AppLogo from '@/shared/ui/AppLogo.vue'
import UserMenu from '@/shared/ui/UserMenu.vue'

defineProps<{ isBarShown: boolean }>()
</script>

<template>
  <div class="account-layout" :class="isBarShown ? 'account-layout--bar' : 'account-layout--bare'">
    <header v-if="isBarShown" class="account-layout__header">
      <AppLogo class="account-layout__logo" label="アカウント" size="bar" />
      <v-btn class="account-layout__search" variant="text" href="/search/" aria-label="文書を検索">
        <v-icon :icon="mdiMagnify" size="18" start />
        <span class="account-layout__search-label">文書を検索</span>
      </v-btn>
      <UserMenu app="account" />
    </header>
    <main class="account-layout__main">
      <slot />
    </main>
  </div>
</template>

<style scoped>
.account-layout__header {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 72px;
  padding: 0 32px;
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
.account-layout__logo {
  margin-right: auto;
}
.account-layout--bare .account-layout__main {
  max-width: 432px;
  margin-inline: auto;
  padding: 96px 16px 48px;
}
.account-layout--bar .account-layout__main {
  max-width: 784px;
  margin-inline: auto;
  padding: 32px 32px 56px;
}
@media (max-width: 1144px) {
  .account-layout__header {
    padding: 0 24px;
  }
  .account-layout--bar .account-layout__main {
    padding: 24px 24px 48px;
  }
}
@media (max-width: 839px) {
  .account-layout__header {
    padding: 0 16px;
  }
  .account-layout--bar .account-layout__main {
    padding: 24px 16px 48px;
  }
}
@media (max-width: 599px) {
  .account-layout__header {
    gap: 4px;
    height: 56px;
  }
  .account-layout__search {
    width: 44px;
    min-width: 44px;
    height: 44px;
    padding: 0;
  }
  .account-layout__search-label {
    display: none;
  }
  .account-layout__search :deep(.v-icon--start) {
    margin: 0;
  }
  .account-layout--bare .account-layout__main {
    padding-top: 48px;
  }
}
@media (max-height: 479px) {
  .account-layout--bare .account-layout__main {
    padding-top: 24px;
  }
}
</style>
