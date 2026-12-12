// Search の QueryClient(SFE 5.4)。既定値は Admin(E 5.4)と同じで、再試行の判定だけが違う。
import { QueryClient } from '@tanstack/vue-query'

import { isApiError } from '@/search/api'

/** `invalid_response` のうち、Nginx 由来の一時的な失敗(`api` の再起動・停止の直後で回復しうる)。 */
const TRANSIENT_GATEWAY_STATUSES: ReadonlySet<number> = new Set([502, 503, 504])

const MAX_READ_RETRIES = 1
const RETRY_DELAY_MS = 1000

/**
 * 読み取りを再試行するか(1 回だけ)。再試行するのは、通信断と Nginx の 502・503・504 だけ。
 *
 * `api` の JSON のエラーは `retryable` でも再試行しない: 503 `unavailable` は `api` が既に再試行した後で、
 * 主な原因の OpenSearch の 429 はすぐの再送が効きにくく、大きなハイライトの連続送信は 429 を増やしうる。
 * タイムアウトは、45 秒を 2 回待たせないために再試行しない。
 */
export function shouldRetrySearchRead(failureCount: number, error: unknown): boolean {
  if (failureCount >= MAX_READ_RETRIES || !isApiError(error)) return false
  if (error.kind === 'network') return true
  return (
    error.kind === 'invalid_response' &&
    error.status !== undefined &&
    TRANSIENT_GATEWAY_STATUSES.has(error.status)
  )
}

/**
 * Search の QueryClient。Search は読み取りだけなので、mutation の既定値はない。
 * - staleTime 0: マウント時は再取得する
 * - フォーカス・再接続では再取得しない: 利用者の操作なしに結果を入れ替えない
 * - networkMode `'always'`: ブラウザのオンライン判定に関わらず送る。既定だとオフラインの間は要求が止まったままになり、
 *   通信断のエラーを出せない
 */
export function createSearchQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        retry: shouldRetrySearchRead,
        retryDelay: RETRY_DELAY_MS,
        staleTime: 0,
        refetchOnWindowFocus: false,
        refetchOnReconnect: false,
        gcTime: 5 * 60 * 1000,
        networkMode: 'always',
      },
    },
  })
}
