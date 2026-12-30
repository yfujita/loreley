<script setup lang="ts">
// U2 登録・U3 編集のフォーム(認証の画面仕様 5.2)。2 枚のカードと、下に右寄せの操作。
// 状態は `useUserForm` が持つ。U3 は取得した `User` で始める。
import { computed, nextTick, useTemplateRef, watch } from 'vue'

import DetailCard from '@/admin/components/detail-card/DetailCard.vue'
import SettingSwitch from '@/admin/components/form-parts/SettingSwitch.vue'
import TemporaryPasswordField from '@/admin/components/temporary-password/TemporaryPasswordField.vue'
import type { User } from '@/admin/api'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import { mdiRefresh } from '@/shared/theme/icons'
import ErrorSummary from '@/shared/ui/ErrorSummary.vue'
import FormField from '@/shared/ui/FormField.vue'
import PageAlert from '@/shared/ui/PageAlert.vue'

import RadioFieldset from '@/admin/features/users/components/RadioFieldset.vue'
import SourceAccessFields from '@/admin/features/users/components/SourceAccessFields.vue'
import { USER_FIELD_IDS, useUserForm } from '@/admin/features/users/composables/useUserForm'
import { GUEST_USERNAME } from '@/admin/features/users/form/userForm'

const props = defineProps<{
  /** U3 の取得結果。null は登録(U2)。マウント時に 1 度だけ使う */
  initial: User | null
  /** 自分を編集している(ロールと有効は変えられない) */
  isSelf?: boolean
}>()

const emit = defineEmits<{ reload: [] }>()

const mode = props.initial === null ? 'create' : 'edit'
const form = useUserForm({ mode, initial: props.initial })
const { values, errors } = form
const testidPrefix = mode === 'create' ? 'u2' : 'u3'
const saveLabel = mode === 'create' ? '登録' : '保存'
const SELF_REASON = '自分のロールと有効・無効は変更できません。'
const isGuest = props.initial?.is_guest === true
/** 組み込みの guest ではない、同じ名前の一般ユーザー */
const isGuestNameTaken = props.initial?.username === GUEST_USERNAME && !isGuest
const submitReason = computed(() => {
  if (form.isOutdated.value) return '最新の内容を読み込むまで保存できません。'
  if (form.isScopeUnconfirmed.value)
    return '閲覧の範囲を確かめられるまで、有効にして保存できません。'
  return null
})

const ROLE_OPTIONS = [
  { value: 'user', label: '一般 — 検索とチャットを使えます' },
  { value: 'admin', label: '管理者 — 管理画面も使えます。閲覧できるデータソースは増えません' },
] as const

const sourcesStatus = computed(() => {
  if (form.listedIds.value !== null) return 'listed'
  return form.isSourcesFailed.value ? 'failed' : 'loading'
})

const summary = useTemplateRef<InstanceType<typeof ErrorSummary>>('summary')
const alertElement = useTemplateRef<HTMLElement>('alertElement')
watch(form.summaryVersion, () => void nextTick(() => summary.value?.focus()))
watch(form.alertVersion, () => void nextTick(() => alertElement.value?.focus()))

defineExpose({ applyPasswordChange: form.applyPasswordChange })
</script>

