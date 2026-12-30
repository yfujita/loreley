<script setup lang="ts">
// パスワード変更(認証の設計 6.2・10.2・11 章、画面仕様 3.2)。
import { computed, nextTick, onMounted, reactive, ref, shallowRef, useTemplateRef } from 'vue'

import { changePassword, type AuthApiError, type CurrentUser } from '@/account/api'
import AccountLayout from '@/account/components/AccountLayout.vue'
import FailureAlert from '@/account/components/FailureAlert.vue'
import {
  describeFailure,
  describeThrottle,
  fieldViolations,
  isOutcomeUnknown,
  type FieldViolation,
  type Notice,
} from '@/account/lib/failureText'
import { readNext, resolveNext } from '@/account/lib/next'
import { currentPagePath, loginUrl } from '@/shared/api/authRedirect'
import { fetchCurrentUser, logout, PAGE_AFTER_LOGOUT } from '@/shared/api/currentUser'
import { leavePage } from '@/shared/lib/pageNavigation'
import {
  findPasswordProblem,
  PASSWORD_CONTROL_MESSAGE,
  PASSWORD_LENGTH_MESSAGE,
} from '@/shared/lib/passwordRules'
import AppLogo from '@/shared/ui/AppLogo.vue'
import ErrorSummary from '@/shared/ui/ErrorSummary.vue'
import FormField from '@/shared/ui/FormField.vue'
import PageAlert from '@/shared/ui/PageAlert.vue'
import StateBlock from '@/shared/ui/StateBlock.vue'

type Field = 'current' | 'next' | 'confirm'

const FIELD_IDS: Record<Field, string> = {
  current: 'a2-current-password',
  next: 'a2-new-password',
  confirm: 'a2-confirm-password',
}
const SAME_AS_CURRENT_MESSAGE = '現在と違うパスワードを入力してください'
const WRONG_CURRENT_MESSAGE = '現在のパスワードが違います'

const destination = resolveNext(readNext(window.location.href), window.location.origin)

const user = shallowRef<CurrentUser | null>(null)
const loadFailure = ref<Notice | null>(null)
const values = reactive<Record<Field, string>>({ current: '', next: '', confirm: '' })
const errors = reactive<Record<Field, string | null>>({ current: null, next: null, confirm: null })
const failure = ref<Notice | null>(null)
/** 変更が済んだかどうか分からない失敗(ログイン画面への案内を添える) */
const isChangeUnknown = ref(false)
const isSending = ref(false)
const isLoggingOut = ref(false)
const summary = useTemplateRef<InstanceType<typeof ErrorSummary>>('summary')
const heading = useTemplateRef<HTMLHeadingElement>('heading')
const failureElement = useTemplateRef<HTMLElement>('failureElement')

const isChangeRequired = computed(() => user.value?.isPasswordChangeRequired === true)
const summaryItems = computed(() =>
  (Object.keys(FIELD_IDS) as Field[]).flatMap((field) => {
    const message = errors[field]
    return message === null ? [] : [{ fieldId: FIELD_IDS[field], message }]
  }),
)

async function load(): Promise<void> {
  loadFailure.value = null
  try {
    const current = await fetchCurrentUser()
    // 未ログインの人にフォームを一瞬も出さないように、読み込み中の表示のまま移る。
    if (current.isGuest) return leavePage(loginUrl(currentPagePath()))
    user.value = current
  } catch (error) {
    loadFailure.value = describeFailure(error as AuthApiError)
  }
}

onMounted(() => {
  document.title = 'パスワードを変更 - Loreley'
  heading.value?.focus()
  void load()
})

const VALIDATORS: Record<Field, () => string | null> = {
  current: () => (values.current === '' ? '現在のパスワードを入力してください' : null),
  next: () => {
    if (values.next === '') return '新しいパスワードを入力してください'
    const problem = findPasswordProblem(values.next, user.value?.username ?? '')
    if (problem !== null) return problem
    return values.next === values.current ? SAME_AS_CURRENT_MESSAGE : null
  },
  confirm: () => {
    if (values.confirm === '') return '確認のため、もう一度入力してください'
    return values.confirm === values.next ? null : '新しいパスワードと一致しません'
  },
}

/** エラーのある項目は、入力のたびに見直す。 */
function revalidate(field: Field): void {
  if (errors[field] !== null) errors[field] = VALIDATORS[field]()
  if (field === 'next' && errors.confirm !== null) errors.confirm = VALIDATORS.confirm()
}

function violationMessage({ field, reason }: FieldViolation): [Field, string] | null {
  if (field === 'current_password') return ['current', WRONG_CURRENT_MESSAGE]
  if (field !== 'new_password') return null
  if (reason === 'range') return ['next', PASSWORD_LENGTH_MESSAGE]
  if (reason === 'format') return ['next', PASSWORD_CONTROL_MESSAGE]
  return ['next', SAME_AS_CURRENT_MESSAGE]
}

/** サーバーの拒否を、項目のエラーか、フォームの先頭のアラートにする。 */
function applyFailure(error: AuthApiError): void {
  if (error.kind === 'api' && error.code === 'current_password_incorrect') {
    errors.current = WRONG_CURRENT_MESSAGE
    return
  }
  const messages = fieldViolations(error)
    .map(violationMessage)
    .filter((message) => message !== null)
  if (messages.length > 0) {
    for (const [field, message] of messages) errors[field] = message
    return
  }
  if (error.kind === 'api' && error.code === 'too_many_attempts') {
    failure.value = describeThrottle(
      'パスワードの間違いが続いたため、一時的に受け付けていません',
      error.retryAfterSecs,
    )
    return
  }
  isChangeUnknown.value = isOutcomeUnknown(error)
  failure.value = describeFailure(error)
}

