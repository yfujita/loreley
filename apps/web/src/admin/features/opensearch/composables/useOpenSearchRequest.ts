// O1 リクエスト送信タブの**ページ単位の状態**(E 8・opensearch 2.7。FARC-P-49): 入力(メソッド・パス・本文)・入力のエラー・
// 最後の結果・実行中・結果の通知文。`useOpenSearchPage` が呼び、`OpenSearchPage` が生きている間(同一画面にいる間)だけ保持する。
// タブの中身は切替で描画から外れる(`v-if`)ので、タブ内のコンポーネントには持たせない。保存はしない(URL・ストレージに入れない。R14)。
//
// 実行(`submit`)の流れ(E 6.8):
// - 画面側でパスを確認する。エラーなら送らず、エラー要約を出す(`summaryVersion` を増やして、画面がフォーカスを移す)
// - 200 は結果を置く(OpenSearch の 4xx・5xx も通常の結果)。前回の結果は、実行中も残す
// - 400 は入力欄のエラー(結果は変えない)。実行中に書き換えた項目には出さない(送信時から変わっていない項目だけ)
//   503 等は結果のカードの中のエラーブロック(前回の結果は消える。「再試行」は置かない)
// - 二重実行は、同期のフラグで防ぐ(ボタンの無効化が間に合わない連打も)
//
// 最後の結果は mutation の `data` に頼らない。再実行の開始時に `data` が捨てられ、前回の結果を残せないため(FARC-U-27)。
// 結果を自前の状態に移したら、mutation は `reset()` する(`gcTime: 0` と合わせて、要求・応答を MutationCache にも残さない)。
import { computed, reactive, ref, watch } from 'vue'

import { describeError } from '@/admin/api'
import type { FailureText, ViewDiagnostic } from '@/admin/lib/viewState'
import { useSendOpensearchRequestMutation } from '@/admin/queries/mutations/sendOpensearchRequest'

import {
  INITIAL_REQUEST_FORM,
  keepUnchangedFieldErrors,
  mapServerErrors,
  toRequestBody,
  toSummaryItems,
  validateRequestForm,
  type RequestFieldKey,
  type RequestFormErrors,
  type RequestFormValues,
  type RequestMethod,
} from '@/admin/features/opensearch/models/requestForm'
import {
  toResponseContent,
  type ResponseContent,
} from '@/admin/features/opensearch/models/responseBody'
import { isErrorStatus } from '@/admin/features/opensearch/models/responseStatus'

/** 実行したリクエスト。入力欄を書き換えたあとでも、表示中の結果がどのリクエストのものか分かるように、送信時の値を持つ。 */
export type SentRequest = { method: RequestMethod; path: string }

export type ResponseSnapshot = {
  request: SentRequest
  status: number
  truncated: boolean
  content: ResponseContent
}

/** 結果のカードのエラーブロック(503・network・timeout・invalid_response・想定外の code)。 */
export type RequestFailure = {
  attemptedAt: Date
  /** 想定外の code のときだけ(`code` と HTTP ステータス。`message` は出さない) */
  diagnostic: ViewDiagnostic | null
  /** 理由を示せる失敗(入口の検査の拒否)の文言 */
  failureText?: FailureText
}

export type ResultView =
  // 未実行(空の状態)
  | { kind: 'empty' }
  // 実行中。前回の結果があれば残す(なければスケルトン)
  | { kind: 'pending'; previous: ResponseSnapshot | null }
  | { kind: 'result'; snapshot: ResponseSnapshot }
  | { kind: 'error'; failure: RequestFailure }

export const SENDING_ANNOUNCEMENT = 'OpenSearch にリクエストを送信しています'
const MAX_ANNOUNCED_PATH_LENGTH = 80

function announcePath(path: string): string {
  return path.length > MAX_ANNOUNCED_PATH_LENGTH
    ? `${path.slice(0, MAX_ANNOUNCED_PATH_LENGTH)}…`
    : path
}

/** 完了の通知。本文は含めない(長いため。本文の領域にフォーカスして読む)。 */
export function describeCompletion(snapshot: ResponseSnapshot): string {
  const { request, status, truncated } = snapshot
  return [
    `${request.method} ${announcePath(request.path)} の結果。ステータス ${status}。`,
    isErrorStatus(status) ? 'OpenSearch が返した応答です。' : '',
    truncated ? '先頭 1 MiB だけを表示しています。' : '',
  ].join('')
}

