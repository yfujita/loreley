// error interceptor に登録する正規化関数(E 5.3・F 3.3。FARC-P-44)。
//
// Admin 固有の拒否(パス値の検証)を先に判定し、残りは API 共通の正規化(shared/api/normalizeFetchError.ts。SFE 12.1)に任せる。
import type { ApiError } from '@/shared/api/apiError'
import { hasErrorName, normalizeFetchError } from '@/shared/api/normalizeFetchError'

import { InvalidPathParamError } from '@/admin/api/pathParams'

// パス値の検証の拒否は、画面からは「ID の形式違反の 400 `invalid_request`」と同じに見せる。
// 読み取りでは「見つかりません」(E 6.2)、書き込みでは `details` がない `invalid_request` として想定外(E 6.3)。
const REJECTED_PATH_PARAM: ApiError = {
  kind: 'api',
  status: 400,
  code: 'invalid_request',
  retryable: false,
  outcomeUnknown: false,
}

/**
 * interceptor が受け取った値を ApiError にする。
 * 応答があるときだけ HTTP ステータスが取れる(`response`)。AbortError だけは変換せず、そのまま通す(normalizeFetchError)。
 */
export function toApiError(error: unknown, response?: Response): unknown {
  if (error instanceof InvalidPathParamError) return REJECTED_PATH_PARAM
  // パス値に孤児サロゲートがあると、生成 SDK の `encodeURIComponent` が URL の組み立て(request interceptor より前)で
  // `URIError` を投げる。送信前に失敗した不正なパス値なので、検証の拒否と同じに扱う(通信断にしない)。
  if (hasErrorName(error, 'URIError')) return REJECTED_PATH_PARAM
  return normalizeFetchError(error, response)
}
