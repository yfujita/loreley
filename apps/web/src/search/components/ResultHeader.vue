<script setup lang="ts">
// 件数行(見出し・件数の status・何件目か)と、その下の補足・案内(UI 5.5・5.8)。
// 件数の `role="status"` は、中身が空でも常に DOM に置く(後から足すと、読み上げられないことがある)。
import { computed, useTemplateRef } from 'vue'

import type { PageCorrectionNotice } from '@/search/composables/useOutOfRangeRedirect'
import { MAX_PAGE, MAX_RESULT_WINDOW, resultRange } from '@/search/lib/pagination'
import { hasResultArea, shownResponse, type ResultState } from '@/search/lib/resultState'
import { formatCount } from '@/shared/lib/number'
import PageAlert from '@/shared/ui/PageAlert.vue'

const props = defineProps<{
  headingId: string
  /** 最後に実行したキーワード */
  keyword: string
  result: ResultState
  pageCorrectionNotice: PageCorrectionNotice | null
}>()

const row = useTemplateRef<HTMLElement>('row')
const heading = useTemplateRef<HTMLElement>('heading')

const hasHeading = computed(() => hasResultArea(props.result))
const headingText = computed(() =>
  props.keyword === '' ? '選んだデータソースの文書' : `「${props.keyword}」の検索結果`,
)

const response = computed(() => shownResponse(props.result))
const isSearching = computed(
  () =>
    props.result.status === 'loading' ||
    (props.result.status === 'ready' && props.result.isRefetching),
)
// 取得中は、前の結果の件数を読み上げない。
const count = computed(() => {
  if (isSearching.value || response.value === null) return null
  const { total } = response.value
  return { total, ...resultRange(response.value) }
})

const note = computed(() => {
  if (response.value === null || response.value.total === 0) return null
  if (props.keyword === '') return '更新日の新しい順に並んでいます。'
  const hasScore = response.value.items.some((item) => item.score !== null)
  return hasScore
    ? 'スコアは、この検索の中で関連の強さを比べるための値です。ほかの検索のスコアとは比べられません。'
    : null
})
const isOverLimit = computed(
  () => response.value !== null && response.value.total > MAX_RESULT_WINDOW,
)

/** 画面の位置を変えずに、見出しにフォーカスする。見出しがなければ `false`。 */
function focusHeadingInPlace(): boolean {
  if (heading.value === null) return false
  heading.value.focus({ preventScroll: true })
  return true
}

/** 件数行が画面の上に来るようにスクロールし、見出しにフォーカスする。 */
function focusHeading(): void {
  row.value?.scrollIntoView({ block: 'start' })
  focusHeadingInPlace()
}

defineExpose({ focusHeading, focusHeadingInPlace })
</script>

<template>
  <div class="result-header">
    <div ref="row" class="result-header__row">
      <h2
        v-if="hasHeading"
        :id="headingId"
        ref="heading"
        class="result-header__heading"
        tabindex="-1"
      >
        {{ headingText }}
      </h2>
      <p class="result-header__status num" role="status" data-testid="q1-result-count">
        <span v-if="isSearching" class="result-header__searching">検索しています</span>
        <template v-else-if="count !== null">
          <span class="result-header__count">{{ formatCount(count.total) }} 件</span>
          <span v-if="count.total > 0" class="sr-only">
            見つかりました。{{ formatCount(count.first) }} から
            {{ formatCount(count.last) }} 件目を表示しています。
          </span>
          <span v-else class="sr-only">条件に合う文書は見つかりませんでした。</span>
        </template>
      </p>
      <p
        v-if="count !== null && count.total > 0"
        class="result-header__range num"
        aria-hidden="true"
      >
        {{ formatCount(count.first) }}–{{ formatCount(count.last) }} 件目を表示
      </p>
    </div>
    <p v-if="note !== null" class="result-header__note">{{ note }}</p>
    <PageAlert
      v-if="isOverLimit"
      type="info"
      class="result-header__alert"
      data-testid="q1-notice-over-limit"
    >
      <p>
        表示できるのは先頭の {{ formatCount(MAX_RESULT_WINDOW) }} 件({{ formatCount(MAX_PAGE) }}
        ページ)までです。キーワードを足すか、データソースを選んで絞り込んでください。
      </p>
    </PageAlert>
    <PageAlert
      v-if="pageCorrectionNotice !== null && response !== null"
      type="info"
      role="status"
      class="result-header__alert"
      data-testid="q1-notice-out-of-range"
    >
      <p>
        指定のページ({{
          formatCount(pageCorrectionNotice.requestedPage)
        }}
        ページ目)はないため、最後のページ({{ formatCount(pageCorrectionNotice.lastPage) }}
        ページ目)を表示しています。
      </p>
    </PageAlert>
  </div>
</template>

<style scoped>
.result-header p,
.result-header h2 {
  margin: 0;
}
.result-header__row {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 2px 12px;
  scroll-margin-top: 12px;
}
.result-header__heading {
  min-width: 0;
  font-size: 1rem;
  line-height: 1.5rem;
  font-weight: 600;
  overflow-wrap: anywhere;
  text-wrap: balance;
  word-break: auto-phrase;
}
.result-header__count {
  font-weight: 600;
}
.result-header__searching {
  color: rgb(var(--v-theme-on-surface-variant));
}
.result-header__range,
.result-header__note {
  font-size: 0.75rem;
  line-height: 1.125rem;
  color: rgb(var(--v-theme-on-surface-variant));
}
.result-header__range {
  margin-left: auto !important;
}
.result-header__note {
  margin-top: 2px !important;
}
.result-header__alert {
  margin-top: 12px;
}
@media (max-width: 599px) {
  .result-header__range {
    flex-basis: 100%;
    margin-left: 0 !important;
  }
}
</style>