<template>
  <form
    class="user-form"
    novalidate
    :aria-label="mode === 'create' ? 'ユーザーの登録' : 'ユーザーの編集'"
    :data-testid="`${testidPrefix}-form`"
    @submit.prevent="form.submit()"
  >
    <ErrorSummary ref="summary" :items="form.summaryItems.value" />
    <div v-if="form.alert.value !== null" ref="alertElement" tabindex="-1">
      <PageAlert
        :type="form.alert.value.variant"
        role="alert"
        :title="form.alert.value.title"
        :data-testid="`${testidPrefix}-alert`"
      >
        <p v-if="form.alert.value.message !== undefined">{{ form.alert.value.message }}</p>
        <p v-if="form.alert.value.diagnostic !== undefined" class="text-caption-sm">
          {{ form.alert.value.diagnostic }}
        </p>
        <template v-if="form.alert.value.action !== undefined" #actions>
          <v-btn
            v-if="form.alert.value.action === 'reload'"
            variant="outlined"
            size="small"
            :prepend-icon="mdiRefresh"
            @click="emit('reload')"
            >最新の内容を読み込む</v-btn
          >
          <v-btn v-else variant="outlined" size="small" :to="{ name: ROUTE_NAMES.users }"
            >ユーザー一覧で確認</v-btn
          >
        </template>
      </PageAlert>
    </div>

    <PageAlert
      v-if="initial?.needs_public_approval"
      type="warning"
      title="ログインなしの利用は、今は無効です"
      data-testid="u3-guest-approval"
    >
      <p>
        公開構成(LORELEY_PUBLIC_ORIGIN
        の設定あり)では、改めて有効にするまで使えません。使う場合は、閲覧の範囲を確かめてからスイッチをオンにして保存してください。オフのまま保存すると、無効に決まり、この案内は消えます。
      </p>
    </PageAlert>
    <PageAlert
      v-if="isGuestNameTaken"
      type="info"
      title="組み込みのゲストではありません"
      data-testid="u3-guest-name-taken"
    >
      <p>
        同じ名前のユーザーがいるため、ログインなしの利用は使えません。使えるようにする手順は、README
        を参照してください。
      </p>
    </PageAlert>

    <DetailCard title="基本" testid="user-form-card-basic">
      <div class="user-form__fields">
        <template v-if="mode === 'create'">
          <FormField
            label="ユーザー名"
            required
            :input-id="USER_FIELD_IDS.username"
            help="半角の英小文字か数字で始まり、英小文字・数字と . _ - が使えます(64 文字まで)。登録後は変更できません。"
            :error="errors.username"
          >
            <template #default="{ inputId, describedBy, invalid }">
              <v-text-field
                :id="inputId"
                v-model="values.username"
                class="user-form__mono"
                autocomplete="off"
                autocapitalize="none"
                spellcheck="false"
                hide-details
                :error="invalid"
                :aria-invalid="invalid ? 'true' : undefined"
                :aria-describedby="describedBy"
                data-testid="user-form-username"
                @update:model-value="form.revalidate('username')"
              />
            </template>
          </FormField>
          <TemporaryPasswordField
            v-model="values.password"
            label="仮パスワード"
            :input-id="USER_FIELD_IDS.password"
            :error="errors.password ?? null"
            testid="user-form-password"
            @update:model-value="form.revalidate('password')"
          />
        </template>
        <template v-if="isGuest">
          <p class="user-form__guest-note">
            ログインしていない人に使われる、組み込みのユーザーです。使えるのは検索とチャットだけです。ロールは変更できず、パスワードもありません。
          </p>
          <!-- 初期値が構成で変わるので、状態の文字に「(既定)」を付けない。 -->
          <SettingSwitch
            v-model="values.enabled"
            label="ログインなしの利用を有効にする"
            help="オフにすると、検索とチャットにもログインが必要になります。"
            warning="オンの間は、この画面を開ける人なら誰でも、ログインせずに下の範囲の文書を検索できます。チャットを使える環境では、LLM の利用料金もかかります。"
            testid="user-form-enabled"
          />
        </template>
        <template v-else>
          <RadioFieldset
            v-model="values.role"
            legend="ロール"
            :options="ROLE_OPTIONS"
            :disabled="isSelf"
            :reason="isSelf ? SELF_REASON : undefined"
            testid="user-form-role"
          />
          <SettingSwitch
            v-if="mode === 'edit'"
            v-model="values.enabled"
            label="このユーザーを有効にする"
            help="オフにすると、ログインできなくなります。"
            warning="保存すると、ログイン中の画面と API トークンが次の操作から使えなくなります。有効に戻しても、元のトークンは使えません。"
            :warning-value="false"
            :default-value="true"
            :disabled="isSelf"
            :reason="isSelf ? SELF_REASON : undefined"
            testid="user-form-enabled"
          />
        </template>
      </div>
    </DetailCard>

    <DetailCard title="閲覧できるデータソース" testid="user-form-card-access">
      <SourceAccessFields
        v-model:mode="values.accessMode"
        v-model:selected-ids="values.sourceIds"
        :options="form.sourceOptions.value"
        :status="sourcesStatus"
        :saved-ids="form.savedSourceAccess?.source_ids ?? []"
        :is-mode-locked="mode === 'edit' && sourcesStatus !== 'listed'"
        :description="
          isGuest
            ? 'ログインしていない人が、検索とチャットで見つけられる文書の範囲です。'
            : undefined
        "
        @retry="form.reloadSources"
      />
    </DetailCard>

    <div class="user-form__actions">
      <v-btn variant="text" :to="{ name: ROUTE_NAMES.users }">キャンセル</v-btn>
      <v-btn
        type="submit"
        :disabled="
          form.isSubmitting.value || form.isOutdated.value || form.isScopeUnconfirmed.value
        "
        :aria-describedby="submitReason !== null ? 'user-form-submit-reason' : undefined"
        data-testid="user-form-submit"
      >
        {{ form.isSubmitting.value ? `${saveLabel}中…` : saveLabel }}
      </v-btn>
      <span
        v-if="submitReason !== null"
        id="user-form-submit-reason"
        class="text-caption-sm text-on-surface-variant"
        :class="{ 'user-form__reason--below': form.isScopeUnconfirmed.value }"
      >
        {{ submitReason }}
      </span>
    </div>
  </form>
</template>

<style scoped>
.user-form {
  display: grid;
  gap: 16px;
}
.user-form__fields {
  display: grid;
  gap: 20px;
  padding: 16px;
}
.user-form__guest-note {
  margin: 0;
}
.user-form__reason--below {
  flex-basis: 100%;
  text-align: right;
}
.user-form__mono :deep(input) {
  font-family: var(--font-mono);
}
.user-form__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 12px;
  align-items: center;
  justify-content: flex-end;
}
@media (max-width: 599px) {
  .user-form__mono {
    --v-input-control-height: 44px;
  }
}
</style>
