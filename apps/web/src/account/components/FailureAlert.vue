<script setup lang="ts">
// 送信・取得の失敗(認証の画面仕様 1.2・1.3)。
import type { Notice } from '@/account/lib/failureText'
import PageAlert from '@/shared/ui/PageAlert.vue'

defineProps<{ notice: Notice }>()
</script>

<template>
  <PageAlert :type="notice.type" :title="notice.title" role="alert">
    <p v-if="notice.message !== undefined">{{ notice.message }}</p>
    <p v-if="notice.note !== undefined" class="text-caption-sm">{{ notice.note }}</p>
    <slot />
  </PageAlert>
</template>
