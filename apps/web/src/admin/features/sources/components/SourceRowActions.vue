<script setup lang="ts">
// S1 の行の操作(admin-view 7.4): 主操作+その他(`⋮`)。操作がない行(削除中・状態が読めない)は、操作がない理由を読み上げる。
// 操作の出し分けは `sourceActions`(行モデルが持つ)。実行は `action` で id を渡す(ダイアログを開くのは画面)。
import { computed } from 'vue'

import RowActions from '@/admin/components/data-table/RowActions.vue'
import { mdiPlayCircleOutline } from '@/shared/theme/icons'

import type { SourceRow } from '@/admin/features/sources/models/sourceRow'
import { SOURCE_ACTION_ID } from '@/admin/features/sources/sourceActions'

const props = defineProps<{
  row: SourceRow
  /** 主操作をアイコンのみにする(表のカード幅が狭いとき。DS 4.3) */
  iconOnly?: boolean
}>()

defineEmits<{ action: [id: string] }>()

const hasActions = computed(() => props.row.actions.some((action) => action.visible))
const noActionReason = computed(() =>
  props.row.isDeleting ? '削除中のため操作できません' : '状態を読み取れないため操作できません',
)
</script>

<template>
  <RowActions
    v-if="hasActions"
    :actions="row.actions"
    :target="row.sourceId"
    :primary-id="row.primaryActionId"
    :icon-only="iconOnly && row.primaryActionId === SOURCE_ACTION_ID.crawlStart"
    :primary-icon="mdiPlayCircleOutline"
    @action="$emit('action', $event)"
  />
  <span v-else class="sr-only">{{ noActionReason }}</span>
</template>
