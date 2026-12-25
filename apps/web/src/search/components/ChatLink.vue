<script setup lang="ts">
// Chat View への導線(Search View UI v0.3)。同じタブで移り、検索の条件は引き継がない。
import { mdiMessageTextOutline } from '@/shared/theme/icons'
</script>

<template>
  <v-btn variant="text" href="/chat/">
    <v-icon :icon="mdiMessageTextOutline" size="18" start />
    チャットで質問
  </v-btn>
</template>
