<script setup lang="ts">
// J2「登録結果」カード(AF-9。jobs 2.8): 列挙・登録(新規・更新の内訳)・スキップ・原本サイズ超過・エラー(抽出失敗)の件数ブロック。
// スキップ・原本サイズ超過・エラーの値は、データソースの文書の確認(X1)へのリンク。見出しの右の枠線タグで、集計の途中か確定済みかを示す。
// 件数・`partial`・`phase` が読めない(null)ものは「—」(E 5.9)。
// 途中から再開したジョブの件数は実行全体の分なので、そのことを添える(jobs 2.8)。
import { computed } from 'vue'

import type { Registration, RegistrationPhase } from '@/admin/api'
import DetailCard from '@/admin/components/detail-card/DetailCard.vue'
import StatList, { type StatItem } from '@/admin/components/stat-list/StatList.vue'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import { formatCount } from '@/shared/lib/number'

const props = defineProps<{
  registration: Registration | null
  sourceId: string
  /** 登録結果の記録がないとき(null)の説明を、実行待ちかどうかで変える */
  queued: boolean
  /** 途中から再開したジョブか */
  resumed: boolean
}>()

const PHASE_LABELS: Readonly<Record<RegistrationPhase, string>> = {
  final: '確定',
  in_progress: '集計の途中',
  incomplete: '途中までの値',
}

// 未知の値(Admin API が読めない値を通すことがある)は、空のタグを出さず、タグごと出さない。
const phaseLabel = computed(() => {
  const phase = props.registration?.phase
  if (phase === null || phase === undefined || !Object.hasOwn(PHASE_LABELS, phase)) return null
  return PHASE_LABELS[phase]
})

function documentsLocation(tab: string): NonNullable<StatItem['to']> {
  return { name: ROUTE_NAMES.documents, query: { source: props.sourceId, tab } }
}

const items = computed<StatItem[]>(() => {
  const registration = props.registration
  if (registration === null) return []
  const { created_count: created, updated_count: updated } = registration
  const registered = created === null || updated === null ? null : created + updated
  return [
    { key: 'enumerated', label: '列挙', value: registration.enumerated_count },
    {
      key: 'registered',
      label: '登録',
      value: registered,
      ...(registered !== null && {
        note: `新規 ${formatCount(created ?? 0)} · 更新 ${formatCount(updated ?? 0)}`,
      }),
    },
    {
      key: 'skipped',
      label: 'スキップ',
      value: registration.skipped_count,
      ...(registration.skipped_count !== null && { to: documentsLocation('skipped') }),
    },
    {
      key: 'oversize',
      label: '原本サイズ超過',
      value: registration.oversize_count,
      ...(registration.oversize_count !== null && { to: documentsLocation('oversize') }),
    },
    {
      key: 'error',
      label: 'エラー(抽出失敗)',
      value: registration.error_count,
      ...(registration.error_count !== null && { to: documentsLocation('extract-failed') }),
    },
  ]
})
</script>

<template>
  <DetailCard title="登録結果" testid="j2-registration">
    <template v-if="phaseLabel !== null" #title-aside>
      <v-chip class="registration-card__phase" variant="outlined" color="on-surface-variant">{{
        phaseLabel
      }}</v-chip>
    </template>
    <div v-if="registration !== null" class="registration-card__stats">
      <StatList :items="items" />
      <p
        v-if="resumed"
        class="registration-card__resumed-note text-caption-sm text-on-surface-variant"
      >
        中断の前に処理した文書を含む件数です。
      </p>
    </div>
    <p v-else class="registration-card__empty text-on-surface-variant">
      {{
        queued
          ? 'ジョブの実行が始まると、登録結果がここに表示されます。'
          : '登録結果の記録がありません。'
      }}
    </p>
    <template v-if="registration !== null" #footer>
      <router-link :to="{ name: ROUTE_NAMES.documents, query: { source: sourceId } }"
        >スキップ・原本サイズ超過・抽出失敗の文書を確認する(文書の確認)</router-link
      >
    </template>
  </DetailCard>
</template>

<style scoped>
.registration-card__stats {
  padding: 16px;
}
.registration-card__resumed-note {
  margin: 8px 0 0;
}
.registration-card__empty {
  margin: 0;
  padding: 12px 16px;
}
.registration-card__phase {
  height: 22px;
  padding: 0 8px;
  font-size: 0.75rem;
  font-weight: 600;
}
</style>
