<script setup lang="ts">
// 応答のステータスのタグ(opensearch 2.5.1)。色・アイコン・文言(「200 成功」)は `responseStatus.ts` の表から引く。
// 見た目は `StatusTag`(DS 4.1)と同じ(高さ 24px・12px・600)。区分名はステータスの数字と一緒に文言になるので、`StatusTag` の表には載せない。
import { computed } from 'vue'

import { classifyStatus, statusLabel } from '@/admin/features/opensearch/models/responseStatus'

const props = defineProps<{ status: number }>()

const statusClass = computed(() => classifyStatus(props.status))
</script>

<template>
  <v-chip
    class="response-status-tag"
    :color="`${statusClass.tone}-container`"
    :prepend-icon="statusClass.icon"
  >
    {{ statusLabel(status) }}
  </v-chip>
</template>

<style scoped>
.response-status-tag {
  height: 24px;
  font-size: 0.75rem;
  font-weight: 600;
  line-height: 1;
}
</style>
