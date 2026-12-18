// S3・S4 のフォームの状態(F 3.9): 値・クライアントの検証・サーバーのエラー・送信中。保存は `createSource`・`updateSource`。
//
// 管理操作としての要点(E 5.8・6.3・6.5・7.1・7.4):
// - 検証: 項目からフォーカスが外れたときと、送信時(全項目)。エラーがあれば送信せず、エラー要約を出す
// - 二重送信の防止: 送信中は送信しない。成功したあとも、移動が終わるまで再び送れない
// - 結果: 成功は S2 へ移動+スナックバー。失敗は入力を残し、項目別・上部アラートに出す(スナックバーは使わない)
// - 結果不明(結果が分からない失敗): 同じ内容の再送は安全なので「もう一度保存」(`submit` をもう一度呼ぶ)
// - S4 の保存の失敗では、編集用クエリを取り直さない(`useInvalidatingMutation`。入力の元の値が差し替わらない)
import { computed, onScopeDispose, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'

import { describeError } from '@/admin/api'
import { ROUTE_NAMES } from '@/admin/lib/routeNames'
import { hasTooManyDigits } from '@/admin/lib/validation/rules'
import { useCreateSourceMutation } from '@/admin/queries/mutations/createSource'
import { useUpdateSourceMutation } from '@/admin/queries/mutations/updateSource'
import { useSnackbar } from '@/shared/ui/useSnackbar'
import type { ErrorSummaryItem } from '@/shared/ui/ErrorSummary.vue'

import {
  CONNECTORS,
  type ConnectorType,
  type ListKey,
} from '@/admin/features/sources/form/connectors/registry'
import type { FieldKey } from '@/admin/features/sources/form/fieldMap'
import {
  hasFormErrors,
  mergeFormErrors,
  toSummaryItems,
  validateSourceForm,
} from '@/admin/features/sources/form/rules'
import {
  describeSaveFailure,
  visibleServerErrors,
  type FormAlert,
} from '@/admin/features/sources/form/serverErrors'
import {
  cloneSourceFormValues,
  type SourceFormErrors,
  type SourceFormMode,
  type SourceFormValues,
} from '@/admin/features/sources/form/sourceFormModel'
import { toRegisterRequest, toUpdateRequest } from '@/admin/features/sources/form/toRequest'

export type UseSourceFormOptions = {
  mode: SourceFormMode
  /** S3 は空欄の初期値、S4 は `fromSettings` の結果。複製して使う */
  initial: SourceFormValues
  /** S4: 取得した時点で削除中(編集不可)か */
  initialDeleting?: boolean
  /**
   * S4: 保存されている cron 式が読めない(`unavailable.schedule_cron=malformed`)。cron は任意項目だが、空のまま保存すると
   * 読めなかった値を「手動のみ」で上書きするので、cron 式を入力するか「手動実行のみにする」を選ぶまで保存できない(E 7.6)。
   */
  unreadableCron?: boolean
}

/** 一覧入力に渡すエラー(行のクライアントの検証は入力欄が「触れたか」で出し分けるので、全行を渡す)。 */
export type ListDisplay = {
  list: string | undefined
  clientRows: Record<number, string>
  serverRows: Record<number, string>
}

export function useSourceForm(options: UseSourceFormOptions) {
  const { mode } = options
  const router = useRouter()
  const { show } = useSnackbar()
  const createMutation = useCreateSourceMutation()
  const updateMutation = useUpdateSourceMutation()

  const values = reactive<SourceFormValues>(cloneSourceFormValues(options.initial))
  let isDisposed = false
  onScopeDispose(() => {
    isDisposed = true
  })

  const touchedFields = reactive(new Set<FieldKey>())
  // S4: 桁数の上限を超える既存値(Crawler の API を直接使った登録など)は、初期表示の時点で専用のエラーを出す(保存はできない。FARC-U-13)。
  // 空欄の必須(読めない値)は、上部の警告で知らせるので、ここでは出さない。
  if (mode === 'edit') {
    if (hasTooManyDigits(values.ttlValue)) touchedFields.add('ttl')
    if (hasTooManyDigits(values.minDeleteCount)) touchedFields.add('minDeleteCount')
  }
  /** 送信を試みたか。以降は、触れていない項目のエラーも出す */
  const submitted = ref(false)
  const isPending = ref(false)
  /** 保存が成功し、S2 への移動を待っている(二重送信を防ぐ) */
  const isCompleted = ref(false)
  const isDeleting = ref(options.initialDeleting === true)

  const serverState = ref<{ errors: SourceFormErrors; snapshot: SourceFormValues } | null>(null)
  const alert = ref<FormAlert | null>(null)

  /** エラー要約を出しているか(送信で出し、成功・再送で消す。0 件になっても消える) */
  const isSummaryOpen = ref(false)
  /** エラー要約を新しく出すたびに増やす(画面が、フォーカスを要約に移す合図にする) */
  const summaryVersion = ref(0)
  /** 上部アラートを新しく出すたびに増やす(画面が、フォーカスをアラートに移す合図にする) */
  const alertVersion = ref(0)

  /** 読めない cron について、「手動実行のみにする」を選んだ */
  const isManualCronChosen = ref(false)
  const isCronUnreadable = options.unreadableCron === true
  /** cron の扱いを決める必要がある(読めない cron のまま、cron 式の入力も「手動のみ」の選択もない) */
  const isCronChoiceRequired = computed(
    () => isCronUnreadable && !isManualCronChosen.value && values.scheduleCron.trim() === '',
  )
  const clientErrors = computed(() =>
    validateSourceForm(values, mode, { requireCron: isCronChoiceRequired.value }),
  )
  const serverErrors = computed<SourceFormErrors>(() =>
    serverState.value === null
      ? {}
      : visibleServerErrors(serverState.value.errors, serverState.value.snapshot, values),
  )

  /**
   * エラー要約の項目。送信時の内容を控えず、**現在も残っているエラー**に追従する(直した項目は消え、件数も減る)。
   * 文言は項目のエラーと同一(sources 2.3)。フォーカスの移動は送信時だけ(`summaryVersion`)。
   */
  const summaryItems = computed<readonly ErrorSummaryItem[]>(() =>
    isSummaryOpen.value
      ? toSummaryItems(mergeFormErrors(serverErrors.value, clientErrors.value))
      : [],
  )
  watch(
    () => isSummaryOpen.value && summaryItems.value.length === 0,
    (isEmpty) => {
      if (isEmpty) isSummaryOpen.value = false
    },
  )

  const isSubmitting = computed(() => isPending.value || isCompleted.value)

  function shownClientError(key: FieldKey): string | undefined {
    if (!submitted.value && !touchedFields.has(key)) return undefined
    return clientErrors.value[key]
  }

  /** 項目の下に出すエラー(サーバーのエラーが先。サーバーのエラーは、その項目を編集するまで残る)。 */
  function fieldError(key: FieldKey): string | null {
    return serverErrors.value[key] ?? shownClientError(key) ?? null
  }

  function listDisplay(list: ListKey): ListDisplay {
    const client = clientErrors.value[list]
    const server = serverErrors.value[list]
    // 件数の超過は、触れる前でも(貼り付け・追加で超えた時点で)一覧の下に出す。
    // 0 件(必須の一覧)のエラーは、送信するまで出さない(行を消した直後は、一覧の空の文言で足りる)
    const config: Record<string, unknown> = values.connectorConfigs[values.connectorType]
    const isEmpty = (config[list] as string[] | undefined)?.length === 0
    return {
      list: server?.list ?? (isEmpty && !submitted.value ? undefined : client?.list),
      clientRows: client?.rows ?? {},
      serverRows: server?.rows ?? {},
    }
  }

  function touch(key: FieldKey): void {
    touchedFields.add(key)
  }

  /** 送信の結果としてエラー要約を出す(エラーがあるときだけ。フォーカスを要約に移す合図も出す)。 */
  function showSummary(hasErrors: boolean): void {
    isSummaryOpen.value = hasErrors
    if (hasErrors) summaryVersion.value += 1
  }

  function applyFailure(thrown: unknown, snapshot: SourceFormValues): void {
    const operation = mode === 'create' ? 'registerSource' : 'updateSource'
    const failure = describeSaveFailure(describeError(thrown, { operation }), {
      mode,
      connectorType: snapshot.connectorType,
    })
    if (failure.deleting) {
      isDeleting.value = true
      // 編集不可に切り替わったことを、削除中のアラートにフォーカスして知らせる
      alertVersion.value += 1
    }

    // エラーを受けた時点ではなく、**送信した時点**の値と比べる(送信中に編集した項目のエラーを、誤って消さない)
    serverState.value = { errors: failure.fieldErrors, snapshot }
    alert.value = failure.alert
    if (failure.alert !== null) alertVersion.value += 1
    // 項目別のエラーがあるときは、クライアントの検証と同じ形でエラー要約を出す(sources 2.4)
    showSummary(toSummaryItems(failure.fieldErrors).length > 0)
  }

  /** 送信した内容(「もう一度保存」は、これをそのまま送り直す。同じ内容の再送は安全。E 6.5)。 */
  type SentRequest = {
    /** 送った内容の識別(`requestFingerprint`)。画面の現在の内容と比べて、同じ内容の再送かを判定する */
    fingerprint: string
    /** S2 の遷移先・確認リンクの識別子(送信時の値。送信後に入力欄を編集しても変わらない) */
    sourceId: string
    snapshot: SourceFormValues
    send: () => Promise<{ source_id: string }>
    successMessage: string
  }
  const lastSent = ref<SentRequest | null>(null)
  /** 結果不明のアラートの「確認」リンクが指す識別子(送信時の値) */
  const sentSourceId = computed(() => lastSent.value?.sourceId ?? values.sourceId)

  /** リクエスト(送り先の識別子と本文)の識別。検証に通らず本文を組み立てられないときは null。 */
  function requestFingerprint(source: SourceFormValues): string | null {
    const body = mode === 'create' ? toRegisterRequest(source) : toUpdateRequest(source)
    return body === null ? null : JSON.stringify({ sourceId: source.sourceId, body })
  }

  /**
   * 結果不明のあとの「もう一度保存」は、直前に送った内容をそのまま送り直す。画面の入力がそれと違う(検証エラーで組み立てられない場合も含む)間は、
   * 画面と違う内容を送らないよう無効にする(通常の保存ボタンで、画面の内容を送る)。
   */
  const canResend = computed(
    () => lastSent.value !== null && lastSent.value.fingerprint === requestFingerprint(values),
  )

  function buildRequest(): SentRequest | null {
    const snapshot = cloneSourceFormValues(values)
    const fingerprint = requestFingerprint(snapshot)
    if (fingerprint === null) return null
    if (mode === 'create') {
      const body = toRegisterRequest(snapshot)
      if (body === null) return null
      return {
        fingerprint,
        sourceId: snapshot.sourceId,
        snapshot,
        send: () => createMutation.mutateAsync({ body }),
        successMessage: 'データソースを登録しました',
      }
    }
    const body = toUpdateRequest(snapshot)
    if (body === null) return null
    return {
      fingerprint,
      sourceId: snapshot.sourceId,
      snapshot,
      send: () => updateMutation.mutateAsync({ path: { source_id: snapshot.sourceId }, body }),
      successMessage: '設定を保存しました',
    }
  }

  async function execute(request: SentRequest): Promise<void> {
    lastSent.value = request
    isPending.value = true
    try {
      const saved = await request.send()
      await onSaved(saved.source_id, request.successMessage)
    } catch (thrown) {
      applyFailure(thrown, request.snapshot)
    } finally {
      isPending.value = false
    }
  }

  /** 保存(S3 は登録)。検証に通れば送る。 */
  async function submit(): Promise<void> {
    // 二重送信を防ぐ(ボタンの無効化が間に合わない連打も)。削除中は送らない。
    if (isSubmitting.value || isDeleting.value) return

    CONNECTORS[values.connectorType].trimInput(values.connectorConfigs)
    submitted.value = true
    alert.value = null
    serverState.value = null

    const errors = clientErrors.value
    if (hasFormErrors(errors)) {
      showSummary(true)
      return
    }
    showSummary(false)

    const request = buildRequest()
    if (request === null) return
    await execute(request)
  }

  /** 「もう一度保存」(結果不明のとき)。直前に送った内容を、そのまま送り直す。 */
  async function resend(): Promise<void> {
    const request = lastSent.value
    if (request === null || !canResend.value || isSubmitting.value || isDeleting.value) return

    alert.value = null
    serverState.value = null
    showSummary(false)
    await execute(request)
  }

  /** S4: 保存されている値から、登録済みの文書に影響する変更をしている */
  const affectsRegisteredDocuments = computed(
    () =>
      mode === 'edit' &&
      CONNECTORS[values.connectorType].affectsRegisteredDocuments(
        options.initial.connectorConfigs,
        values.connectorConfigs,
      ),
  )

  /**
   * S3 で種別を切り替える(入力した値は、種別ごとに保つ)。切り替えた先の入力欄はまだ触れていないので、
   * 前の種別の送信を理由にエラーを出さない。
   */
  watch(
    (): ConnectorType => values.connectorType,
    () => {
      submitted.value = false
      isSummaryOpen.value = false
      // 取得設定に由来するアラートは前の種別のものなので閉じる。結果不明などの、再送に要るアラートは残す
      const kind = alert.value?.kind
      if (kind === 'config-message' || kind === 'unexpected-response') alert.value = null
    },
  )

  /** 読めない cron について、「手動実行のみにする」(cron は空のまま `null` で保存する)を選ぶ。 */
  function chooseManualCron(): void {
    isManualCronChosen.value = true
  }

  async function onSaved(sourceId: string, message: string): Promise<void> {
    isCompleted.value = true
    show(message)
    // 画面が破棄されたあと(送信中に別の画面へ移動した)に、保存の遷移で利用者を連れ戻さない
    if (isDisposed) return
    try {
      const failure = await router.push({ name: ROUTE_NAMES.sourceDetail, params: { sourceId } })
      // 移動に失敗しても、保存は成功している(同じ画面に残るので、再び送れるようにする)
      if (failure !== undefined) isCompleted.value = false
    } catch {
      isCompleted.value = false
    }
  }

  return {
    values,
    mode,
    submitted,
    isSubmitting,
    isDeleting,
    alert,
    alertVersion,
    summaryItems,
    summaryVersion,
    fieldError,
    listDisplay,
    touch,
    submit,
    resend,
    canResend,
    sentSourceId,
    isCronUnreadable,
    isCronChoiceRequired,
    isManualCronChosen,
    chooseManualCron,
    affectsRegisteredDocuments,
  }
}

export type SourceFormState = ReturnType<typeof useSourceForm>
