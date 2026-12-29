<script setup lang="ts">
// 仮パスワードの入力欄(U2・仮パスワードの設定ダイアログ。認証の画面仕様 5.2)。管理者が本人に伝える値なので伏せない:
// 打ち間違いに気づけることと、ブラウザが管理者自身のパスワードとして保存しないことを優先する。
import FormField from '@/shared/ui/FormField.vue'

defineProps<{
  label: string
  /** 入力欄の id(エラー要約のリンク先) */
  inputId: string
  error: string | null
  disabled?: boolean
  testid?: string
}>()

const password = defineModel<string>({ required: true })

const HELP =
  '12〜128 文字。本人に伝えてください。初回ログインのときに、本人が新しいパスワードに変えます。'
</script>

<template>
  <FormField :label="label" required :input-id="inputId" :help="HELP" :error="error">
    <template #default="{ inputId: id, describedBy, invalid }">
      <v-text-field
        :id="id"
        v-model="password"
        class="temporary-password"
        type="text"
        autocomplete="off"
        autocapitalize="none"
        spellcheck="false"
        hide-details
        :disabled="disabled"
        :error="invalid"
        :aria-invalid="invalid ? 'true' : undefined"
        :aria-describedby="describedBy"
        :data-testid="testid"
      />
    </template>
  </FormField>
</template>

<style scoped>
.temporary-password :deep(input) {
  font-family: var(--font-mono);
}
@media (max-width: 599px) {
  .temporary-password {
    --v-input-control-height: 44px;
  }
}
</style>
