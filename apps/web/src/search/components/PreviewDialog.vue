<script setup lang="ts">
// Q2 本文プレビューのダイアログ(UI 6 章、UI v0.2 6.5・6.7)。見出しと出典は固定し、本文の領域がスクロールする。
// 見出しと出典が長いときは、本文の領域を残すために上限の高さで止め、その中でもスクロールする。
// 開閉は URL・履歴に入れない(SF-P-16)。
import { computed, useId, useTemplateRef, watch, type ComponentPublicInstance } from 'vue'
import { useDisplay } from 'vuetify'

import type { DocumentSearchItem } from '@/search/api'
import DocumentOrigin from '@/search/components/DocumentOrigin.vue'
import PreviewBody from '@/search/components/PreviewBody.vue'
import PreviewErrorState from '@/search/components/PreviewErrorState.vue'
import type { PreviewState } from '@/search/lib/previewState'
import { toDisplayTitle } from '@/search/lib/text'
import { mdiClose } from '@/shared/theme/icons'

const props = defineProps<{
  isOpen: boolean
  /** 開いた行。閉じる動きが終わるまで残す。開いていなければ null */
  item: DocumentSearchItem | null
  preview: PreviewState
}>()

const emit = defineEmits<{
  /** × ・Esc・背面のクリック */
  close: []
  /** 閉じる動きが終わった */
  afterLeave: []
  loadMore: []
  /** 最初の読み込みの再試行 */
  retry: []
}>()

const titleId = useId()
const heading = useTemplateRef<HTMLElement>('heading')
const bodyRegion = useTemplateRef<ComponentPublicInstance>('bodyRegion')

const { width } = useDisplay()
const isFullscreen = computed(() => width.value < 600)

// 開いた直後は結果の行の値を出し、取得後は SEP-02 の値にする。更新日は SEP-02 にないので、行の値のまま。
const headerValues = computed(() =>
  props.preview.status === 'ready' ? props.preview.pages[0] : props.item,
)

function onUpdate(isStillOpen: boolean): void {
  if (!isStillOpen) emit('close')
}

function focusHeading(): void {
  heading.value?.focus({ preventScroll: true })
}

function bodyElement(): HTMLElement | undefined {
  return bodyRegion.value?.$el as HTMLElement | undefined
}

function focusBody(): void {
  bodyElement()?.focus({ preventScroll: true })
}

// 見出しは Tab の順にないので、そのままの Shift+Tab は背後の画面へ抜ける。末尾の操作へ移す。
// 見出しへは「閉じる」の Shift+Tab で戻る(長い見出し・出典を、キーボードでもスクロールできるように)。
function focusLastOperation(): void {
  const body = bodyElement()
  if (body === undefined) return
  const lastButton = [...body.querySelectorAll('button')].at(-1)
  ;(lastButton ?? body).focus()
}

// 「再試行」のボタンが消えてフォーカスが落ちたら、見出しへ移す。
watch(
  () => props.preview.status === 'error' && props.preview.error.isRetryable,
  (hasRetryButton, hadRetryButton) => {
    if (hadRetryButton && !hasRetryButton && document.activeElement === document.body) {
      focusHeading()
    }
  },
  { flush: 'post' },
)
</script>

