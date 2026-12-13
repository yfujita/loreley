<script setup lang="ts">
// 読み込んだ本文(UI 6.3・6.4)。続きの読み込み・最後・続きの失敗と、本文がない文書の状態。
import { computed, useTemplateRef, watch } from 'vue'

import { describePreviewError } from '@/search/components/errorText'
import type { PreviewPages } from '@/search/lib/previewState'
import type { SearchErrorView } from '@/search/lib/errorView'
import { formatCountOrDash } from '@/shared/lib/number'
import { mdiAlertOutline, mdiInformationOutline, mdiRefresh } from '@/shared/theme/icons'
import PageAlert from '@/shared/ui/PageAlert.vue'
import StateBlock from '@/shared/ui/StateBlock.vue'

const props = defineProps<{
  pages: PreviewPages
  /** 続きの失敗。失敗していなければ null */
  moreError: SearchErrorView | null
  /** 続きを取得している(失敗の後の再試行を含む) */
  isLoadingMore: boolean
}>()

const emit = defineEmits<{
  /** 続きを取得する。失敗の後の「再試行」も同じ */
  loadMore: []
  /** 本文の領域にフォーカスしてほしい(本文の末尾に操作が残っていない) */
  focusBody: []
}>()

const firstPage = computed(() => props.pages[0])
const lastPage = computed(() => props.pages.at(-1) ?? firstPage.value)
const hasNoContent = computed(() => firstPage.value.content === null)
const isEmpty = computed(() => firstPage.value.total_length === 0)

// 位置と全体の量は API の値をそのまま出し、読み込んだ文字を数えない。
const totalText = computed(() => formatCountOrDash(lastPage.value.total_length))
const hasMore = computed(() => lastPage.value.next_offset !== null)
const amountText = computed(() =>
  hasMore.value
    ? `${totalText.value} 文字のうち ${formatCountOrDash(lastPage.value.next_offset)} 文字を表示しています。`
    : `本文の終わりです(${totalText.value} 文字)。`,
)

// 開いた直後は何も知らせない。続きを足したときに知らせる(失敗はアラートが読み上げる)。
const statusText = computed(() => {
  if (props.isLoadingMore) return '続きを読み込んでいます'
  if (props.moreError !== null || props.pages.length === 1) return ''
  return hasMore.value
    ? `続きを読み込みました(${formatCountOrDash(lastPage.value.next_offset)} / ${totalText.value} 文字)`
    : `続きを読み込みました。本文の終わりです(${totalText.value} 文字)`
})

const moreErrorText = computed(() => {
  if (props.moreError === null) return ''
  const { title, message } = describePreviewError(props.moreError.kind)
  return props.moreError.kind === 'document_not_found' ? `${title}。` : `${title}。${message}`
})

// `aria-disabled` のボタンは押せてしまうので、取得中はここで無視する。
function loadMore(): void {
  if (!props.isLoadingMore) emit('loadMore')
}

// 続きの取得の前後で、押したボタンが消える(失敗のアラートに替わる・最後まで読んだ・再試行が成功した)。
// 落ちたフォーカスだけを拾い、利用者が他の操作に移っていたら奪わない。フォーカスの移動ではスクロールしない。
const footer = useTemplateRef<HTMLElement>('footer')
watch(
  [() => props.pages.length, () => props.moreError === null],
  () => {
    if (document.activeElement !== document.body) return
    const button = footer.value?.querySelector('button')
    if (button) button.focus({ preventScroll: true })
    else emit('focusBody')
  },
  { flush: 'post' },
)

// 失敗のアラートはボタンより背が高く、伸びた分が表示域の外に出るので、失敗したときだけ末尾まで見せる
// (追記の成功では位置を変えない。UI 6.4)。再試行の失敗は `moreError` が残ったまま取得が終わるので、取得中かどうかも見る。
watch(
  () => props.moreError !== null && !props.isLoadingMore,
  (hasFailed) => {
    if (hasFailed) footer.value?.scrollIntoView({ block: 'nearest' })
  },
  { flush: 'post' },
)
</script>

