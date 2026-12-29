<script setup lang="ts">
// 読み取り専用の値と「コピー」(認証の画面仕様 3.3 の発行後のダイアログ)。
import { onBeforeUnmount, ref } from 'vue'

import FormField from '@/shared/ui/FormField.vue'

const props = defineProps<{
  label: string
  value: string
  inputId: string
  multiline?: boolean
  help?: string
}>()

const COPIED_MS = 2000

const isCopied = ref(false)
const hasCopyFailed = ref(false)
let copiedTimer = 0

async function copy(): Promise<void> {
  hasCopyFailed.value = false
  window.clearTimeout(copiedTimer)
  try {
    // HTTP の別ホストでは `navigator.clipboard` がないので、同じ失敗として扱う。
    await navigator.clipboard.writeText(props.value)
  } catch {
    isCopied.value = false
    hasCopyFailed.value = true
    return
  }
  isCopied.value = true
  copiedTimer = window.setTimeout(() => (isCopied.value = false), COPIED_MS)
}

function selectAll(event: FocusEvent): void {
  ;(event.target as HTMLInputElement | HTMLTextAreaElement).select()
}

onBeforeUnmount(() => window.clearTimeout(copiedTimer))
</script>

<template>
  <FormField :label="label" :input-id="inputId" :help="help">
    <template #default="{ describedBy }">
      <div class="copy-field" :class="{ 'copy-field--multiline': multiline }">
        <v-textarea
          v-if="multiline"
          :id="inputId"
          class="copy-field__value"
          :model-value="value"
          :aria-describedby="describedBy"
          readonly
          auto-grow
          rows="2"
          hide-details
          @focus="selectAll"
        />
        <v-text-field
          v-else
          :id="inputId"
          class="copy-field__value"
          :model-value="value"
          :aria-describedby="describedBy"
          readonly
          hide-details
          @focus="selectAll"
        />
        <v-btn
          class="copy-field__button"
          variant="outlined"
          :aria-label="`${label}をコピー`"
          @click="copy"
        >
          {{ isCopied ? 'コピーしました' : 'コピー' }}
        </v-btn>
      </div>
      <span class="sr-only" role="status">{{ isCopied ? 'コピーしました' : '' }}</span>
      <p v-if="hasCopyFailed" class="copy-field__failure text-caption-sm" role="alert">
        コピーできませんでした。欄を選んでコピーしてください。
      </p>
    </template>
  </FormField>
</template>

<style scoped>
.copy-field {
  display: flex;
  align-items: flex-start;
  gap: 8px;
}
.copy-field--multiline {
  flex-direction: column;
  align-items: stretch;
}
.copy-field--multiline .copy-field__button {
  align-self: flex-end;
}
.copy-field__value {
  flex: 1;
  min-width: 0;
  font-family: var(--font-mono);
}
/* 狭い幅では、横に並べると値の欄が数文字になるので、複数行の欄と同じ縦の並びにする。 */
@media (max-width: 599px) {
  .copy-field {
    flex-direction: column;
    align-items: stretch;
  }
  .copy-field__button {
    align-self: flex-end;
  }
}
/* 「コピーしました」に変わっても、幅を変えない。 */
.copy-field__button {
  flex: none;
  min-width: 136px;
}
.copy-field__failure {
  margin: 0;
  color: rgb(var(--v-theme-error));
  font-weight: 600;
}
</style>