export function useOpenSearchRequest() {
  const mutation = useSendOpensearchRequestMutation()

  const form = reactive<RequestFormValues>({ ...INITIAL_REQUEST_FORM })
  const errors = ref<RequestFormErrors>({})
  /** エラー要約を新しく出すたびに増やす(画面が、フォーカスを要約に移す合図にする) */
  const summaryVersion = ref(0)
  const result = ref<ResponseSnapshot | null>(null)
  const failure = ref<RequestFailure | null>(null)
  /** 実行中。`mutation.isPending` は通知が遅れるので、同期で立てる自前のフラグを二重実行のガードに使う */
  const isSending = ref(false)
  /** 結果の通知文(常駐の `role="status"` の中身。エラーは `role="alert"` が読むので空にする) */
  const announcement = ref('')

  const summaryItems = computed(() => toSummaryItems(errors.value))

  // 入力を直し始めたら、その欄のエラーを消す(E 7.1)。項目に紐づかないエラー(`form`)は、どれかを編集したら消す。
  function clearErrors(...fields: RequestFieldKey[]): void {
    const clearedKeys: Array<RequestFieldKey | 'form'> = ['form', ...fields]
    // 消すものがなければ、何もしない(エラーの表示を作り直さない)
    if (!clearedKeys.some((key) => key in errors.value)) return
    const remaining = { ...errors.value }
    for (const key of clearedKeys) delete remaining[key]
    errors.value = remaining
  }
  watch(
    () => form.method,
    () => clearErrors('method', 'body'),
  )
  watch(
    () => form.path,
    () => clearErrors('path'),
  )
  watch(
    () => form.body,
    () => clearErrors('body'),
  )

  function showInputErrors(next: RequestFormErrors): void {
    errors.value = next
    announcement.value = ''
    summaryVersion.value += 1
  }

  function showFailure(thrown: unknown, sent: RequestFormValues): void {
    const description = describeError(thrown, { operation: 'sendOpensearchRequest' })
    if (description.target === 'field') {
      // 実行中に書き換えた項目のエラーは捨てる。残るものがなければ、要約も出さずフォーカスも動かさない
      const kept = keepUnchangedFieldErrors(mapServerErrors(description.fieldErrors), sent, form)
      if (Object.keys(kept).length > 0) showInputErrors(kept)
      else announcement.value = ''
      return
    }
    // 503 等: 結果のカードがエラーブロックに置き換わり、前回の結果は消える
    result.value = null
    failure.value = {
      attemptedAt: new Date(),
      diagnostic: description.unexpected ? description.diagnostic : null,
      ...(description.entranceFailure !== undefined && {
        failureText: description.entranceFailure,
      }),
    }
    announcement.value = ''
  }

  async function submit(): Promise<void> {
    if (isSending.value) return
    const inputErrors = validateRequestForm(form)
    if (Object.keys(inputErrors).length > 0) {
      showInputErrors(inputErrors)
      return
    }

    errors.value = {}
    const sent: RequestFormValues = { ...form }
    const body = toRequestBody(form)
    const request: SentRequest = { method: body.method, path: body.path }
    isSending.value = true
    announcement.value = SENDING_ANNOUNCEMENT
    try {
      const response = await mutation.mutateAsync({ body })
      const snapshot: ResponseSnapshot = {
        request,
        status: response.status,
        truncated: response.truncated,
        content: toResponseContent(request.method, response),
      }
      result.value = snapshot
      failure.value = null
      announcement.value = describeCompletion(snapshot)
    } catch (thrown) {
      showFailure(thrown, sent)
    } finally {
      isSending.value = false
      // 結果・失敗は自前の状態に移したので、mutation(要求・応答)は残さない
      mutation.reset()
    }
  }

  const resultView = computed<ResultView>(() => {
    if (isSending.value) return { kind: 'pending', previous: result.value }
    if (failure.value !== null) return { kind: 'error', failure: failure.value }
    if (result.value !== null) return { kind: 'result', snapshot: result.value }
    return { kind: 'empty' }
  })

  return { form, errors, summaryItems, summaryVersion, isSending, resultView, announcement, submit }
}
