<script setup lang="ts">
// U3 の本体(認証の画面仕様 5.2・5.3): 取得の状態・フォーム・仮パスワードの設定ダイアログ。
import { computed, nextTick, ref, toRef, useTemplateRef } from 'vue'

import { isValidPathId, type User } from '@/admin/api'
import { useViewState } from '@/admin/composables/useViewState'
import UserPasswordDialog from '@/admin/dialogs/user-password/UserPasswordDialog.vue'
import type { ActionSpec } from '@/admin/lib/actions'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import { useCurrentUsername } from '@/admin/queries/currentUser'
import { useUserEditQuery } from '@/admin/queries/users'
import FormPage from '@/admin/templates/FormPage.vue'

import UserForm from '@/admin/features/users/components/UserForm.vue'

const props = defineProps<{ username: string }>()

const query = useUserEditQuery(toRef(props, 'username'))
const viewState = useViewState(query, { invalidPathId: () => !isValidPathId(props.username) })
const editableUser = computed(() =>
  viewState.value.kind === 'ready' ? (query.data.value ?? null) : null,
)
const currentUsername = useCurrentUsername()
const isSelf = computed(() => currentUsername.value === props.username)

const TEXTS = {
  loadingLabel: 'ユーザーを読み込み中',
  errorTitle: 'ユーザーを取得できません',
  notfoundTitle: 'ユーザーが見つかりません',
}

const PASSWORD_ACTION_ID = 'password'
const actions = computed<readonly ActionSpec[]>(() => [
  {
    id: PASSWORD_ACTION_ID,
    label: '仮パスワードを設定',
    // guest にはパスワードがない。
    visible: editableUser.value !== null && !editableUser.value.is_guest,
    disabledReason: isSelf.value ? '自分のものはアカウントメニューから変更できます' : null,
    level: 'normal',
  },
])

/** 読み直すたびに増やし、フォームを最新の内容で作り直す(入力は破棄する) */
const formVersion = ref(0)
const form = useTemplateRef<InstanceType<typeof UserForm>>('form')
const passwordDialog = useTemplateRef<InstanceType<typeof UserPasswordDialog>>('passwordDialog')

async function reload(): Promise<void> {
  await query.refetch({ cancelRefetch: false })
  formVersion.value += 1
  // 押したボタンはフォームと一緒に作り直されて消えるので、見出しへ移る(画面の移動と同じ扱い)。
  await nextTick()
  document.querySelector<HTMLElement>('main h1')?.focus()
}

async function retry(): Promise<void> {
  await query.refetch({ cancelRefetch: false })
}

function onPasswordChanged(user: User): void {
  form.value?.applyPasswordChange(user)
}
</script>

<template>
  <FormPage
    :title="username"
    mono-title
    sectioned
    :actions="actions"
    :view-state="viewState"
    :texts="TEXTS"
    testid-prefix="u3"
    @action="passwordDialog?.open(username)"
    @retry="retry"
  >
    <UserForm
      v-if="editableUser !== null"
      ref="form"
      :key="formVersion"
      :initial="editableUser"
      :is-self="isSelf"
      @reload="reload"
    />
    <template #notfound-actions>
      <v-btn variant="outlined" :to="{ name: ROUTE_NAMES.users }">ユーザー一覧へ戻る</v-btn>
    </template>
  </FormPage>

  <UserPasswordDialog ref="passwordDialog" @changed="onPasswordChanged" />
</template>
