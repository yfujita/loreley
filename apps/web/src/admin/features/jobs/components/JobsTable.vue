<script setup lang="ts">
// J1 のジョブ一覧の表(jobs 1.2・1.3。サーバー側のページ・並べ替え)。
// 列: ジョブ ID(J2 へ)・データソース(S2 へ)・種別・起動・状態・開始・終了・(操作=取消)。
// 列の省略は viewport ではなく表を載せるカードの幅で決める(DS 4.3・jobs 1.3。サイドバーの有無などでカード幅が変わるため):
// カード幅 920px 未満は「データソース」「種別・起動」「終了」を隠し、ジョブ ID の下に補足行を出す。720px 未満は「取消」をアイコンのみにする。
// 840px 未満(viewport。Vuetify の `mobile`)は行をカード状に積み、列は省略しない。
import { computed, ref } from 'vue'
import { useDisplay } from 'vuetify'

import AdminDataTableServer from '@/admin/components/data-table/AdminDataTableServer.vue'
import {
  COLUMN_PRIORITY,
  filterColumnsByPriority,
} from '@/admin/components/data-table/columnPriority'
import RowActions from '@/admin/components/data-table/RowActions.vue'
import type { AdminColumn, AdminSort } from '@/admin/components/data-table/tableModel'
import { useContainerWidth } from '@/admin/composables/useContainerWidth'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import { mdiCancel } from '@/shared/theme/icons'
import TimeText from '@/shared/ui/TimeText.vue'

import { JOB_ROW_ACTION_ID, type JobRow } from '@/admin/features/jobs/models/jobRow'
import JobStatusCell from './JobStatusCell.vue'
import OptionTags from './OptionTags.vue'

/** 全 7 列が収まるカード幅(実測 916px。フォントにより変わるので実装時に再測定する。jobs 1.3) */
const FULL_COLUMNS_MIN_WIDTH = 920
/** 「取消」をアイコンのみにするカード幅の下限(DS 4.3) */
const TEXT_ACTION_MIN_WIDTH = 720

defineProps<{
  rows: readonly JobRow[]
  /** 条件に合う全件数(窓の上限で切り詰めた値) */
  itemsLength: number
  page: number
  itemsPerPage: 25 | 50 | 100
  /** 初回読み込み中: 表と同じ列構成のスケルトン */
  loading?: boolean
}>()

const sort = defineModel<AdminSort>('sort', { default: null })

const emit = defineEmits<{
  'update:page': [page: number]
  'update:itemsPerPage': [itemsPerPage: 25 | 50 | 100]
  action: [id: string, row: JobRow]
}>()

const COLUMNS: readonly AdminColumn[] = [
  { key: 'jobId', title: 'ジョブ ID', priority: COLUMN_PRIORITY.id },
  { key: 'sourceId', title: 'データソース', priority: COLUMN_PRIORITY.other },
  { key: 'kind', title: '種別・起動', priority: COLUMN_PRIORITY.other },
  { key: 'status', title: '状態', priority: COLUMN_PRIORITY.status },
  // 列の key は API の項目名(`sort=queued_at`)。表示は開始日時(実行待ちは「受付」)
  { key: 'queued_at', title: '開始', sortable: true, priority: COLUMN_PRIORITY.date },
  { key: 'finishedAt', title: '終了', priority: COLUMN_PRIORITY.other },
  { key: 'actions', title: '', align: 'end', priority: COLUMN_PRIORITY.action },
]

const wrapper = ref<HTMLElement | null>(null)
const cardWidth = useContainerWidth(wrapper)
const { mobile } = useDisplay()

// 幅を測れていない間(0)は、省略しない。
const measured = computed(() => cardWidth.value > 0)
const compact = computed(
  () => !mobile.value && measured.value && cardWidth.value < FULL_COLUMNS_MIN_WIDTH,
)
const iconOnly = computed(
  () => !mobile.value && measured.value && cardWidth.value < TEXT_ACTION_MIN_WIDTH,
)
const columns = computed(() =>
  compact.value ? filterColumnsByPriority(COLUMNS, COLUMN_PRIORITY.action) : COLUMNS,
)

function rowTestid(row: JobRow): string {
  return `j1-row-${row.jobId}`
}

/** 補足行(「demo-handbook · クロール(手動)」)。列を省略する幅で、省いた情報を残す。 */
function subline(row: JobRow): string {
  const kind =
    row.typeLabel === null
      ? null
      : row.triggerLabel === null
        ? row.typeLabel
        : `${row.typeLabel}(${row.triggerLabel})`
  return [row.sourceId, kind].filter((part) => part !== null).join(' · ')
}

