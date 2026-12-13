<script setup lang="ts">
// 検索フォーム(UI v0.2 5.3)。ピルの検索欄と長さのエラー、その下に `filters`(データソースの絞り込み)。
// 画面の形(未入力・検索後)は知らない。高さと余白は、置く側が CSS のカスタムプロパティで与える。
import { computed, ref, useId, useTemplateRef, watch } from 'vue'
import type { VTextField } from 'vuetify/components'

import { MAX_KEYWORD_LENGTH, normalizeKeyword } from '@/search/lib/keyword'
import { mdiAlertCircleOutline, mdiMagnify } from '@/shared/theme/icons'
import { formatCount } from '@/shared/lib/number'

const props = defineProps<{
  /** 最後に実行したキーワード(URL の値) */
  keyword: string
  /** URL のキーワードが長すぎて、検索していない */
  isKeywordTooLong: boolean
  /** API がキーワードを長すぎると断った(400 `q`) */
  isKeywordRejected?: boolean
}>()

const emit = defineEmits<{ submit: [rawKeyword: string] }>()

const inputId = useId()
const errorId = useId()
const field = useTemplateRef<InstanceType<typeof VTextField>>('field')

const draft = ref(props.keyword)
// エラーは、実行した(または URL から復元した)ときに出し、上限以内になったら消す。入力しただけでは出さない。
const isErrorRequested = ref(props.isKeywordTooLong)
const normalizedDraft = computed(() => normalizeKeyword(draft.value))
const isDraftErrorShown = computed(() => isErrorRequested.value && normalizedDraft.value.isTooLong)
// 画面の上限と API の数え方が食い違ったときは、API の結果を出す(文字数は添えられない)。
const isErrorShown = computed(() => isDraftErrorShown.value || props.isKeywordRejected)

// URL のキーワードが変わったときだけ書き換える(データソースの変更では、未実行の編集を残す)。
watch(
  () => props.keyword,
  (keyword) => {
    draft.value = keyword
    isErrorRequested.value = props.isKeywordTooLong
  },
)
watch(
  () => normalizedDraft.value.isTooLong,
  (isTooLong) => {
    if (!isTooLong) isErrorRequested.value = false
  },
)

function submit(): void {
  isErrorRequested.value = normalizedDraft.value.isTooLong
  emit('submit', draft.value)
}

defineExpose({
  focusKeyword: (options?: FocusOptions): void => field.value?.focus(options),
})
</script>

<template>
  <form
    class="search-form"
    role="search"
    aria-label="文書の検索"
    novalidate
    @submit.prevent="submit"
  >
    <div class="search-form__field">
      <label :for="inputId" class="sr-only">キーワード</label>
      <v-text-field
        :id="inputId"
        ref="field"
        v-model="draft"
        type="search"
        autocomplete="off"
        rounded="pill"
        hide-details
        :error="isErrorShown"
        :aria-invalid="isErrorShown ? 'true' : undefined"
        :aria-describedby="isErrorShown ? errorId : undefined"
      >
        <template #prepend-inner>
          <v-icon class="search-form__icon" :icon="mdiMagnify" size="20" />
        </template>
        <template #append-inner>
          <!-- `.stop` がないと、VField の click の処理が `preventDefault()` して、クリックでも Enter でも送信されない。
               mousedown は、押しただけで入力欄にフォーカスが移るのを止める。 -->
          <v-btn type="submit" rounded="pill" @mousedown.stop @click.stop>検索</v-btn>
        </template>
      </v-text-field>
    </div>
    <p v-if="isErrorShown" :id="errorId" class="search-form__error">
      <v-icon :icon="mdiAlertCircleOutline" size="16" />
      <span v-if="isDraftErrorShown">
        キーワードは {{ MAX_KEYWORD_LENGTH }} 文字以内で入力してください(いまは
        {{ formatCount(normalizedDraft.numCodePoints) }} 文字)。
      </span>
      <span v-else>キーワードは {{ MAX_KEYWORD_LENGTH }} 文字以内で入力してください。</span>
    </p>
    <div class="search-form__filters">
      <slot name="filters" />
    </div>
  </form>
</template>

<style scoped>
/* キャラクター(後ろに回る)より手前に置く。 */
.search-form__field {
  position: relative;
  z-index: 1;
  max-width: var(--q-hero-w);
  margin: var(--q-field-offset) auto 0;
}
.search-form__field :deep(.v-field) {
  --v-input-control-height: var(--q-field-h);
  --v-field-padding-start: 0px;
  --v-field-padding-end: 10px;
  --v-field-input-padding-top: 0px;
  --v-field-input-padding-bottom: 0px;
  --v-field-padding-top: 0px;
  --v-field-padding-bottom: 0px;
  padding-inline: 18px 4px;
  background: rgb(var(--v-theme-surface));
}
.search-form__field :deep(.v-field:hover) {
  box-shadow: var(--q-shadow-menu);
}
/* フォーカスのリングは、入力欄にあるときだけ出す(欄の中の「検索」は、自身のリングを持つ)。 */
.search-form__field :deep(.v-field.v-field--focused) {
  outline: none;
}
.search-form__field :deep(.v-field:has(input:focus-visible)) {
  outline: 2px solid rgb(var(--v-theme-focus));
  outline-offset: 2px;
}
.search-form__field :deep(.v-field--variant-outlined .v-field__outline) {
  --v-field-border-width: 1px;
  --v-field-border-opacity: 1;
}
.search-form__field :deep(.v-field--error .v-field__outline) {
  --v-field-border-width: 2px;
}
.search-form__field :deep(.v-field__input) {
  min-height: var(--q-field-h);
  padding-inline: 10px;
  font-size: 1rem;
  line-height: 1.5rem;
}
.search-form__field :deep(.v-field__prepend-inner),
.search-form__field :deep(.v-field__append-inner) {
  align-items: center;
  padding: 0;
}
.search-form__field :deep(.v-field__append-inner .v-btn) {
  height: calc(var(--q-field-h) - 10px);
  padding-inline: 22px;
}
/* 虫眼鏡は装飾。エラーのときも色を変えない。 */
.search-form__field :deep(.v-field .search-form__icon) {
  color: rgb(var(--v-theme-on-surface-variant));
  opacity: 1;
}

.search-form__error {
  display: flex;
  align-items: flex-start;
  gap: 6px;
  max-width: var(--q-hero-w);
  margin: calc(var(--q-below-field) + 8px) auto 0;
  padding-left: 18px;
  font-size: 0.75rem;
  line-height: 1.125rem;
  font-weight: 600;
  color: rgb(var(--v-theme-error));
}

.search-form__filters {
  max-width: var(--q-column);
  margin: calc(var(--q-below-field) + 16px) auto 0;
}
.search-form__error + .search-form__filters {
  margin-top: var(--q-filter-gap-after-error);
}
/* 絞り込みの行がないとき(`:empty` は Vue が残すコメントを数えない)は、余白も取らない。 */
.search-form__filters:empty {
  display: none;
}

@media (max-width: 599px) {
  .search-form__field :deep(.v-field__append-inner .v-btn) {
    height: 44px;
    padding-inline: 18px;
  }
}
</style>