<template>
  <!-- `close-on-back` は使わない: 有効にすると、Vuetify がすべての画面遷移を `setTimeout` 1 回分遅らせる
       (閉じていても登録する)。「戻る」で閉じるのは、開閉を持つ側が行う。 -->
  <v-dialog
    :model-value="isOpen"
    :fullscreen="isFullscreen"
    scrollable
    max-width="880"
    max-height="90%"
    scrim="on-surface"
    :opacity="0.52"
    :close-on-back="false"
    content-class="preview-dialog"
    :aria-labelledby="titleId"
    data-testid="dlg-preview"
    @update:model-value="onUpdate"
    @after-enter="focusHeading"
    @after-leave="emit('afterLeave')"
  >
    <v-card
      v-if="item !== null && headerValues !== null"
      class="preview"
      :rounded="isFullscreen ? '0' : 'lg'"
      :border="isFullscreen ? false : 'thin'"
    >
      <div class="preview__head">
        <!-- 見出しはこの中に置く。開いた直後のフォーカスのまま、矢印キーでスクロールできる。 -->
        <div class="preview__meta">
          <!-- 見出しはリンクにしない(原文へのリンクは、結果の行のタイトルだけ)。 -->
          <h2
            :id="titleId"
            ref="heading"
            class="preview__title"
            :class="{ 'preview__title--none': headerValues.title === '' }"
            tabindex="-1"
            @keydown.shift.tab.exact.prevent="focusLastOperation"
          >
            {{ toDisplayTitle(headerValues.title) }}
          </h2>
          <DocumentOrigin
            class="preview__origin"
            :source-id="headerValues.source_id"
            :url="headerValues.url"
            :path="headerValues.path"
            :updated-at="item.source_updated_at"
          />
        </div>
        <!-- スクロールする領域の外に置いて、常に見せる。見出しより後に置くと、見出しからの Tab が「閉じる」へ進む。 -->
        <v-btn
          class="preview__close"
          variant="text"
          color="on-surface-variant"
          :icon="mdiClose"
          aria-label="閉じる"
          @click="emit('close')"
          @keydown.shift.tab.exact.prevent="focusHeading"
        />
      </div>

      <v-card-text
        ref="bodyRegion"
        class="preview__body"
        tabindex="0"
        role="region"
        aria-label="本文"
      >
        <PreviewBody
          v-if="preview.status === 'ready'"
          :pages="preview.pages"
          :more-error="preview.moreError"
          :is-loading-more="preview.isLoadingMore"
          @load-more="emit('loadMore')"
          @focus-body="focusBody"
        />
        <PreviewErrorState
          v-else-if="preview.status === 'error'"
          :error="preview.error"
          :is-retrying="preview.isRetrying"
          @retry="emit('retry')"
        />
        <template v-else>
          <p class="sr-only" role="status">本文を読み込んでいます</p>
          <div class="preview__skeleton" aria-busy="true" data-testid="q2-state-loading">
            <span
              v-for="(skeletonWidth, index) in ['72%', '96%', '88%', '93%', '60%', '90%', '82%']"
              :key="index"
              class="skeleton-line"
              :style="{ width: skeletonWidth }"
            />
          </div>
        </template>
      </v-card-text>
    </v-card>
  </v-dialog>
</template>

<style scoped>
.v-card.preview {
  box-shadow: 0 8px 24px rgba(26, 37, 48, 0.2);
}
.preview__head {
  --q-close-size: 36px;
  --q-head-pad-top: 16px;
  --q-head-pad-right: 16px;
  position: relative;
  flex: none;
  border-bottom: 1px solid rgba(var(--v-border-color), var(--v-border-opacity));
}
.preview__meta {
  /* `v-card-text` と同じ理由で、中の `.sr-only` の基準にする。 */
  position: relative;
  display: grid;
  max-height: 40dvh;
  overflow-y: auto;
  /* 右の列と 1 行目の高さは、上に重ねる「閉じる」の場所。出典は全幅を使う。 */
  grid-template-columns: minmax(0, 1fr) var(--q-close-size);
  grid-template-rows: minmax(var(--q-close-size), auto);
  gap: 4px 12px;
  padding: var(--q-head-pad-top) var(--q-head-pad-right) 12px 24px;
}
.preview__title {
  margin: 0;
  padding-top: 6px;
  font-size: 1rem;
  line-height: 1.5rem;
  font-weight: 600;
  overflow-wrap: anywhere;
  text-wrap: balance;
  word-break: auto-phrase;
  color: var(--q-title);
}
.preview__title--none {
  color: rgb(var(--v-theme-on-surface-variant));
}
.v-btn.preview__close {
  position: absolute;
  top: var(--q-head-pad-top);
  right: var(--q-head-pad-right);
  width: var(--q-close-size);
  height: var(--q-close-size);
  /* スクロールした文字が下を通るので、地の色で塗る。 */
  background: rgb(var(--v-theme-surface));
}
.preview__origin {
  grid-column: 1 / -1;
}
/* Vuetify の `.v-card-text` の字間・濃さを、本文の値にする。 */
.v-card-text.preview__body {
  /* 中の `.sr-only`(absolute)の基準にする。外に基準があると、長い本文の下に置かれた分だけカードが
     スクロールできるようになり、ボタンへのフォーカスの移動で見出しごとずれる。 */
  position: relative;
  min-height: 0;
  padding: 20px 24px 24px;
  font-size: 0.875rem;
  line-height: 1.375rem;
  letter-spacing: normal;
  opacity: 1;
}
.v-card-text.preview__body:focus-visible {
  outline-offset: -2px;
}
.preview__skeleton {
  display: grid;
  gap: 14px;
}

@media (max-width: 599px) {
  .preview__head {
    --q-close-size: 44px;
    --q-head-pad-top: 8px;
    --q-head-pad-right: 8px;
  }
  .preview__meta {
    padding-left: 16px;
  }
  .v-card-text.preview__body {
    padding: 16px;
  }
}
</style>

<!-- ダイアログの外枠は body 直下に描かれ、この部品の scoped CSS が届かない。 -->
<style>
/* 600〜839px では、画面の左右を 16px ずつ空ける(UI v0.1 7 章)。 */
@media (min-width: 600px) and (max-width: 839px) {
  .v-dialog > .v-overlay__content.preview-dialog {
    width: calc(100% - 32px);
    margin: 16px;
  }
}
</style>
