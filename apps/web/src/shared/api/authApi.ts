// Auth API(`/api/auth/v1`。認証の設計 6 章)を呼ぶ共通部分。OpenAPI がないので、型と呼び出しは手書き。
import type { ApiError } from '@/shared/api/apiError'
import { leaveOnAuthError } from '@/shared/api/authRedirect'
import { createFetchWithTimeout } from '@/shared/api/fetchWithTimeout'
import { normalizeFetchError } from '@/shared/api/normalizeFetchError'
import {
  findShapeProblem,
  ResponseShapeError,
  type ResponseShape,
} from '@/shared/api/responseShape'

const AUTH_API_PREFIX = '/api/auth/v1'
// Admin・Search の読み取りと同じ値。パスワードの照合(Argon2id)を含んでも十分に長い。
const AUTH_TIMEOUT_MS = 45_000

const fetchWithAuthTimeout = createFetchWithTimeout(() => AUTH_TIMEOUT_MS)

/** `retryAfterSecs` は、429 の `Retry-After`。 */
export type AuthApiError = ApiError & { retryAfterSecs?: number }

export type AuthApiRequest = {
  method: 'GET' | 'POST' | 'PUT' | 'DELETE'
  path: `/${string}`
  body?: unknown
  /** 2xx の本文の形。本文を返さない EP(204)では省略する */
  shape?: ResponseShape
  /** 401 でもログイン画面へ移らない(ログイン画面自身の `me`) */
  staysOnUnauthenticated?: boolean
}

function withRetryAfter(error: ApiError, response: Response | undefined): AuthApiError {
  const retryAfterSecs = Number(response?.headers.get('retry-after'))
  if (!Number.isInteger(retryAfterSecs) || retryAfterSecs <= 0) return error
  return { ...error, retryAfterSecs }
}

/** 2xx の本文を返す。失敗は `AuthApiError` を投げる。 */
export async function requestAuthApi({
  method,
  path,
  body,
  shape,
  staysOnUnauthenticated = false,
}: AuthApiRequest): Promise<unknown> {
  let response: Response | undefined
  try {
    // `Request` は、基底 URL のない環境(テスト)では相対パスを受け付けないので、絶対 URL にする。
    const url = new URL(`${AUTH_API_PREFIX}${path}`, window.location.origin)
    response = await fetchWithAuthTimeout(url, {
      method,
      ...(body !== undefined && {
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify(body),
      }),
    })
    // エラーの本文は、そのまま分類に渡す。
    if (!response.ok) throw await response.json()
    if (shape === undefined) return undefined

    const data: unknown = await response.json()
    const problem = findShapeProblem(shape, data)
    if (problem !== null) throw new ResponseShapeError(problem)
    return data
  } catch (error) {
    const apiError = normalizeFetchError(error, response) as ApiError
    const failure = withRetryAfter(apiError, response)
    if (staysOnUnauthenticated && response?.status === 401) throw failure
    throw await leaveOnAuthError(failure)
  }
}
