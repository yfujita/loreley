<script setup lang="ts">
// 質問の入力欄と「送信」「中止」(CV 3.1)。
import { computed, useTemplateRef } from 'vue'

import { mdiStop } from '@/shared/theme/icons'

const props = defineProps<{
  isGenerating: boolean
  /** 入力欄の説明(対象のデータソース・外部送信の説明)の id。空白区切り */
  describedBy: string
}>()

const emit = defineEmits<{
  submit: []
  cancel: []
}>()

const draft = defineModel<string>({ required: true })

const textarea = useTemplateRef<HTMLTextAreaElement>('textarea')
const isBlank = computed(() => draft.value.trim() === '')

function submit(): void {
  if (!props.isGenerating && !isBlank.value) emit('submit')
}

function handleEnter(event: KeyboardEvent): void {
  // 日本語入力の変換を確定する Enter は送信しない(`keyCode` は `isComposing` を立てないブラウザのため)。
  if (event.shiftKey || event.isComposing || event.keyCode === 229) return
  event.preventDefault()
  // 押し続けた Enter で、中止して戻った質問が送り直されないようにする。
  if (!event.repeat) submit()
}

// ボタン上で Enter を押し続けると `click` が繰り返し起きる(送信してすぐ中止する)。
function ignoreRepeatedKey(event: KeyboardEvent): void {
  if (event.repeat) event.preventDefault()
}

function handleButtonClick(event: MouseEvent): void {
  // 同じボタンが「送信」と「中止」を兼ねるので、ダブルクリックの 2 回目は無視する
  // (送信してすぐ中止する・中止して戻った質問をすぐ送り直す、を防ぐ)。
  if (event.detail > 1) return
  if (props.isGenerating) emit('cancel')
  else submit()
}

defineExpose({ focus: () => textarea.value?.focus() })
</script>

<template>
  <form class="question-form" aria-label="質問" @submit.prevent="submit">
    <v-textarea
      id="chat-question"
      ref="textarea"
      v-model="draft"
      class="question-form__field"
      aria-label="質問"
      :aria-describedby="`chat-key-hint ${describedBy}`"
      variant="plain"
      rows="1"
      max-rows="8"
      auto-grow
      hide-details
      @keydown.enter="handleEnter"
    />
    <v-btn
      class="question-form__button"
      rounded="pill"
      :variant="isGenerating ? 'outlined' : 'flat'"
      :prepend-icon="isGenerating ? mdiStop : undefined"
      :aria-disabled="!isGenerating && isBlank ? 'true' : undefined"
      @click="handleButtonClick"
      @keydown.enter="ignoreRepeatedKey"
    >
      {{ isGenerating ? '中止' : '送信' }}
    </v-btn>
    <span id="chat-key-hint" class="sr-only">Enter で送信、Shift+Enter で改行</span>
  </form>
</template>

<style scoped>
.question-form {
  display: flex;
  align-items: flex-end;
  gap: 8px;
  min-height: 56px;
  padding: 6px 6px 6px 20px;
  border: 1px solid rgb(var(--v-theme-line-strong));
  border-radius: 28px;
  background: rgb(var(--v-theme-surface));
}
.question-form:hover {
  box-shadow: var(--q-shadow-menu);
}
.question-form:has(textarea:focus-visible) {
  border-color: rgb(var(--v-theme-primary));
  outline: 2px solid rgb(var(--v-theme-focus));
  outline-offset: 2px;
}
.question-form__field {
  min-width: 0;
}
/* 枠とフォーカスの輪は入力欄の外側の `form` が描く。文字は 16px(iOS の自動ズームを避ける)。 */
.question-form__field :deep(.v-field) {
  --v-input-control-height: 42px;
  --v-field-padding-start: 0px;
  --v-field-padding-end: 0px;
  --v-field-padding-top: 9px;
  --v-field-padding-bottom: 9px;
  /* 自動で伸びる高さの計算(最小・最大)に、この値も足される。 */
  --v-input-padding-top: 0px;
  font-size: 1rem;
  line-height: 1.5rem;
  outline: none;
}
.question-form__field :deep(textarea) {
  min-height: 42px;
  padding-top: 9px;
  padding-bottom: 9px;
  line-height: 1.5rem;
  opacity: 1;
  mask-image: none;
}
.question-form .question-form__button {
  --v-btn-height: 42px;
  padding-inline: 22px;
}
@media (max-width: 599px) {
  .question-form {
    padding: 5px 5px 5px 16px;
  }
  .question-form .question-form__button {
    --v-btn-height: 44px;
    padding-inline: 16px;
  }
}
</style>
