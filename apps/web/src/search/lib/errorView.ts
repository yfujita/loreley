// Query の `error` を、画面が表示する種類に写す(SFE 6 章)。文言は画面の部品が持つ(正は UI 5.4・5.9・6.5)。
import { isApiError, type ApiError, type ApiErrorDetails } from '@/shared/api/apiError'

/** 失敗した取得。`search` は SEP-01、`document` は SEP-02、`sources` は SEP-03。 */
export type SearchEndpoint = 'search' | 'document' | 'sources'

export type SearchErrorKind =
  /** 503 `unavailable` */
  | 'unavailable'
  /** 503 `setup_incomplete`(初期設定が終わっていない)。再試行できる */
  | 'setup_incomplete'
  /** 403 `origin_not_allowed`(案内された URL 以外で開いた) */
  | 'origin_not_allowed'
  /** 予期しないエラー(5xx・4xx でない非 JSON・形の違う応答・空の本文)。再試行できる */
  | 'unexpected_failure'
  /** 予期しないエラー(4xx)。同じ要求の再送で直らない */
  | 'unexpected_rejection'
  /** SEP-01 の 400 `q`。結果の領域ではなく入力欄に出す */
  | 'keyword_too_long'
  /** SEP-01 の 400 `source_ids` */
  | 'invalid_sources'
  /** SEP-01 の 414 */
  | 'query_too_long'
  /** SEP-02 の 404 `document_not_found` */
  | 'document_not_found'
  /** 非 JSON の 502・503(サーバーに接続できません) */
  | 'gateway_unreachable'
  /** 非 JSON の 504 と、クライアントのタイムアウト(サーバーの応答がありません) */
  | 'no_response'
  /** 通信できない */
  | 'network'

export type SearchErrorView = {
  kind: SearchErrorKind
  isRetryable: boolean
  /** 補助文字「HTTP {状態}({code})」。出さないときは null */
  note: string | null
}

const RETRYABLE_KINDS: ReadonlySet<SearchErrorKind> = new Set([
  'unavailable',
  'setup_incomplete',
  'unexpected_failure',
  'gateway_unreachable',
  'no_response',
  'network',
])

const SOURCE_IDS_FIELD = /^source_ids(\[\d+\])?$/

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function readViolatedFields(details: ApiErrorDetails | undefined): string[] {
  const errors = details?.errors
  if (!Array.isArray(errors)) return []
  return errors.flatMap((item: unknown) =>
    isRecord(item) && typeof item.field === 'string' ? [item.field] : [],
  )
}

function isClientErrorStatus(status: number): boolean {
  return status >= 400 && status < 500
}

function kindOfApiError(
  error: Extract<ApiError, { kind: 'api' }>,
  endpoint: SearchEndpoint,
): SearchErrorKind {
  const { status, code } = error
  if (status === 503 && code === 'unavailable') return 'unavailable'
  if (status === 503 && code === 'setup_incomplete') return 'setup_incomplete'
  if (status === 403 && code === 'origin_not_allowed') return 'origin_not_allowed'
  if (!isClientErrorStatus(status)) return 'unexpected_failure'
  if (endpoint === 'search' && status === 400 && code === 'invalid_request') {
    const fields = readViolatedFields(error.details)
    if (fields.includes('q')) return 'keyword_too_long'
    if (fields.some((field) => SOURCE_IDS_FIELD.test(field))) return 'invalid_sources'
  }
  if (endpoint === 'document' && status === 404 && code === 'document_not_found') {
    return 'document_not_found'
  }
  return 'unexpected_rejection'
}

function kindOfInvalidResponse(
  status: number | undefined,
  endpoint: SearchEndpoint,
): SearchErrorKind {
  if (status === undefined) return 'unexpected_failure'
  if (status === 414 && endpoint === 'search') return 'query_too_long'
  if (status === 502 || status === 503) return 'gateway_unreachable'
  if (status === 504) return 'no_response'
  return isClientErrorStatus(status) ? 'unexpected_rejection' : 'unexpected_failure'
}

function kindOf(error: ApiError, endpoint: SearchEndpoint): SearchErrorKind {
  switch (error.kind) {
    case 'api':
      return kindOfApiError(error, endpoint)
    case 'invalid_response':
      return kindOfInvalidResponse(error.status, endpoint)
    case 'timeout':
      return 'no_response'
    case 'network':
      return 'network'
  }
}

function noteOf(error: ApiError): string | null {
  if (error.kind === 'api') return `HTTP ${error.status}(${error.code})`
  if (error.kind === 'invalid_response' && error.status !== undefined) return `HTTP ${error.status}`
  return null
}

/** `error` が ApiError でなければ、status のない `invalid_response` として扱う(生成型の `ErrorResponse` を信用しない)。 */
export function describeSearchError(error: unknown, endpoint: SearchEndpoint): SearchErrorView {
  const apiError: ApiError = isApiError(error) ? error : { kind: 'invalid_response' }
  const kind = kindOf(apiError, endpoint)
  return { kind, isRetryable: RETRYABLE_KINDS.has(kind), note: noteOf(apiError) }
}
