<script setup lang="ts">
// 仮パスワードの設定(認証の画面仕様 5.3)。確認のチェックは置かない(入力が意思表示になる)。
// 成功したら `changed` で応答の `User` を渡す(裏の編集画面が `version` を取り込む)。
import { computed, ref } from 'vue'

import { findTemporaryPasswordProblem } from '@/admin/lib/validation/temporaryPassword'
import TemporaryPasswordField from '@/admin/components/temporary-password/TemporaryPasswordField.vue'
import type { User } from '@/admin/api'
import OperationFailureAlert from '@/admin/dialogs/OperationFailureAlert.vue'
import { executeLabelFor, isRefusedFailure } from '@/admin/dialogs/operationFailure'
import { userPasswordFailure } from '@/admin/dialogs/user-password/refusal'
import { useOperationDialog } from '@/admin/dialogs/useOperationDialog'
import { useSetUserPasswordMutation } from '@/admin/queries/mutations/setUserPassword'
import ConfirmDialog from '@/shared/ui/confirm-dialog/ConfirmDialog.vue'
import ConsequenceBox from '@/shared/ui/confirm-dialog/ConsequenceBox.vue'

const emit = defineEmits<{ changed: [user: User] }>()

const CONSEQUENCES = [
  'ログイン中の画面と、発行済みの API トークンが使えなくなります',
  '次にログインしたとき、本人が新しいパスワードに変えます',
]

const mutation = useSetUserPasswordMutation()
const username = ref('')
const password = ref('')
const passwordError = ref<string | null>(null)

const dialog = useOperationDialog<{ username: string; password: string }, User>({
  operation: 'setUserPassword',
  execute: (input) =>
    mutation.mutateAsync({
      path: { username: input.username },
      body: { password: input.password },
    }),
  successNotice: () => ({ text: '仮パスワードを設定しました' }),
  onSuccess: (user) => {
    password.value = ''
    emit('changed', user)
  },
})

const failure = computed(() =>
  dialog.error.value === null ? null : userPasswordFailure(dialog.error.value),
)
const isRefused = computed(() => isRefusedFailure(failure.value))
const disabledReason = computed(() =>
  password.value === '' ? '仮パスワードを入力すると設定できます' : null,
)

function open(target: string): void {
  username.value = target
  password.value = ''
  passwordError.value = null
  dialog.open()
}
defineExpose({ open })

function onInput(): void {
  if (passwordError.value === null) return
  passwordError.value = findTemporaryPasswordProblem(password.value, username.value)
}

/** 実行ボタンと Enter。 */
function submit(): void {
  if (password.value === '' || isRefused.value) return
  passwordError.value = findTemporaryPasswordProblem(password.value, username.value)
  if (passwordError.value !== null) return
  void dialog.run({ username: username.value, password: password.value })
}

function onUpdateOpen(open: boolean): void {
  dialog.onUpdateOpen(open)
  // 閉じた後に、値を画面の状態に残さない。
  if (!dialog.isOpen.value) password.value = ''
}
</script>

<template>
  <ConfirmDialog
    :model-value="dialog.isOpen.value"
    level="confirm-warning"
    :title="`「${username}」の仮パスワードを設定`"
    :execute-label="executeLabelFor(failure, '設定')"
    :cancel-label="isRefused ? '閉じる' : 'キャンセル'"
    :hide-execute="isRefused"
    :disabled-reason="disabledReason"
    :pending="dialog.isPending.value"
    testid="dlg-user-password"
    @update:model-value="onUpdateOpen"
    @execute="submit"
  >
    <OperationFailureAlert v-if="failure !== null" :failure="failure" @navigate="dialog.close" />
    <ConsequenceBox tone="warning" title="次のようになります" :items="CONSEQUENCES" />
    <form v-if="!isRefused" novalidate @submit.prevent="submit">
      <TemporaryPasswordField
        v-model="password"
        label="仮パスワード"
        input-id="dlg-user-password-input"
        :error="passwordError"
        :disabled="dialog.isPending.value"
        @update:model-value="onInput"
      />
    </form>
  </ConfirmDialog>
</template>
