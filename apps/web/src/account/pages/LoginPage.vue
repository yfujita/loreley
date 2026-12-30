<script setup lang="ts">
// ログインと、ログインせずに使う操作(認証の設計 10.2・11 章、画面仕様 3.1)。
import { computed, nextTick, onMounted, ref, useTemplateRef } from 'vue'

import { login, type AuthApiError, type CurrentUser } from '@/account/api'
import AccountLayout from '@/account/components/AccountLayout.vue'
import FailureAlert from '@/account/components/FailureAlert.vue'
import { describeFailure, describeThrottle, type Notice } from '@/account/lib/failureText'
import {
  isPasswordPage,
  readNext,
  resolveAnonymousDestination,
  resolveNext,
} from '@/account/lib/next'
import { passwordUrl } from '@/shared/api/authRedirect'
import { fetchCurrentUser, logout, requestCurrentUser } from '@/shared/api/currentUser'
import { leavePage } from '@/shared/lib/pageNavigation'
import AppLogo from '@/shared/ui/AppLogo.vue'
import FormField from '@/shared/ui/FormField.vue'

const next = resolveNext(readNext(window.location.href), window.location.origin)

const isFormShown = ref(false)
const username = ref('')
const password = ref('')
const usernameError = ref<string | null>(null)
const passwordError = ref<string | null>(null)
const failure = ref<Notice | null>(null)
const isSending = ref(false)
const isGuestAvailable = ref(false)
const isMovingAsGuest = ref(false)
const usernameInput = useTemplateRef<{ focus: () => void }>('usernameInput')
const passwordInput = useTemplateRef<{ focus: () => void }>('passwordInput')
const guestButton = useTemplateRef<{ $el: HTMLElement }>('guestButton')
const isBusy = computed(() => isSending.value || isMovingAsGuest.value)

const USERNAME_REQUIRED = 'ユーザー名を入力してください'
const PASSWORD_REQUIRED = 'パスワードを入力してください'

function moveOn(user: CurrentUser): void {
  // 戻り先がパスワード変更の画面なら、二重にせずそのまま移る。
  const isChangeNeededFirst = user.isPasswordChangeRequired && !isPasswordPage(next)
  leavePage(isChangeNeededFirst ? passwordUrl(next) : next)
}

async function showForm(): Promise<void> {
  isFormShown.value = true
  await nextTick()
  usernameInput.value?.focus()
}

onMounted(async () => {
  document.title = 'ログイン - Loreley'
  try {
    const user = await fetchCurrentUser({ staysOnUnauthenticated: true })
    // 未ログインの人は、自分で選ぶまで移さない(ログインしに来ているため)。
    if (!user.isGuest) return moveOn(user)
    isGuestAvailable.value = true
  } catch (error) {
    const apiError = error as AuthApiError
    if (apiError.kind === 'api' && apiError.status === 401) {
      isGuestAvailable.value = apiError.details?.guest_available === true
    } else {
      failure.value = describeFailure(apiError)
    }
  }
  await showForm()
})

// 開いている間に別のタブでログインした利用者をログアウトさせないように、押した時点の利用者で決める。
// タブの利用者とは照合しない(照合で画面を捨てると `next` が失われる)。
async function moveAsGuest(): Promise<void> {
  try {
    const user = await requestCurrentUser({ staysOnUnauthenticated: true })
    if (!user.isGuest) return moveOn(user)
  } catch (error) {
    const apiError = error as AuthApiError
    if (apiError.kind !== 'api' || apiError.status !== 401) throw apiError
    // 使えなくなった Cookie が残っていると 401 のままなので、ログアウトで消す。
    await logout()
  }
  leavePage(resolveAnonymousDestination(next))
}

async function useWithoutLogin(): Promise<void> {
  if (isBusy.value) return
  isMovingAsGuest.value = true
  failure.value = null
  try {
    // 成功したら、移り終わるまで「移動中…」のままにする。
    await moveAsGuest()
  } catch (error) {
    isMovingAsGuest.value = false
    failure.value = describeFailure(error as AuthApiError)
    await nextTick()
    guestButton.value?.$el.focus()
  }
}