function hasActions(row: JobRow): boolean {
  return row.actions.some((action) => action.visible)
}
</script>

<template>
  <div ref="wrapper" class="jobs-table">
    <AdminDataTableServer
      v-model:sort="sort"
      :columns="columns"
      :items="rows"
      item-key="jobId"
      caption="ジョブ一覧。開始日時の新しい順"
      :items-length="itemsLength"
      :page="page"
      :items-per-page="itemsPerPage"
      :row-testid="rowTestid"
      :loading="loading"
      must-sort
      data-testid="j1-jobs-table"
      @update:page="emit('update:page', $event)"
      @update:items-per-page="emit('update:itemsPerPage', $event)"
    >
      <template #[`item.jobId`]="{ item }">
        <router-link
          class="text-id jobs-table__link jobs-table__nowrap"
          :class="{ 'jobs-table__link--tap': mobile }"
          :to="{ name: ROUTE_NAMES.jobDetail, params: { jobId: item.jobId } }"
          >{{ item.jobId }}</router-link
        >
        <span v-if="compact" class="jobs-table__subline text-caption-sm text-on-surface-variant">
          <span class="text-id">{{ subline(item) }}</span>
          <OptionTags :force-delete="item.forceDelete" :rewrite-mode="item.rewriteMode" />
        </span>
      </template>
      <template #[`item.sourceId`]="{ item }">
        <router-link
          class="text-id jobs-table__link jobs-table__nowrap"
          :to="{ name: ROUTE_NAMES.sourceDetail, params: { sourceId: item.sourceId } }"
          >{{ item.sourceId }}</router-link
        >
      </template>
      <template #[`item.kind`]="{ item }">
        <span v-if="item.typeLabel === null" class="text-on-surface-variant"
          >—<span class="sr-only">読み取れません</span></span
        >
        <template v-else>
          <span>{{ item.typeLabel }}</span>
          <span v-if="item.triggerLabel !== null" class="jobs-table__sub text-caption-sm">{{
            item.triggerLabel
          }}</span>
        </template>
        <OptionTags :force-delete="item.forceDelete" :rewrite-mode="item.rewriteMode" />
      </template>
      <template #[`item.status`]="{ item }">
        <JobStatusCell :view="item.statusView" />
        <span
          v-if="item.stalledUnavailable"
          class="jobs-table__sub text-caption-sm text-on-surface-variant"
          >リース切れの判定を取得できません</span
        >
      </template>
      <template #[`item.queued_at`]="{ item }">
        <span v-if="item.startedAt !== null" class="jobs-table__time"
          ><TimeText :value="item.startedAt"
        /></span>
        <span v-else-if="item.queuedAt !== null" class="jobs-table__time"
          >受付 <TimeText :value="item.queuedAt"
        /></span>
        <span v-else class="text-on-surface-variant"
          >—<span class="sr-only">記録がありません</span></span
        >
      </template>
      <template #[`item.finishedAt`]="{ item }">
        <span class="jobs-table__time"
          ><TimeText :value="item.finishedAt" empty-label="まだ終了していません"
        /></span>
      </template>
      <template #[`header.actions`]>
        <span class="sr-only">操作</span>
      </template>
      <template #[`item.actions`]="{ item }">
        <RowActions
          v-if="hasActions(item)"
          :actions="item.actions"
          :target="item.jobId"
          :primary-id="JOB_ROW_ACTION_ID.cancel"
          :icon-only="iconOnly"
          :primary-icon="mdiCancel"
          @action="emit('action', $event, item)"
        />
        <span v-else class="sr-only">{{ item.noActionNote }}</span>
      </template>
    </AdminDataTableServer>
  </div>
</template>

<style scoped>
.jobs-table {
  min-width: 0;
}
/* 本文内のリンクの操作領域は高さ 24px 以上(WCAG 2.2 の 2.5.8。jobs 1.7) */
.jobs-table__link {
  display: inline-flex;
  align-items: center;
  min-height: 24px;
}
/* ジョブ ID は折り返さない(jobs 1.3) */
.jobs-table__nowrap {
  white-space: nowrap;
}
/* 840px 未満のカードでは、ジョブ ID のリンクのタップ領域を高さ 44px 以上にする(行の最初の押す対象) */
.jobs-table__link--tap {
  display: inline-flex;
  align-items: center;
  min-height: 44px;
}
.jobs-table__time {
  font-size: 0.75rem;
  white-space: nowrap;
}
.jobs-table__sub {
  display: block;
}
.jobs-table__subline {
  display: flex;
  flex-wrap: wrap;
  gap: 2px 6px;
  align-items: center;
}
</style>