async function submit(): Promise<void> {
  if (isSending.value) return
  failure.value = null
  isChangeUnknown.value = false
  for (const field of Object.keys(FIELD_IDS) as Field[]) errors[field] = VALIDATORS[field]()
  if (summaryItems.value.length > 0) {
    await nextTick()
    return summary.value?.focus()
  }

  isSending.value = true
  try {
    await changePassword(values.current, values.next)
    leavePage(destination)
  } catch (error) {
    isSending.value = false
    applyFailure(error as AuthApiError)
    Object.assign(values, { current: '', next: '', confirm: '' })
    // 送信中に無効にしたボタンからはフォーカスが外れるので、失敗を示す場所へ移る。
    await nextTick()
    if (failure.value === null) summary.value?.focus()
    else failureElement.value?.focus()
  }
}

async function logOut(): Promise<void> {
  if (isLoggingOut.value) return
  isLoggingOut.value = true
  failure.value = null
  try {
    await logout()
  } catch {
    failure.value = {
      type: 'error',
      title: 'ログアウトできませんでした。しばらくしてから、もう一度お試しください。',
    }
    isLoggingOut.value = false
    await nextTick()
    failureElement.value?.focus()
    return
  }
  leavePage(PAGE_AFTER_LOGOUT)
}
</script>

<template>
  <AccountLayout :is-bar-shown="user !== null && !isChangeRequired">
    <div class="password-page">
      <AppLogo v-if="isChangeRequired" class="password-page__logo" label="アカウント" size="bar" />
      <h1 ref="heading" class="text-page-title" tabindex="-1">パスワードを変更</h1>

      <template v-if="user === null">
        <StateBlock
          v-if="loadFailure !== null"
          kind="error"
          :title="loadFailure.title"
          :message="loadFailure.message"
          :note="loadFailure.note"
        >
          <v-btn variant="outlined" @click="load">再試行</v-btn>
        </StateBlock>
        <StateBlock v-else kind="loading" :rows="3" />
      </template>

      <form v-else novalidate data-testid="a2-form" @submit.prevent="submit">
        <div v-if="failure !== null" ref="failureElement" tabindex="-1">
          <FailureAlert :notice="failure" data-testid="a2-failure">
            <p v-if="isChangeUnknown">
              変更は完了している可能性があります。新しいパスワードでログインしてください。
              <a href="/account/login">ログイン画面へ</a>
            </p>
          </FailureAlert>
        </div>
        <ErrorSummary ref="summary" :items="summaryItems" />
        <PageAlert v-if="isChangeRequired" type="info" title="新しいパスワードを設定してください">
          <p>初期パスワードや仮パスワードのままでは、ほかの画面を使えません。</p>
        </PageAlert>

        <!-- パスワード管理ソフトが、正しいアカウントを更新できるようにする。 -->
        <input
          class="sr-only"
          autocomplete="username"
          :value="user.username"
          readonly
          tabindex="-1"
          aria-hidden="true"
        />
        <FormField
          label="現在のパスワード"
          :input-id="FIELD_IDS.current"
          :help="isChangeRequired ? 'ログインに使ったパスワードです。' : undefined"
          :error="errors.current"
        >
          <template #default="{ inputId, describedBy, invalid }">
            <v-text-field
              :id="inputId"
              v-model="values.current"
              type="password"
              autocomplete="current-password"
              :error="invalid"
              :aria-invalid="invalid"
              :aria-describedby="describedBy"
              hide-details
              @update:model-value="revalidate('current')"
            />
          </template>
        </FormField>
        <FormField
          label="新しいパスワード"
          :input-id="FIELD_IDS.next"
          help="12〜128 文字。ユーザー名と同じものは使えません。"
          :error="errors.next"
        >
          <template #default="{ inputId, describedBy, invalid }">
            <v-text-field
              :id="inputId"
              v-model="values.next"
              type="password"
              autocomplete="new-password"
              :error="invalid"
              :aria-invalid="invalid"
              :aria-describedby="describedBy"
              hide-details
              @update:model-value="revalidate('next')"
            />
          </template>
        </FormField>
        <FormField
          label="新しいパスワード(確認)"
          :input-id="FIELD_IDS.confirm"
          :error="errors.confirm"
        >
          <template #default="{ inputId, describedBy, invalid }">
            <v-text-field
              :id="inputId"
              v-model="values.confirm"
              type="password"
              autocomplete="new-password"
              :error="invalid"
              :aria-invalid="invalid"
              :aria-describedby="describedBy"
              hide-details
              @update:model-value="revalidate('confirm')"
            />
          </template>
        </FormField>

        <PageAlert type="warning">
          <p>変更すると、ほかの端末のログインと、発行済みの API トークンがすべて無効になります。</p>
        </PageAlert>

        <div class="password-page__actions">
          <v-btn v-if="isChangeRequired" variant="text" :disabled="isLoggingOut" @click="logOut">
            {{ isLoggingOut ? 'ログアウト中…' : 'ログアウト' }}
          </v-btn>
          <v-btn v-else variant="text" :href="destination">キャンセル</v-btn>
          <v-btn type="submit" :disabled="isSending">
            {{ isSending ? '変更中…' : '変更する' }}
          </v-btn>
        </div>
      </form>
    </div>
  </AccountLayout>
</template>

<style scoped>
.password-page {
  max-width: 400px;
}
.password-page__logo {
  margin-bottom: 24px;
}
.password-page h1 {
  margin: 0 0 20px;
}
.password-page form {
  display: grid;
  gap: 20px;
}
.password-page__actions {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 8px;
}
</style>
