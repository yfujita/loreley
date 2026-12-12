// 生成クライアントの error interceptor が受け取った値を ApiError にする、API 共通の正規化(E 5.3・SFE 12.1。FARC-P-44)。
//
// 生成された `{Op}Errors` の型はすべて `ErrorResponse` だが、実行時に投げられる値は型と食い違う
// (JSON のエラーはパース済みオブジェクト、Nginx の HTML は string、通信断は TypeError ほか)。
// ここで ApiError に揃える。interceptor が返した値が、そのまま投げられる(生成クライアントの実装)。
// API 固有の拒否(Admin のパス値の検証など)は、各 API の interceptor がこの関数より先に判定する。
import { readErrorBody, type ApiError } from '@/shared/api/apiError'

/** 値が `name` という名前を持つか。realm をまたいでも判定できるよう、`instanceof` ではなく名前で見る。 */
export function hasErrorName(value: unknown, name: string): boolean {
  return typeof value === 'object' && value !== null && 'name' in value && value.name === name
}

/** 利用者側の中断(Query の破棄・キャンセル)。結果は使われないので ApiError にしない。 */
export function isAbortError(value: unknown): boolean {
  return hasErrorName(value, 'AbortError')
}

/** クライアントのタイムアウト(fetchWithTimeout が投げる)。 */
export function isTimeoutError(value: unknown): boolean {
  return hasErrorName(value, 'TimeoutError')
}

/**
 * interceptor が受け取った値を ApiError にする。
 * 応答があるときだけ HTTP ステータスが取れる(`response`)。AbortError だけは変換せず、そのまま通す。
 */
export function normalizeFetchError(error: unknown, response?: Response): unknown {
  if (isAbortError(error)) return error
  if (isTimeoutError(error)) return { kind: 'timeout' } satisfies ApiError
  // TypeError は fetch の失敗(接続できない・切断)。
  if (hasErrorName(error, 'TypeError')) return { kind: 'network' } satisfies ApiError

  const status = response?.status
  const body = readErrorBody(error)
  if (body !== null && status !== undefined) {
    return {
      kind: 'api',
      status,
      code: body.code,
      retryable: body.retryable,
      ...(body.details !== undefined && { details: body.details }),
      outcomeUnknown: body.details?.outcome_unknown === true,
    } satisfies ApiError
  }

  // error.code を持たない JSON、Nginx の HTML・空の本文(string)、2xx で JSON でない本文(SyntaxError)、想定外の値。
  return {
    kind: 'invalid_response',
    ...(status !== undefined && { status }),
  } satisfies ApiError
}
