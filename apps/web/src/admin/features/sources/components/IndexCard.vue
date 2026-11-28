<script setup lang="ts">
// S2「インデックス」カード(AF-15。sources 1.7): 登録文書数と、文書の確認(X1)へのリンク。
// 登録文書数は、インデックスの状態を問わない全文書(抽出失敗・要約未生成を含む。B 3.1)。取得できないときは「—」+「取得できません」。
import { computed } from 'vue'

import DetailCard from '@/admin/components/detail-card/DetailCard.vue'
import KeyValueList, { type KeyValueItem } from '@/admin/components/key-value-list/KeyValueList.vue'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import type { CellState } from '@/admin/lib/unavailable'
import { formatCount } from '@/shared/lib/number'

const props = defineProps<{
  sourceId: string
  documentCount: CellState<number>
}>()

const items = computed<KeyValueItem[]>(() => {
  const cell = props.documentCount
  if (cell.kind === 'value')
    return [
      {
        key: 'documentCount',
        label: '登録文書数',
        value: `${formatCount(cell.value)} 件`,
        note: '抽出失敗・要約未生成の文書を含む、すべての文書の件数です。',
      },
    ]
  return [
    {
      key: 'documentCount',
      label: '登録文書数',
      value: null,
      emptyLabel: cell.kind === 'unavailable' ? '取得できません' : '読み取れません',
      note: cell.kind === 'unavailable' ? '取得できません' : undefined,
    },
  ]
})
</script>

<template>
  <DetailCard title="インデックス" testid="s2-index-card">
    <KeyValueList :items="items" />
    <template #footer>
      <router-link :to="{ name: ROUTE_NAMES.documents, query: { source: sourceId } }"
        >スキップ・抽出失敗などを確認する(文書の確認)</router-link
      >
    </template>
  </DetailCard>
</template>
