<script setup lang="ts">
// Q1 検索・結果(SFE 14 章)。条件は URL が持ち、ここは取得と部品をつなぐ。
import { computed, nextTick, useTemplateRef, watch, watchEffect } from 'vue'

import ChatLink from '@/search/components/ChatLink.vue'
import NoSourcesState from '@/search/components/NoSourcesState.vue'
import PreviewDialog from '@/search/components/PreviewDialog.vue'
import SearchForm from '@/search/components/SearchForm.vue'
import SearchResults from '@/search/components/SearchResults.vue'
import SearchShell from '@/search/components/SearchShell.vue'
import { useOutOfRangeRedirect } from '@/search/composables/useOutOfRangeRedirect'
import { usePreviewDialog } from '@/search/composables/usePreviewDialog'
import { useResultFocus } from '@/search/composables/useResultFocus'
import { useSearchConditions } from '@/search/composables/useSearchConditions'
import { toPreviewState } from '@/search/lib/previewState'
import { toResultState } from '@/search/lib/resultState'
import { isSearchTarget, viewOf } from '@/search/lib/searchParams'
import { toSourceListState } from '@/search/lib/sourceListState'
import { searchTitle } from '@/search/lib/title'
import { useIsChatEnabled } from '@/search/queries/chatStatus'
import { useDocumentPreview } from '@/search/queries/document'
import { useSearchDocuments } from '@/search/queries/documents'
import { useSearchSources } from '@/search/queries/sources'
import { useIsGuestTab } from '@/shared/api/tabUser'
import { hasNoSources } from '@/shared/lib/sourceFilter'
import SourceFilter from '@/shared/ui/SourceFilter.vue'
import UserMenu from '@/shared/ui/UserMenu.vue'

const { conditions, isSourceLimitNoticeShown, submit, setSources, setPage, replacePage } =
  useSearchConditions({ refetchSearch: () => void search.refetch() })
const search = useSearchDocuments(conditions)
const sources = useSearchSources()
const isChatEnabled = useIsChatEnabled()
const isGuest = useIsGuestTab()
const { pageCorrectionNotice } = useOutOfRangeRedirect({
  conditions,
  settledTotal: search.settledTotal,
  replacePage,
})
const previewDialog = usePreviewDialog(conditions, focusCountRowOrKeyword)
const documentPreview = useDocumentPreview(previewDialog.documentId)

const searchForm = useTemplateRef<InstanceType<typeof SearchForm>>('searchForm')
const sourceFilter = useTemplateRef<InstanceType<typeof SourceFilter>>('sourceFilter')
const searchResults = useTemplateRef<InstanceType<typeof SearchResults>>('searchResults')

// プレビューを閉じただけなので、画面は動かさない。
function focusCountRowOrKeyword(): void {
  if (searchResults.value?.focusCountRowInPlace()) return
  searchForm.value?.focusKeyword({ preventScroll: true })
}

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
const canChooseSources = computed(
  () => sourceListState.value.status === 'ready' && !isSourceUnregistered.value,
)

const resultState = computed(() =>
  toResultState({
    isSearchTarget: isSearchTarget(conditions.value),
    response: search.data.value,
    error: search.error.value,
    retryingError: search.retryingError.value,
    isFetching: search.isFetching.value,
  }),
)
const previewState = computed(() =>
  toPreviewState({
    pages: documentPreview.data.value?.pages,
    error: documentPreview.error.value,
    retryingError: documentPreview.retryingError.value,
    isFetchNextPageError: documentPreview.isFetchNextPageError.value,
    isFetchingNextPage: documentPreview.isFetchingNextPage.value,
  }),
)

const { changePage, retry } = useResultFocus({
  conditions,
  result: resultState,
  setPage,
  refetchSearch: () => search.refetch(),
  focusCountRow: () => searchResults.value?.focusCountRow(),
  focusKeyword: () => searchForm.value?.focusKeyword(),
  isPreviewShown: computed(() => previewDialog.item.value !== null),
})

watchEffect(() => {
  document.title = searchTitle(conditions.value)
})

// 絞り込みの行の操作。なければ入力欄(UI 8 章)。
function focusRemainingOperation(): void {
  if (!sourceFilter.value?.focusOperation()) searchForm.value?.focusKeyword()
}

// 押したボタンは選択がなくなると消えるので、残る操作にフォーカスを移す。
async function clearSources(): Promise<void> {
  await setSources([])
  await nextTick()
  focusRemainingOperation()
}

const hasSourceRetryButton = computed(
  () => sourceListState.value.status === 'error' && sourceListState.value.error.isRetryable,
)
// 一覧の「再試行」は、成功しても再試行できない失敗になってもボタンが消える。利用者が他の要素に移っていたら奪わない。
watch(
  hasSourceRetryButton,
  (isShown, wasShown) => {
    if (wasShown && !isShown && document.activeElement === document.body) focusRemainingOperation()
  },
  { flush: 'post' },
)
</script>

<template>
  <SearchShell :view="view" :is-mascot-shown="isMascotShown">
    <template v-if="isChatEnabled" #chat-link>
      <ChatLink />
    </template>
    <template #user-menu>
      <UserMenu app="search" :form="view === 'idle' ? 'responsive' : 'icon'" />
    </template>
    <template #search>
      <SearchForm
        ref="searchForm"
        :keyword="conditions.keyword"
        :is-keyword-too-long="conditions.isKeywordTooLong"
        :is-keyword-rejected="resultState.status === 'keyword_rejected'"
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

    <SearchResults
      ref="searchResults"
      :result="resultState"
      :keyword="conditions.keyword"
      :page="conditions.page"
      :has-selection="conditions.sourceIds.length > 0"
      :is-source-unregistered="isSourceUnregistered"
      :is-guest="isGuest"
      :can-choose-sources="canChooseSources"
      :is-source-limit-notice-shown="isSourceLimitNoticeShown"
      :page-correction-notice="pageCorrectionNotice"
      @change-page="changePage"
      @retry="retry"
      @choose-sources="sourceFilter?.openMenu()"
      @clear-sources="clearSources"
      @preview="previewDialog.open"
    />

    <PreviewDialog
      :is-open="previewDialog.isOpen.value"
      :item="previewDialog.item.value"
      :preview="previewState"
      @close="previewDialog.close"
      @after-leave="previewDialog.finishClosing"
      @load-more="documentPreview.fetchNextPage()"
      @retry="documentPreview.refetch()"
    />

    <template v-if="view === 'idle'">
      <NoSourcesState v-if="isSourceUnregistered" :is-guest="isGuest" />
      <div v-else class="guide" data-testid="q1-state-idle">
        <p>キーワードを入力して「検索」を押すと、文書の関連箇所・要約・出典を一覧します。</p>
        <p>データソースだけを選ぶと、そのデータソースの文書を更新日の新しい順に一覧します。</p>
      </div>
    </template>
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
