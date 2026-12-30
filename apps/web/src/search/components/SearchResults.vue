<script setup lang="ts">
// 結果の領域(件数行・状態ブロック・一覧・ページング)。どれを出すかは `result` で決まる。
import { computed, useId, useTemplateRef } from 'vue'

import type { DocumentSearchItem } from '@/search/api'
import EmptyResult from '@/search/components/EmptyResult.vue'
import ResultHeader from '@/search/components/ResultHeader.vue'
import ResultList from '@/search/components/ResultList.vue'
import ResultPagination from '@/search/components/ResultPagination.vue'
import ResultSkeleton from '@/search/components/ResultSkeleton.vue'
import SearchErrorState from '@/search/components/SearchErrorState.vue'
import type { PageCorrectionNotice } from '@/search/composables/useOutOfRangeRedirect'
import { hasResultArea, shownResponse, type ResultState } from '@/search/lib/resultState'
import { MAX_SOURCE_IDS } from '@/shared/lib/sourceFilter'
import PageAlert from '@/shared/ui/PageAlert.vue'
import TopProgress from '@/shared/ui/TopProgress.vue'

const props = defineProps<{
  result: ResultState
  /** 最後に実行したキーワード */
  keyword: string
  page: number
  hasSelection: boolean
  isSourceUnregistered: boolean
  isGuest: boolean
  canChooseSources: boolean
  /** URL のデータソースが多すぎて、先頭だけで検索している */
  isSourceLimitNoticeShown: boolean
  pageCorrectionNotice: PageCorrectionNotice | null
}>()

const emit = defineEmits<{
  changePage: [page: number]
  retry: []
  chooseSources: []
  clearSources: []
  preview: [item: DocumentSearchItem, trigger: HTMLElement]
}>()

const headingId = useId()
const header = useTemplateRef<InstanceType<typeof ResultHeader>>('header')

const isAreaShown = computed(() => hasResultArea(props.result))
const response = computed(() => shownResponse(props.result))
const isRefetching = computed(() => props.result.status === 'ready' && props.result.isRefetching)

/** 件数行が画面の上に来るようにスクロールし、見出しにフォーカスする。 */
function focusCountRow(): void {
  header.value?.focusHeading()
}

/** 画面の位置を変えずに、件数行の見出しにフォーカスする。見出しがなければ `false`。 */
function focusCountRowInPlace(): boolean {
  return header.value?.focusHeadingInPlace() ?? false
}

defineExpose({ focusCountRow, focusCountRowInPlace })
</script>

<template>
  <section :aria-labelledby="isAreaShown ? headingId : undefined">
    <PageAlert
      v-if="isSourceLimitNoticeShown"
      type="info"
      role="status"
      class="search-results__url-notice"
      data-testid="q1-notice-url-sources"
    >
      <p>
        URL で指定されたデータソースが {{ MAX_SOURCE_IDS }} 件を超えたため、先頭の
        {{ MAX_SOURCE_IDS }} 件で検索しています。
      </p>
    </PageAlert>

    <ResultHeader
      ref="header"
      :heading-id="headingId"
      :keyword="keyword"
      :result="result"
      :page-correction-notice="pageCorrectionNotice"
    />

    <div v-if="isAreaShown" class="search-results__body">
      <TopProgress :active="isRefetching" />
      <ResultSkeleton v-if="result.status === 'loading'" />
      <SearchErrorState
        v-else-if="result.status === 'error'"
        :error="result.error"
        :is-retrying="result.isRetrying"
        :can-choose-sources="canChooseSources"
        @retry="emit('retry')"
        @choose-sources="emit('chooseSources')"
        @clear-sources="emit('clearSources')"
      />
      <template v-else-if="response !== null">
        <EmptyResult
          v-if="response.total === 0"
          :has-selection="hasSelection"
          :is-source-unregistered="isSourceUnregistered"
          :is-guest="isGuest"
          @clear-sources="emit('clearSources')"
        />
        <ResultList
          v-else
          :items="response.items"
          :is-busy="isRefetching"
          @preview="(item, trigger) => emit('preview', item, trigger)"
        />
      </template>
    </div>

    <ResultPagination
      v-if="response !== null && response.total > 0"
      class="search-results__pagination"
      :page="page"
      :offset="response.offset"
      :limit="response.limit"
      :total="response.total"
      @change="emit('changePage', $event)"
    />
  </section>
</template>

<style scoped>
.search-results__url-notice {
  margin-bottom: 12px;
}
.search-results__body {
  position: relative;
  margin-top: 20px;
}
/* 件数行の 12px 下に置く。行の有無で結果の位置が動かないように、余白の中に重ねる。 */
.search-results__body :deep(.top-progress) {
  top: -8px;
}
.search-results__pagination {
  margin-top: 40px;
}
</style>