function describeLoginFailure(error: AuthApiError): Notice {
  if (error.kind !== 'api') return describeFailure(error)
  if (error.code === 'too_many_attempts') {
    return describeThrottle(
      'ログインの失敗が続いたため、一時的に受け付けていません',
      error.retryAfterSecs,
    )
  }
  if (error.code === 'invalid_credentials' || error.code === 'invalid_request') {
    return { type: 'error', title: 'ユーザー名またはパスワードが違います' }
  }
  return describeFailure(error)
}

async function submit(): Promise<void> {
  if (isBusy.value) return
  usernameError.value = username.value === '' ? USERNAME_REQUIRED : null
  passwordError.value = password.value === '' ? PASSWORD_REQUIRED : null
  // 2 欄しかないので、要約は出さず、最初のエラーの欄へ移る。
  if (usernameError.value !== null) return usernameInput.value?.focus()
  if (passwordError.value !== null) return passwordInput.value?.focus()

  isSending.value = true
  failure.value = null
  try {
    // 成功したら、移り終わるまで「ログイン中…」のままにする。
    moveOn(await login(username.value, password.value))
  } catch (error) {
    isSending.value = false
    failure.value = describeLoginFailure(error as AuthApiError)
    password.value = ''
    await nextTick()
    passwordInput.value?.focus()
  }
}
</script>

<template>
  <AccountLayout :is-bar-shown="false">
    <AppLogo class="login-page__logo" label="ログイン" size="hero" />
    <h1 class="sr-only">ログイン</h1>
    <p v-if="!isFormShown" class="sr-only" role="status">ログイン状態を確認しています</p>
    <form v-else class="login-page__form" novalidate data-testid="a1-form" @submit.prevent="submit">
      <FailureAlert v-if="failure !== null" :notice="failure" data-testid="a1-failure" />
      <FormField label="ユーザー名" input-id="a1-username" :error="usernameError">
        <template #default="{ inputId, describedBy, invalid }">
          <v-text-field
            :id="inputId"
            ref="usernameInput"
            v-model="username"
            autocomplete="username"
            autocapitalize="none"
            spellcheck="false"
            :error="invalid"
            :aria-invalid="invalid"
            :aria-describedby="describedBy"
            hide-details
            @update:model-value="usernameError = username === '' ? usernameError : null"
          />
        </template>
      </FormField>
      <FormField label="パスワード" input-id="a1-password" :error="passwordError">
        <template #default="{ inputId, describedBy, invalid }">
          <v-text-field
            :id="inputId"
            ref="passwordInput"
            v-model="password"
            type="password"
            autocomplete="current-password"
            :error="invalid"
            :aria-invalid="invalid"
            :aria-describedby="describedBy"
            hide-details
            @update:model-value="passwordError = password === '' ? passwordError : null"
          />
        </template>
      </FormField>
      <div class="login-page__actions">
        <v-btn type="submit" block height="44" :disabled="isBusy">
          {{ isSending ? 'ログイン中…' : 'ログイン' }}
        </v-btn>
        <v-btn
          v-if="isGuestAvailable"
          ref="guestButton"
          type="button"
          variant="outlined"
          block
          height="44"
          :disabled="isBusy"
          data-testid="a1-use-without-login"
          @click="useWithoutLogin"
        >
          {{ isMovingAsGuest ? '移動中…' : 'ログインせずに使う' }}
        </v-btn>
      </div>
      <p class="text-caption-sm text-on-surface-variant">
        パスワードを忘れた場合は、管理者に再設定を依頼してください。
      </p>
    </form>
  </AccountLayout>
</template>

<style scoped>
.login-page__logo {
  margin-bottom: 32px;
}
.login-page__form {
  display: grid;
  gap: 20px;
}
.login-page__form p {
  margin: 0;
}
.login-page__actions {
  display: grid;
  gap: 12px;
}
</style>
