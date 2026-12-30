// U2・U3 のフォームの状態: 値・検証・閲覧範囲の選択肢(EP-01)・保存(EP-17・19)の結果。
import { computed, onScopeDispose, reactive, ref, shallowRef } from 'vue'
import { useRouter } from 'vue-router'

import { describeError, type User } from '@/admin/api'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import { findTemporaryPasswordProblem } from '@/admin/lib/validation/temporaryPassword'
import { useCreateUserMutation } from '@/admin/queries/mutations/createUser'
import { useUpdateUserMutation } from '@/admin/queries/mutations/updateUser'
import { useSourcesListQuery } from '@/admin/queries/sources'
import { useSnackbar } from '@/shared/ui/useSnackbar'

import {
  describeUserSaveFailure,
  OUTDATED_ALERT,
  type UserFormAlert,
} from '@/admin/features/users/form/saveFailure'
import {
  findUsernameProblem,
  hasSameSettings,
  toFormValues,
  toSourceAccessBody,
  type UserFormErrors,
  type UserFormMode,
} from '@/admin/features/users/form/userForm'

export const USER_FIELD_IDS = {
  username: 'user-form-username',
  password: 'user-form-password',
} as const

type Field = keyof typeof USER_FIELD_IDS

export function useUserForm(options: { mode: UserFormMode; initial: User | null }) {
  const { mode, initial } = options
  const router = useRouter()
  const { show } = useSnackbar()
  const createMutation = useCreateUserMutation()
  const updateMutation = useUpdateUserMutation()
  const sourcesQuery = useSourcesListQuery()

  const values = reactive(toFormValues(initial))
  /** 保存の条件(`version`)と、保存済みの閲覧範囲の元になる `User`(U3) */
  const base = shallowRef(initial)

  const sourceOptions = computed(() =>
    (sourcesQuery.data.value?.items ?? []).map((item) => ({
      sourceId: item.source_id,
      isDeleting: item.status === 'deleting',
    })),
  )
  const listedIds = computed(() =>
    sourcesQuery.data.value === undefined
      ? null
      : sourceOptions.value.map((option) => option.sourceId),
  )
  const isSourcesFailed = computed(() => sourcesQuery.isLoadingError.value)
  /** 閲覧の範囲を見ないまま、guest を有効にしようとしている(公開する内容を確かめてから保存させる) */
  const isScopeUnconfirmed = computed(
    () =>
      initial?.is_guest === true && !initial.enabled && values.enabled && listedIds.value === null,
  )

  async function reloadSources(): Promise<void> {
    await sourcesQuery.refetch({ cancelRefetch: false })
  }

  const errors = reactive<UserFormErrors>({})
  const alert = shallowRef<UserFormAlert | null>(null)
  const isPending = ref(false)
  /** 保存が成功し、一覧への移動を待っている(二重送信を防ぐ) */
  const isCompleted = ref(false)
  /** ほかの管理者が変更した。読み直すまで保存できない */
  const isOutdated = ref(false)
  /** エラー要約を出し直すたびに増やす(画面がフォーカスを移す合図) */
  const summaryVersion = ref(0)
  /** アラートを出し直すたびに増やす(同上) */
  const alertVersion = ref(0)
  let isDisposed = false
  onScopeDispose(() => {
    isDisposed = true
  })

  const isSubmitting = computed(() => isPending.value || isCompleted.value)
  const summaryItems = computed(() =>
    (Object.keys(USER_FIELD_IDS) as Field[]).flatMap((field) => {
      const message = errors[field]
      return message === undefined ? [] : [{ fieldId: USER_FIELD_IDS[field], message }]
    }),
  )

  const VALIDATORS: Record<Field, () => string | null> = {
    username: () => findUsernameProblem(values.username),
    password: () => findTemporaryPasswordProblem(values.password, values.username),
  }

  function setError(field: Field, message: string | null): void {
    if (message === null) delete errors[field]
    else errors[field] = message
  }

  /** エラーのある項目は、入力のたびに見直す。 */
  function revalidate(field: Field): void {
    if (errors[field] !== undefined) setError(field, VALIDATORS[field]())
  }

  function showAlert(next: UserFormAlert | null): void {
    alert.value = next
    if (next !== null) alertVersion.value += 1
  }

  function save(): Promise<User> {
    const sourceAccess = toSourceAccessBody(
      values,
      listedIds.value,
      base.value?.source_access ?? null,
    )
    if (base.value === null) {
      return createMutation.mutateAsync({
        body: {
          username: values.username,
          password: values.password,
          role: values.role,
          source_access: sourceAccess,
        },
      })
    }
    return updateMutation.mutateAsync({
      path: { username: base.value.username },
      body: {
        role: values.role,
        enabled: values.enabled,
        source_access: sourceAccess,
        version: base.value.version,
      },
    })
  }

  async function goToList(): Promise<void> {
    // 画面が破棄されたあと(送信中に別の画面へ移動した)に、利用者を連れ戻さない
    if (isDisposed) return
    try {
      const failure = await router.push({ name: ROUTE_NAMES.users })
      if (failure !== undefined) isCompleted.value = false
    } catch {
      isCompleted.value = false
    }
  }

  async function submit(): Promise<void> {
    if (isSubmitting.value || isOutdated.value || isScopeUnconfirmed.value) return
    showAlert(null)
    if (mode === 'create') {
      for (const field of Object.keys(USER_FIELD_IDS) as Field[]) {
        setError(field, VALIDATORS[field]())
      }
      if (summaryItems.value.length > 0) {
        summaryVersion.value += 1
        return
      }
    }

    isPending.value = true
    try {
      const saved = await save()
      isCompleted.value = true
      show(`ユーザー「${saved.username}」を${mode === 'create' ? '登録' : '保存'}しました`)
      await goToList()
    } catch (thrown) {
      const operation = mode === 'create' ? 'createUser' : 'updateUser'
      const description = describeError(thrown, { operation })
      const failure = describeUserSaveFailure(description, mode, values.username)
      Object.assign(errors, failure.fieldErrors)
      if (failure.alert?.action === 'reload') isOutdated.value = true
      showAlert(failure.alert)
      if (Object.keys(failure.fieldErrors).length > 0) summaryVersion.value += 1
    } finally {
      isPending.value = false
    }
  }

  /**
   * 仮パスワードの設定で `version` が進んだ。ほかの項目が読み込んだときと同じなら `version` だけを取り込み、
   * 違えばほかの管理者の変更があるので、読み直しを促す。
   */
  function applyPasswordChange(updated: User): void {
    const current = base.value
    if (current === null) return
    if (!hasSameSettings(current, updated)) {
      isOutdated.value = true
      showAlert(OUTDATED_ALERT)
      return
    }
    base.value = { ...current, version: updated.version }
  }

  return {
    values,
    errors,
    alert,
    alertVersion,
    summaryItems,
    summaryVersion,
    isSubmitting,
    isOutdated,
    isScopeUnconfirmed,
    sourceOptions,
    listedIds,
    isSourcesFailed,
    reloadSources,
    savedSourceAccess: initial?.source_access ?? null,
    revalidate,
    submit,
    applyPasswordChange,
  }
}
