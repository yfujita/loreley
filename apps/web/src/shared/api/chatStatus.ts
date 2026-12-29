// CEP-02 `GET /api/chat/v1/status`(Chat が有効か、質問と文書の送り先)。Chat View と Search View の導線が使う
// (アプリどうしは import できないので shared/ に置く。CFE 4.3)。
import { leaveOnAuthError } from '@/shared/api/authRedirect'
import { createFetchWithTimeout } from '@/shared/api/fetchWithTimeout'
import { normalizeFetchError } from '@/shared/api/normalizeFetchError'
import { findShapeProblem, ResponseShapeError } from '@/shared/api/responseShape'

export type ChatDestination = { llmHost: string; llmModel: string }

export type ChatStatus = { enabled: false } | ({ enabled: true } & ChatDestination)

const STATUS_PATH = '/api/chat/v1/status'
// 画面はこの応答が来るまで入力を受け付けないので、長くは待たせない。chat は何にも接続せずに答える。
const STATUS_TIMEOUT_MS = 10_000

const fetchWithStatusTimeout = createFetchWithTimeout(() => STATUS_TIMEOUT_MS)

/** エラーの本文。JSON でなければ(Nginx の HTML)null。 */
async function readJson(response: Response): Promise<unknown> {
  try {
    return await response.json()
  } catch {
    return null
  }
}

/** 通信の失敗・200 以外・形の違いは例外にする。認証の失敗は、ログイン画面などへ移る。 */
export async function fetchChatStatus(): Promise<ChatStatus> {
  // `Request` は、基底 URL のない環境(テスト)では相対パスを受け付けないので、絶対 URL にする。
  const response = await fetchWithStatusTimeout(new URL(STATUS_PATH, window.location.origin))
  if (!response.ok) {
    await leaveOnAuthError(normalizeFetchError(await readJson(response), response))
    throw new Error(`unexpected status: ${response.status}`)
  }

  const body: unknown = await response.json()
  const problem = findShapeProblem({ fields: { enabled: 'boolean' } }, body)
  if (problem !== null) throw new ResponseShapeError(problem)

  const { enabled, llm_host, llm_model } = body as Record<string, unknown>
  if (enabled !== true) return { enabled: false }
  if (typeof llm_host !== 'string' || typeof llm_model !== 'string') {
    throw new ResponseShapeError('送り先がありません')
  }
  return { enabled: true, llmHost: llm_host, llmModel: llm_model }
}
