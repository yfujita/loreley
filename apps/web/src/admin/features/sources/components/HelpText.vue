<script setup lang="ts">
// 一部を太字にする説明文。
import type { HelpSegment } from '@/admin/features/sources/form/connectors/web'

defineProps<{ segments: readonly HelpSegment[] }>()
</script>

<template>
  <template v-for="(segment, index) in segments" :key="index">
    <template v-if="typeof segment === 'string'">{{ segment }}</template>
    <strong v-else>{{ segment.strong }}</strong>
  </template>
</template>
