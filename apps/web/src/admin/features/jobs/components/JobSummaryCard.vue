<script setup lang="ts">
// J2「概要」カード(AF-8。jobs 2.4): 種別・起動・起動時の指定と再開(クロールのみ)・受付 / 開始 / 終了・リース期限(実行中・リース切れのとき)。
// 起動時の指定は、ジョブ記録の受付時の指定(導出。ゲート C 承認済み)。「あり」は枠線タグ、記録がない(null)ときは「記録なし」。
import { computed } from 'vue'

import type { JobDetailResponse } from '@/admin/api'
import DetailCard from '@/admin/components/detail-card/DetailCard.vue'
import KeyValueList, { type KeyValueItem } from '@/admin/components/key-value-list/KeyValueList.vue'
import { formatLeaseExpiry } from '@/admin/lib/leaseExpiry'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import TimeText from '@/shared/ui/TimeText.vue'

import { jobTypeLabel, triggerLabel } from '@/admin/features/jobs/models/jobLabels'
import { resumeView } from '@/admin/features/jobs/models/resumeView'

const props = defineProps<{ job: JobDetailResponse }>()

const isCrawl = computed(() => props.job.job_type === 'crawl')
const showLeaseExpiry = computed(() => props.job.status === 'running')

const resume = computed(() => resumeView(props.job))

const items = computed<KeyValueItem[]>(() => [
  {
    key: 'type',
    label: '種別',
    value: jobTypeLabel(props.job.job_type),
    emptyLabel: '読み取れません',
  },
  {
    key: 'trigger',
    label: '起動',
    value: triggerLabel(props.job.trigger),
    emptyLabel: '読み取れません',
  },
  ...(isCrawl.value ? [{ key: 'options', label: '起動時の指定' }] : []),
  ...(resume.value === null ? [] : [{ key: 'resume', label: '再開' }]),
  { key: 'period', label: '受付 / 開始 / 終了' },
  ...(showLeaseExpiry.value ? [{ key: 'lease', label: 'リース期限' }] : []),
])

type OptionRow = { key: string; label: string; value: boolean | null; tone: 'error' | 'warning' }
const optionRows = computed<OptionRow[]>(() => [
  { key: 'force', label: '強制削除モード', value: props.job.force_delete, tone: 'error' },
  { key: 'rewrite', label: '再書き込みモード', value: props.job.rewrite_mode, tone: 'warning' },
])

// リース切れ(`stalled=true`)は、日時に「(期限切れ)」を添える。期限が読めないときの文言も `formatLeaseExpiry` に任せる。
const leaseExpiry = computed(() => {
  const expiry = formatLeaseExpiry(props.job.lease_expires_at, {
    expired: props.job.stalled === true,
    queued: false,
  })
  return expiry.kind === 'datetime' && props.job.stalled === true
    ? { ...expiry, text: `${expiry.text}(期限切れ)` }
    : expiry
})
</script>

<template>
  <DetailCard title="概要" testid="j2-summary">
    <KeyValueList :items="items">
      <template #value-options>
        <span class="job-summary__options">
          <template v-for="(row, index) in optionRows" :key="row.key">
            <span v-if="index > 0" aria-hidden="true">/</span>
            <span class="job-summary__option">
              {{ row.label }}:
              <v-chip
                v-if="row.value === true"
                class="job-summary__chip"
                variant="outlined"
                :color="row.tone === 'error' ? 'on-error-container' : 'on-warning-container'"
                >あり</v-chip
              >
              <template v-else-if="row.value === false">なし</template>
              <span v-else class="text-on-surface-variant">記録なし</span>
            </span>
          </template>
        </span>
      </template>
      <template v-if="resume !== null" #value-resume>
        <span class="job-summary__resume" data-testid="j2-resume">
          <span>{{ resume.headline }}</span>
          <span v-if="resume.resumedFromJobId !== null">
            再開元:
            <router-link
              class="text-id"
              :to="{ name: ROUTE_NAMES.jobDetail, params: { jobId: resume.resumedFromJobId } }"
              >{{ resume.resumedFromJobId }}</router-link
            >
          </span>
          <span v-if="resume.detail !== null">{{ resume.detail }}</span>
        </span>
      </template>
      <template #value-period>
        <TimeText :value="job.queued_at" /> / <TimeText :value="job.started_at" /> /
        <TimeText :value="job.finished_at" empty-label="まだ終了していません" />
      </template>
      <template #value-lease>
        <time v-if="leaseExpiry.kind === 'datetime'" class="num" :datetime="leaseExpiry.iso">{{
          leaseExpiry.text
        }}</time>
        <template v-else>{{ leaseExpiry.text }}</template>
      </template>
    </KeyValueList>
  </DetailCard>
</template>

<style scoped>
.job-summary__resume {
  display: grid;
  gap: 2px;
  min-width: 0;
}
.job-summary__options {
  display: inline-flex;
  flex-wrap: wrap;
  gap: 4px 8px;
  align-items: center;
}
.job-summary__option {
  display: inline-flex;
  gap: 4px;
  align-items: center;
}
.job-summary__chip {
  height: 20px;
  padding: 0 6px;
  font-size: 0.75rem;
  font-weight: 600;
}
</style>
