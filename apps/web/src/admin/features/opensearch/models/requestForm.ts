// O1 リクエスト送信のフォームのモデル(純粋。opensearch 2.2・2.3・E 7.8)。
// - 画面側の確認はパスだけ(サーバーの規則と同じ。サーバーを正とし、画面の確認が漏れても 400 を入力欄に写す)
// - 送信値の組み立て: パスの前後の空白を除く。`body` は HEAD と空白だけのとき `null`、それ以外は入力のまま
// - EP-15 の 400(`field`・`reason`)→ 入力欄・文言の写像(画面側の確認と同じ文言・同じ見せ方)
import type { FieldErrorEntry, OpenSearchRequestBody } from '@/admin/api'

/** メソッドの選択肢。GET・HEAD だけ(それ以外は画面で選べない。0001 の Q1)。 */
export const REQUEST_METHODS = ['GET', 'HEAD'] as const
export type RequestMethod = (typeof REQUEST_METHODS)[number]

export type RequestFormValues = {
  method: RequestMethod
  path: string
  body: string
}

export const INITIAL_REQUEST_FORM: Readonly<RequestFormValues> = {
  method: 'GET',
  path: '',
  body: '',
}

/** 入力欄(エラーを出す単位)。API の `details.errors[].field` と同じ名前。 */
export type RequestFieldKey = keyof RequestFormValues

/** 項目ごとのエラー文言。`form` は項目に紐づかない 400(リクエスト全体が 1 MiB 超など)で、要約だけに出す。 */
export type RequestFormErrors = Partial<Record<RequestFieldKey | 'form', string>>

export const REQUEST_ERROR_MESSAGES = {
  pathRequired: 'パスを入力してください',
  pathFormat: 'パスは「/」から始めて入力してください(例: /_cluster/health)',
  bodyExclusive:
    'HEAD ではリクエスト本文を送れません。本文を空にするか、メソッドを GET にしてください',
  methodUnsupported: 'メソッドは GET か HEAD を選んでください',
  unknownReason: 'この項目の内容を確認してください',
  wholeRequest:
    'リクエストの内容が正しくありません。リクエスト全体(JSON に包んだ大きさ)が 1 MiB 以内か確認してください',
} as const

/** 要約・ラベルに使う項目名。 */
export const REQUEST_FIELD_LABELS: Readonly<Record<RequestFieldKey, string>> = {
  method: 'メソッド',
  path: 'パス',
  body: 'リクエスト本文',
}

// 制御文字(U+0000〜U+001F・U+007F)。サーバーの検証と同じ範囲で、改行などでリクエスト行を壊せないようにする。
// eslint-disable-next-line no-control-regex -- 制御文字を検出するための範囲指定
const CONTROL_CHARACTER = /[\u0000-\u001f\u007f]/

/** 送るパス(前後の空白を除いたもの)。 */
export function normalizePath(path: string): string {
  return path.trim()
}

/** 画面側の確認(パスだけ)。エラーがなければ空のオブジェクト。 */
export function validateRequestForm(values: RequestFormValues): RequestFormErrors {
  const path = normalizePath(values.path)
  if (path === '') return { path: REQUEST_ERROR_MESSAGES.pathRequired }
  const isValidShape =
    path.startsWith('/') && !path.startsWith('//') && !CONTROL_CHARACTER.test(path)
  return isValidShape ? {} : { path: REQUEST_ERROR_MESSAGES.pathFormat }
}

/**
 * EP-15 に送る本文。3 項目を常に明示する(API は省略と `null`・`""` を「本文なし」とする)。
 * HEAD は本文を送れない(本文欄は無効だが入力した値は消さないので、ここで送らない)。空白だけの本文も「本文なし」。
 * 本文は入力した文字列をそのまま送る(整形・前後の空白の除去・JSON 化をしない。NDJSON も同じ)。
 */
export function toRequestBody(values: RequestFormValues): OpenSearchRequestBody {
  const hasBody = values.method === 'GET' && values.body.trim() !== ''
  return {
    method: values.method,
    path: normalizePath(values.path),
    body: hasBody ? values.body : null,
  }
}

