<script setup lang="ts">
// API トークンの発行(認証の画面仕様 3.3)。送信は親が行い、ここは入力と検証を持つ。
import { computed, nextTick, ref, useId, useTemplateRef, type ComponentPublicInstance } from 'vue'

import {
  DAYS_MESSAGE,
  DEFAULT_EXPIRES_IN_DAYS,
  findTokenNameProblem,
  MAX_TOKENS,
  parseExpiresInDays,
} from '@/account/lib/tokenRules'
import ErrorSummary from '@/shared/ui/ErrorSummary.vue'
import FormField from '@/shared/ui/FormField.vue'

const props = defineProps<{
  isSending: boolean
  /** 上限に達していて発行できない */
  isLimitReached: boolean
}>()

const emit = defineEmits<{ issue: [name: string, expiresInDays: number] }>()

const NAME_ID = 'a3-name'
const DAYS_ID = 'a3-days'

const name = ref('')
const days = ref(String(DEFAULT_EXPIRES_IN_DAYS))
const nameError = ref<string | null>(null)
const daysError = ref<string | null>(null)
const reasonId = useId()
const summary = useTemplateRef<InstanceType<typeof ErrorSummary>>('summary')
const issueButton = useTemplateRef<ComponentPublicInstance>('issueButton')

const summaryItems = computed(() => [
  ...(nameError.value === null ? [] : [{ fieldId: NAME_ID, message: nameError.value }]),
  ...(daysError.value === null ? [] : [{ fieldId: DAYS_ID, message: daysError.value }]),
])

function validateDays(): string | null {
  return parseExpiresInDays(days.value) === null ? DAYS_MESSAGE : null
}

async function submit(): Promise<void> {
  if (props.isSending || props.isLimitReached) return
  nameError.value = findTokenNameProblem(name.value)
  daysError.value = validateDays()
  const expiresInDays = parseExpiresInDays(days.value)
  if (nameError.value !== null || expiresInDays === null) {
    await nextTick()
    return summary.value?.focus()
  }
  emit('issue', name.value, expiresInDays)
}

/** 発行に成功したら、次の入力のために名前を空にする。 */
function reset(): void {
  name.value = ''
}

function focusIssueButton(): void {
  ;(issueButton.value?.$el as HTMLButtonElement | undefined)?.focus()
}

defineExpose({ reset, focusIssueButton })
</script>

<template>
  <form class="token-issue-form" novalidate data-testid="a3-form" @submit.prevent="submit">
    <ErrorSummary ref="summary" :items="summaryItems" />
    <div class="token-issue-form__fields">
      <FormField class="token-issue-form__name" label="名前" :input-id="NAME_ID" :error="nameError">
        <template #default="{ inputId, describedBy, invalid }">
          <v-text-field
            :id="inputId"
            v-model="name"
            autocomplete="off"
            :error="invalid"
            :aria-invalid="invalid"
            :aria-describedby="describedBy"
            hide-details
            @update:model-value="nameError = nameError && findTokenNameProblem(name)"
          />
        </template>
      </FormField>
      <FormField
        class="token-issue-form__days"
        label="有効日数"
        :input-id="DAYS_ID"
        :error="daysError"
      >
        <template #default="{ inputId, describedBy, invalid }">
          <v-text-field
            :id="inputId"
            v-model="days"
            inputmode="numeric"
            autocomplete="off"
            :error="invalid"
            :aria-invalid="invalid"
            :aria-describedby="describedBy"
            hide-details
            @update:model-value="daysError = daysError && validateDays()"
          />
        </template>
      </FormField>
      <v-btn
        ref="issueButton"
        class="token-issue-form__button"
        type="submit"
        :disabled="isSending || isLimitReached"
        :aria-describedby="isLimitReached ? reasonId : undefined"
      >
        {{ isSending ? '発行中…' : '発行' }}
      </v-btn>
    </div>
    <p
      v-if="isLimitReached"
      :id="reasonId"
      class="token-issue-form__reason text-caption-sm text-on-surface-variant"
    >
      発行できるのは {{ MAX_TOKENS }} 個までです。使っていないものを削除してください。
    </p>
  </form>
</template>

<style scoped>
.token-issue-form {
  display: grid;
  gap: 12px;
}
/* エラーが出ても、3 つの要素の上端をそろえる。ボタンは、ラベルの分だけ下げる。 */
.token-issue-form__fields {
  display: flex;
  align-items: flex-start;
  gap: 12px;
}
.token-issue-form__name {
  flex: 1;
  min-width: 0;
}
.token-issue-form__days {
  width: 160px;
}
.token-issue-form__button {
  margin-top: 26px;
}
.token-issue-form__reason {
  margin: 0;
}
/* 入力欄の高さ(40px)に下端もそろえる。600px 未満は、どちらも 44px(global.css)。 */
@media (min-width: 600px) {
  .token-issue-form__button {
    --v-btn-height: 40px;
  }
}
@media (max-width: 599px) {
  .token-issue-form__fields {
    flex-direction: column;
    align-items: stretch;
  }
  .token-issue-form__days {
    width: auto;
  }
  .token-issue-form__button {
    margin-top: 0;
  }
}
</style>
