<script setup lang="ts">
// S2「直近のジョブ」カード(AF-8。sources 1.6): ジョブ ID(J2 へ)・状態・起動・起動時の指定・開始 / 終了。失敗のジョブは理由を 1 行で添える。
// 直近のジョブがない(未実行)ときは、起動を促す文。取得できないとき・ジョブ記録の状態が読めないときは「—」+理由。
import { computed } from 'vue'

import type { JobBrief } from '@/admin/api'
import DetailCard from '@/admin/components/detail-card/DetailCard.vue'
import KeyValueList, { type KeyValueItem } from '@/admin/components/key-value-list/KeyValueList.vue'
import { failureReasonHeadline } from '@/admin/lib/failureReasons'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import StatusTag from '@/shared/ui/StatusTag.vue'
import TimeText from '@/shared/ui/TimeText.vue'

import type { LastCrawlView } from '@/admin/features/sources/models/lastCrawl'

const props = defineProps<{
  sourceId: string
  view: LastCrawlView
}>()

const job = computed<JobBrief | null>(() => (props.view.kind === 'job' ? props.view.job : null))

const TRIGGER_LABELS: Readonly<Record<string, string>> = { manual: '手動', schedule: '定期' }

function triggerText(trigger: JobBrief['trigger']): string | null {
  return trigger === null ? null : (TRIGGER_LABELS[trigger] ?? trigger)
}

/** 「強制削除モード: なし / 再書き込みモード: なし」。ジョブ記録の受付時の指定(AF-8。記録が読めないときは null)。 */
function optionsText(current: JobBrief): string | null {
  if (current.force_delete === null || current.rewrite_mode === null) return null
  const flag = (on: boolean) => (on ? 'あり' : 'なし')
  return `強制削除モード: ${flag(current.force_delete)} / 再書き込みモード: ${flag(current.rewrite_mode)}`
}

const items = computed<KeyValueItem[]>(() => {
  const current = job.value
  if (current === null) return []
  const options = optionsText(current)
  return [
    { key: 'jobId', label: 'ジョブ ID', value: current.job_id },
    { key: 'status', label: '状態' },
    {
      key: 'trigger',
      label: '起動',
      value: triggerText(current.trigger),
      emptyLabel: '読み取れません',
    },
    { key: 'options', label: '起動時の指定', value: options, emptyLabel: '読み取れません' },
    { key: 'period', label: '開始 / 終了' },
  ]
})

const failureText = computed(() =>
  job.value?.status === 'failed' ? failureReasonHeadline(job.value.failure_reason) : null,
)
</script>

<template>
  <DetailCard title="直近のジョブ" testid="s2-last-job-card">
    <KeyValueList v-if="job !== null && view.kind === 'job'" :items="items">
      <template #value-jobId>
        <router-link
          class="text-id"
          :to="{ name: ROUTE_NAMES.jobDetail, params: { jobId: job.job_id } }"
          >{{ job.job_id }}</router-link
        >
      </template>
      <template #value-status>
        <StatusTag kind="job" :value="view.tag" />
        <span
          v-if="failureText !== null"
          class="last-job__note text-caption-sm text-on-surface-variant"
          >{{ failureText }}</span
        >
      </template>
      <template #value-period>
        <TimeText :value="job.started_at" /> / <TimeText :value="job.finished_at" />
      </template>
    </KeyValueList>
    <p v-else-if="view.kind === 'never'" class="last-job__empty text-on-surface-variant">
      まだクロールしていません。「クロール起動」で最初のクロールを実行できます。
    </p>
    <p v-else class="last-job__empty text-on-surface-variant">
      —<span class="sr-only">{{
        view.kind === 'unavailable' ? '取得できません' : '読み取れません'
      }}</span>
      <span v-if="view.kind === 'unavailable'" class="text-caption-sm"
        >直近のジョブを取得できません。</span
      >
    </p>
    <template #footer>
      <router-link :to="{ name: ROUTE_NAMES.jobs, query: { source: sourceId } }"
        >このデータソースのジョブをすべて表示</router-link
      >
    </template>
  </DetailCard>
</template>

<style scoped>
.last-job__note {
  display: block;
}
.last-job__empty {
  margin: 0;
  padding: 24px 16px;
}
</style>
