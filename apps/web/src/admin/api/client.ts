// API クライアントの設定(E 5.3・F 3.3。FARC-P-7・44)。
//
// 生成された fetch クライアント(`generated/client.gen.ts` の `client`)を 1 つだけ使い、薄い設定関数 1 つで設定する。
// `baseUrl` は設定しない(生成物が spec の `servers[0].url` から `/api/admin/v1` を持つ。同一オリジンで、認証・CORS の設定は不要)。
// 自動再送・通知はしない(再試行は Query だけ。通知は画面が決める)。
// HTTP の汎用処理(タイムアウト付き fetch・本文の検査・形の検査の関数・エラーの正規化)は shared/api にある(SFE 12.1)。
import { client } from './generated/client.gen'

import { leaveOnAuthError } from '@/shared/api/authRedirect'
import { createFetchWithTimeout } from '@/shared/api/fetchWithTimeout'
import { findShapeProblem, ResponseShapeError } from '@/shared/api/responseShape'
import { validateResponseBody } from '@/shared/api/validateResponseBody'

import { toApiError } from '@/admin/api/errors/toApiError'
import { assertValidPathParams } from '@/admin/api/pathParams'
import { RESPONSE_SHAPES } from '@/admin/api/responseShapes'

/** 読み取り(GET)のタイムアウト。通常の最大(実測 約 0.9 秒)の約 50 倍。OpenSearch が応答しないとき(実測)は `api` が 10 秒で 503 を返す(E 5.3)。 */
export const READ_TIMEOUT_MS = 45_000
/** 書き込みのタイムアウト。`api` が Crawler を待って返す 504(約 63 秒)より後、Nginx の `proxy_read_timeout`(90 秒以上)以内(E 5.3)。 */
export const WRITE_TIMEOUT_MS = 90_000

function timeoutFor(method: string): number {
  return method === 'GET' || method === 'HEAD' ? READ_TIMEOUT_MS : WRITE_TIMEOUT_MS
}

/** Admin API 用のタイムアウト付き fetch(読み取り 45 秒・書き込み 90 秒。E 5.3)。 */
export const fetchWithTimeout = createFetchWithTimeout(timeoutFor)

/**
 * 生成クライアントの response interceptor。2xx の応答を、成功として返す前に検査する。
 * 生成クライアントでは、204 の判定(本文を読まず・`responseValidator` も通さず `{}` を返す分岐)より前に走る。
 *
 * - 204・205: Admin API は返さない(OpenAPI に 204 がない)。成功として `{}` を返すと、結果不明のまま成功通知を出しうるため、
 *   `invalid_response`(status 204・205)にする
 * - EP の最小限の形(responseShapes.ts)を満たさない本文: `invalid_response`(status 2xx)
 * - 表にない EP・本文がパースできない応答は、ここでは通す(後者は生成クライアントが SyntaxError にする)
 *
 * 投げた例外は error interceptor(toApiError)が、応答の status つきの `invalid_response` にする。
 */
export async function validateSuccessResponse(
  response: Response,
  request: Request,
  options: { url?: string },
): Promise<Response> {
  if (!response.ok) return response
  // 205 は SDK の空本文の検査(validateResponseBody)でも拒否されるが、204 と同じ扱いにそろえる明示的な防御として残す。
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
 * クライアントを設定する。`main.ts` が 1 回呼ぶ(単体テストの setup も同じ関数を呼ぶ)。
 * 冪等: 設定済みなら何もしない(interceptor が二重に登録されない)。設定済みかは error interceptor の登録で判定する。
 */
export function configureApiClient(): void {
  if (client.interceptors.error.exists(toApiError)) return

  // `parseAs: 'auto'`(生成の既定)は Content-Type で本文の読み方を決めるため、2xx で `text/html` の本文(誤配信の HTML)は
  // 失敗にならず、文字列のまま `data` に載る(FARC-U-22 の確認で判明)。JSON に固定して、JSON でない 2xx を
  // SyntaxError → error interceptor → `invalid_response`(E 5.3 の表)にする。
  client.setConfig({
    fetch: fetchWithTimeout,
    parseAs: 'json',
    responseValidator: validateResponseBody,
  })
  // 最終防衛(E 5.3): パス値が不正なら送信せずに例外にする。例外は error interceptor を通って合成の 400 になる。
  client.interceptors.request.use((request, options) => {
    assertValidPathParams(options.path)
    return request
  })
  client.interceptors.response.use(validateSuccessResponse)
  client.interceptors.error.use(toApiError)
  // ApiError にした後で判定する(登録の順に呼ばれる)。
  client.interceptors.error.use(leaveOnAuthError)
}