<template>
  <StateBlock
    v-if="hasNoContent"
    kind="empty"
    class="preview-body__state"
    title="本文を抽出できなかったため、プレビューできません"
    message="ファイルの形式や内容によっては、本文を取り出せないことがあります。"
    :icon="mdiAlertOutline"
    :heading-level="3"
    data-testid="q2-state-no-content"
  />
  <StateBlock
    v-else-if="isEmpty"
    kind="empty"
    class="preview-body__state"
    title="本文が空です"
    message="この文書には本文がありません。"
    :icon="mdiInformationOutline"
    :heading-level="3"
    data-testid="q2-state-empty"
  />
  <template v-else>
    <!-- 範囲ごとに 1 つの span にして、続きの追記で読み込んだ文字を作り直さない(SFE 5.8)。 -->
    <div class="preview-body__text" data-testid="q2-content">
      <span v-for="page in pages" :key="page.offset">{{ page.content }}</span>
    </div>

    <div ref="footer" class="preview-body__footer" :aria-busy="isLoadingMore ? 'true' : undefined">
      <p class="preview-body__amount num">{{ amountText }}</p>

      <PageAlert
        v-if="moreError !== null"
        type="error"
        role="alert"
        title="続きを読み込めませんでした"
        class="preview-body__alert"
        data-testid="q2-more-error"
      >
        <p>{{ moreErrorText }}</p>
        <p v-if="moreError.note !== null" class="text-caption-sm">{{ moreError.note }}</p>
        <template v-if="moreError.isRetryable" #actions>
          <v-btn
            variant="outlined"
            size="small"
            :prepend-icon="mdiRefresh"
            :aria-disabled="isLoadingMore ? 'true' : undefined"
            @click="loadMore"
          >
            {{ isLoadingMore ? '再試行しています' : '再試行' }}
          </v-btn>
        </template>
      </PageAlert>
      <v-btn
        v-else-if="hasMore"
        variant="outlined"
        size="small"
        :aria-disabled="isLoadingMore ? 'true' : undefined"
        data-testid="q2-load-more"
        @click="loadMore"
      >
        <span v-if="isLoadingMore" class="preview-body__spinner" aria-hidden="true" />
        {{ isLoadingMore ? '読み込んでいます' : '続きを読み込む' }}
      </v-btn>
      <PageAlert
        v-else-if="lastPage.truncated"
        type="info"
        class="preview-body__alert"
        data-testid="q2-truncated"
      >
        <p>索引化のときのサイズの上限により、これより後ろの本文は保存されていません。</p>
      </PageAlert>
    </div>

    <!-- `aria-busy` の領域の中の変化は読み上げが抑えられることがあるので、外に置く。 -->
    <p class="sr-only" role="status">{{ statusText }}</p>
  </template>
</template>

<style scoped>
.preview-body__text {
  max-width: 72ch;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
.preview-body__footer {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 16px;
  max-width: 72ch;
  margin-top: 20px;
  padding-top: 16px;
  border-top: 1px dashed rgba(var(--v-border-color), 0.4);
  /* 末尾の行がスクロールの基準に選ばれると、続きを足したときに末尾まで送られる。読んでいた位置を保つ。 */
  overflow-anchor: none;
  /* 失敗の表示へ送るときに、本文の領域の下の余白まで見せる。 */
  scroll-margin-bottom: 24px;
}
.preview-body__amount {
  margin: 0;
  font-size: 0.75rem;
  line-height: 1.125rem;
  color: rgb(var(--v-theme-on-surface-variant));
}
.preview-body__alert {
  flex-basis: 100%;
}
.preview-body__spinner {
  width: 12px;
  height: 12px;
  margin-right: 8px;
  border: 2px solid currentColor;
  border-top-color: transparent;
  border-radius: 50%;
  animation: preview-spin 0.8s linear infinite;
}
@keyframes preview-spin {
  to {
    transform: rotate(360deg);
  }
}
@media (prefers-reduced-motion: reduce) {
  .preview-body__spinner {
    animation: none;
  }
}
</style>
