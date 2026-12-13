<script setup lang="ts">
// Q1 検索・結果(SFE 14 章)。条件は URL が持ち、ここは取得と部品をつなぐ。
// 結果・状態ブロック・ページングは、まだ表示しない(SearchShell の既定のスロットに足す)。
import { computed, nextTick, useTemplateRef, watchEffect } from 'vue'

import SearchForm from '@/search/components/SearchForm.vue'
import SearchShell from '@/search/components/SearchShell.vue'
import SourceFilter from '@/search/components/SourceFilter.vue'
import { useSearchConditions } from '@/search/composables/useSearchConditions'
import { viewOf } from '@/search/lib/searchParams'
import { hasNoSources, toSourceListState } from '@/search/lib/sourceListState'
import { searchTitle } from '@/search/lib/title'
import { useSearchDocuments } from '@/search/queries/documents'
import { useSearchSources } from '@/search/queries/sources'

const { conditions, submit, setSources } = useSearchConditions({
  refetchSearch: () => void search.refetch(),
})
const search = useSearchDocuments(conditions)
const sources = useSearchSources()

const searchForm = useTemplateRef<InstanceType<typeof SearchForm>>('searchForm')
const sourceFilter = useTemplateRef<InstanceType<typeof SourceFilter>>('sourceFilter')

const view = computed(() => viewOf(conditions.value))
const sourceListState = computed(() =>
  toSourceListState({
    sources: sources.data.value?.items,
    error: sources.error.value,
    retryingError: sources.retryingError.value,
  }),
)
const isSourceUnregistered = computed(() => hasNoSources(sourceListState.value))
// 未登録の案内(顔の画像)を出す画面では、キャラクターを重ねない(UI v0.2 5.8)。
const isMascotShown = computed(() => view.value === 'idle' && !isSourceUnregistered.value)

watchEffect(() => {
  document.title = searchTitle(conditions.value)
})

// 押したボタンは選択がなくなると消えるので、残る操作にフォーカスを移す(UI 8 章)。
async function clearSources(): Promise<void> {
  await setSources([])
  await nextTick()
  if (!sourceFilter.value?.focusOperation()) searchForm.value?.focusKeyword()
}
</script>

<template>
  <SearchShell :view="view" :is-mascot-shown="isMascotShown">
    <template #search>
      <SearchForm
        ref="searchForm"
        :keyword="conditions.keyword"
        :is-keyword-too-long="conditions.isKeywordTooLong"
        @submit="submit"
      >
        <template #filters>
          <SourceFilter
            ref="sourceFilter"
            :selected-ids="conditions.sourceIds"
            :list-state="sourceListState"
            @apply="setSources"
            @clear="clearSources"
            @retry="sources.refetch()"
          />
        </template>
      </SearchForm>
    </template>

    <div v-if="view === 'idle' && !isSourceUnregistered" class="guide" data-testid="q1-state-idle">
      <p>キーワードを入力して「検索」を押すと、文書の関連箇所・要約・出典を一覧します。</p>
      <p>データソースだけを選ぶと、そのデータソースの文書を更新日の新しい順に一覧します。</p>
    </div>
  </SearchShell>
</template>

<style scoped>
.guide {
  display: grid;
  gap: 6px;
  text-align: center;
  color: rgb(var(--v-theme-on-surface-variant));
}
.guide p {
  margin: 0;
  text-wrap: balance;
}
@media (max-width: 599px) {
  .guide {
    text-align: left;
  }
}
</style>
