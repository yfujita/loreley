<script setup lang="ts">
// 状態のセル(J1 の列・J2 の見出し。jobs 1.3・2.6): ステータスタグ。リース切れは「失敗(リース切れ)」+補足「ロック未解放」。
// `status=null`(ジョブ記録が読めない)はタグを出さず「—」(読み上げは「読み取れません」。取消・再実行も出さない。E 5.9)。
import type { JobStatusView } from '@/admin/features/jobs/models/jobStatus'
import StatusTag from '@/shared/ui/StatusTag.vue'

withDefaults(
  defineProps<{
    view: JobStatusView
    /** タグの下の補足(「ロック未解放」)を出すか。J2 の見出しでは説明文に出すので false */
    showNote?: boolean
  }>(),
  { showNote: true },
)
</script>

<template>
  <span v-if="view.kind === 'unreadable'" class="text-on-surface-variant"
    >—<span class="sr-only">読み取れません</span></span
  >
  <span v-else class="job-status-cell">
    <StatusTag kind="job" :value="view.tag" />
    <span
      v-if="showNote && view.note !== null"
      class="job-status-cell__note text-caption-sm text-on-surface-variant"
      >{{ view.note }}</span
    >
  </span>
</template>

<style scoped>
.job-status-cell {
  display: inline-flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
}
</style>