function isRequestField(field: string): field is RequestFieldKey {
  return Object.hasOwn(REQUEST_FIELD_LABELS, field)
}

/** 項目と `reason` の組から、画面の文言を決める。表にない `reason` は「この項目の内容を確認してください」。 */
function messageFor(field: RequestFieldKey, reason: string): string {
  switch (field) {
    case 'path':
      if (reason === 'required') return REQUEST_ERROR_MESSAGES.pathRequired
      if (reason === 'format' || reason === 'type') return REQUEST_ERROR_MESSAGES.pathFormat
      return REQUEST_ERROR_MESSAGES.unknownReason
    case 'body':
      if (reason === 'exclusive') return REQUEST_ERROR_MESSAGES.bodyExclusive
      return REQUEST_ERROR_MESSAGES.unknownReason
    case 'method':
      if (['unsupported', 'required', 'type'].includes(reason)) {
        return REQUEST_ERROR_MESSAGES.methodUnsupported
      }
      return REQUEST_ERROR_MESSAGES.unknownReason
  }
}

/**
 * 400 `invalid_request` の `details.errors[]` を入力欄のエラーにする。同じ項目に複数あれば最初の 1 件。
 * `errors` が空・未知の項目だけのときは、項目に紐づかないエラー(`form`)として要約だけに出す
 * (リクエスト全体が 1 MiB を超えると `details` なしの 400 になる。B 7.2)。
 */
export function mapServerErrors(entries: readonly FieldErrorEntry[]): RequestFormErrors {
  const errors: RequestFormErrors = {}
  for (const { field, reason } of entries) {
    if (isRequestField(field) && errors[field] === undefined) {
      errors[field] = messageFor(field, reason)
    }
  }
  return Object.keys(errors).length > 0 ? errors : { form: REQUEST_ERROR_MESSAGES.wholeRequest }
}

/**
 * サーバーの 400 の項目エラーのうち、送信時から変わっていない項目のものだけを残す(項目に紐づかない `form` は常に残す)。
 * 実行中も入力欄は変更できる(送信済みの内容は変わらない)ので、変更前の入力に対するエラーを、書き換えた欄に出さない。
 * 本文のエラーは、メソッドか本文のどちらかが変わっていたら捨てる(HEAD+本文の `exclusive` は、メソッドを直せば解消するため。
 * 入力を直したときに本文のエラーを消す規則と同じ)。
 */
export function keepUnchangedFieldErrors(
  errors: RequestFormErrors,
  sent: RequestFormValues,
  current: RequestFormValues,
): RequestFormErrors {
  const isMethodUnchanged = current.method === sent.method
  const isUnchanged: Record<RequestFieldKey, boolean> = {
    method: isMethodUnchanged,
    path: current.path === sent.path,
    body: isMethodUnchanged && current.body === sent.body,
  }
  const kept: RequestFormErrors = {}
  if (errors.form !== undefined) kept.form = errors.form
  for (const field of Object.keys(isUnchanged) as RequestFieldKey[]) {
    const message = errors[field]
    if (message !== undefined && isUnchanged[field]) kept[field] = message
  }
  return kept
}

/** エラー要約の 1 件。`field` は項目に紐づかないエラー(`form`)のとき null。`message` は項目のときラベルつき(「パス: …」)。 */
export type RequestErrorSummaryItem = { field: RequestFieldKey | null; message: string }

/** 要約の並び: フォームの並び(メソッド → パス → 本文)。項目に紐づかないエラーは最後。 */
export function toSummaryItems(errors: RequestFormErrors): RequestErrorSummaryItem[] {
  const items: RequestErrorSummaryItem[] = []
  for (const field of Object.keys(REQUEST_FIELD_LABELS) as RequestFieldKey[]) {
    const message = errors[field]
    if (message !== undefined) {
      items.push({ field, message: `${REQUEST_FIELD_LABELS[field]}: ${message}` })
    }
  }
  if (errors.form !== undefined) items.push({ field: null, message: errors.form })
  return items
}
