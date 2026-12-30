// Search API のクライアントの設定(SFE 5.3)。Admin の admin/api/client.ts と同じ作りで、違いは次のとおり。
//
// - タイムアウトは 45 秒だけ(Search API は読み取り(GET)だけ)
// - request interceptor は置かない(Admin のパス値の検証に当たるものはない。値は SEP-01 の応答のものをそのまま使う)
// - error interceptor は共通の正規化(shared/api/normalizeFetchError.ts)をそのまま使う
//
// `baseUrl` は設定しない(生成物が spec の `servers[0].url` から `/api/search/v1` を持つ)。
// 自動再送・通知はしない(再試行は Query だけ。SFE 5.4)。
import { client } from './generated/client.gen'

import { leaveOnAuthError } from '@/shared/api/authRedirect'
import { createFetchWithTimeout } from '@/shared/api/fetchWithTimeout'
import { normalizeFetchError } from '@/shared/api/normalizeFetchError'
import { findShapeProblem, ResponseShapeError } from '@/shared/api/responseShape'
import { holdBackOtherUsersResponse } from '@/shared/api/tabUser'
import { validateResponseBody } from '@/shared/api/validateResponseBody'

import { RESPONSE_SHAPES } from '@/search/api/responseShapes'

/**
 * SEP-01〜03 のタイムアウト。OpenSearch が応答しないときは `api` が約 10 秒で 503 を返す。
 * Admin の読み取りと同じ値(SFE 5.3)。SEP-03 の最悪(約 90 秒)は超えうるが、絞り込みだけが使えなくなるので許容する。
 */
const TIMEOUT_MS = 45_000

/** Search API 用のタイムアウト付き fetch(SFE 5.3)。 */
export const fetchWithTimeout = createFetchWithTimeout(() => TIMEOUT_MS)

/**
 * 生成クライアントの response interceptor。2xx の応答を、成功として返す前に検査する。
 * 生成クライアントでは、204 の判定(本文を読まず・`responseValidator` も通さず `{}` を返す分岐)より前に走る。
 *
 * - 204・205: Search API は返さない(OpenAPI に 204 がない)。`{}` を成功として返すと画面の描画が壊れるので、
 *   `invalid_response`(status 204・205)にする
 * - SEP の最小限の形(responseShapes.ts)を満たさない本文: `invalid_response`(status 2xx)
 * - 表にない URL・本文がパースできない応答は、ここでは通す(後者は生成クライアントが SyntaxError にする)
 *
 * 投げた例外は error interceptor(toSearchApiError)が、応答の status つきの `invalid_response` にする。
 */
export async function validateSuccessResponse(
  response: Response,
  request: Request,
  options: { url?: string },
): Promise<Response> {
  if (!response.ok) return response
  if (response.status === 204 || response.status === 205) {
    throw new ResponseShapeError(`unexpected ${response.status} (no content)`)
  }

  const shape = RESPONSE_SHAPES[`${request.method} ${options.url}`]
  if (shape === undefined) return response

  let data: unknown
  try {
    data = JSON.parse(await response.clone().text())
  } catch {
    return response
  }
  const problem = findShapeProblem(shape, data)
  if (problem !== null) throw new ResponseShapeError(problem)
  return response
}

/**
 * error interceptor。共通の正規化をそのまま使う(AbortError だけは変換せずに通す)。
 * 別の関数にしているのは、登録の有無(冪等の判定)を Search のクライアントの関数で確かめるため。
 */
export function toSearchApiError(error: unknown, response?: Response): unknown {
  return normalizeFetchError(error, response)
}

/**
 * クライアントを設定する。`search/main.ts` が 1 回呼ぶ(単体テストの setup も同じ関数を呼ぶ)。
 * 冪等: 設定済みなら何もしない(interceptor が二重に登録されない)。設定済みかは error interceptor の登録で判定する。
 */
export function configureSearchApiClient(): void {
  if (client.interceptors.error.exists(toSearchApiError)) return

  // `parseAs: 'auto'`(生成の既定)は Content-Type で本文の読み方を決めるため、2xx の `text/html`(誤配信の HTML)が
  // 文字列のまま `data` に載る。JSON に固定して、JSON でない 2xx を SyntaxError → `invalid_response` にする。
  client.setConfig({
    fetch: fetchWithTimeout,
    parseAs: 'json',
    responseValidator: validateResponseBody,
  })
  // 利用者の照合は、失敗の応答にも掛けるので、本文の検査より前に置く。
  client.interceptors.response.use(holdBackOtherUsersResponse)
  client.interceptors.response.use(validateSuccessResponse)
  client.interceptors.error.use(toSearchApiError)
  // ApiError にした後で判定する(登録の順に呼ばれる)。
  client.interceptors.error.use(leaveOnAuthError)
}
