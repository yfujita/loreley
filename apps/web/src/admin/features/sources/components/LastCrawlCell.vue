<script setup lang="ts">
// S1「最終クロール」列のセル(admin-view 7.3): 1 行目に状態タグ、2 行目に補助文字(日時・補足)。
// 削除中の行は、タグ「削除中」と削除ジョブの状態の補足文。値がない理由(未実行・取得できない・読めない)は文言で区別する。
import StatusTag from '@/shared/ui/StatusTag.vue'
import TimeText from '@/shared/ui/TimeText.vue'

import type { SourceRow } from '@/admin/features/sources/models/sourceRow'

defineProps<{ row: SourceRow }>()
</script>

<template>
  <div v-if="row.deletion !== null" class="last-crawl">
    <StatusTag kind="source" value="deleting" />
    <span class="text-caption-sm text-on-surface-variant">{{ row.deletion.note }}</span>
  </div>
  <span v-else-if="row.statusUnreadable" class="text-on-surface-variant"
    >—<span class="sr-only">読み取れません</span></span
  >
  <span v-else-if="row.lastCrawl.kind === 'never'" class="text-on-surface-variant"
    >未実行<span class="sr-only">(クロールの記録がありません)</span></span
  >
  <span v-else-if="row.lastCrawl.kind === 'unavailable'" class="text-on-surface-variant"
    >—<span class="sr-only">取得できません</span></span
  >
  <span v-else-if="row.lastCrawl.kind === 'unreadable'" class="text-on-surface-variant"
    >—<span class="sr-only">読み取れません</span></span
  >
  <div v-else class="last-crawl">
    <StatusTag kind="job" :value="row.lastCrawl.tag" />
    <span
      v-if="row.lastCrawl.note !== null || row.lastCrawl.time !== null"
      class="text-caption-sm text-on-surface-variant"
    >
      <template v-if="row.lastCrawl.note !== null">{{ row.lastCrawl.note }}</template>
      <template v-if="row.lastCrawl.note !== null && row.lastCrawl.time !== null"> · </template>
      <template v-if="row.lastCrawl.time !== null"
        ><!-- 「開始」と日時の間の空白は、テンプレートの末尾の空白として捨てられるので、式で置く -->
        <template v-if="row.lastCrawl.time.prefix !== null"
          >{{ row.lastCrawl.time.prefix }}{{ ' ' }}</template
        ><TimeText :value="row.lastCrawl.time.iso"
      /></template>
    </span>
  </div>
</template>

<style scoped>
.last-crawl {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
}
</style>
