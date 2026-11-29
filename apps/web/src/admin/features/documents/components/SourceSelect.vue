<script setup lang="ts">
// X1 のデータソース選択(documents 2 章): ラベル「データソース」のセレクト(`FilterBar`)。
// 削除中のデータソースは「(削除中)」を添えて選べなくする。未選択のときは「選択してください」を出す。
// 変更すると、タブは保ったまま 1 ページ目に戻って再取得し、URL を更新する(画面が `useListParams` で行う)。
import { computed } from 'vue'

import FilterBar, { type FilterField } from '@/admin/components/filter-bar/FilterBar.vue'

import {
  sourceOptionTitle,
  type SourceOption,
} from '@/admin/features/documents/models/sourceOptions'

const props = defineProps<{
  options: readonly SourceOption[]
  /** 選択中のデータソース。未選択は null */
  modelValue: string | null
}>()

const emit = defineEmits<{ 'update:modelValue': [sourceId: string] }>()

const UNSELECTED = ''

const fields = computed<FilterField[]>(() => [
  {
    key: 'source',
    label: 'データソース',
    options: [
      ...(props.modelValue === null ? [{ title: '選択してください', value: UNSELECTED }] : []),
      ...props.options.map((option) => ({
        title: sourceOptionTitle(option),
        value: option.sourceId,
        disabled: option.deleting,
      })),
    ],
    value: props.modelValue ?? UNSELECTED,
  },
])

function onChange(_key: string, value: string): void {
  if (value !== UNSELECTED) emit('update:modelValue', value)
}
</script>

<template>
  <FilterBar :fields="fields" @change="onChange">
    <template v-if="$slots.trailing" #trailing><slot name="trailing" /></template>
  </FilterBar>
</template>
