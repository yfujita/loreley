// SEP-03 `GET /api/search/v1/sources`(データソースの一覧。CFE 4.4)。Chat は生成クライアントを持たないので、型は手で書く。
import { leaveOnAuthError } from '@/shared/api/authRedirect'
import { createFetchWithTimeout } from '@/shared/api/fetchWithTimeout'
import { normalizeFetchError } from '@/shared/api/normalizeFetchError'
import {
  findShapeProblem,
  ResponseShapeError,
  type ResponseShape,
} from '@/shared/api/responseShape'
import { holdBackOtherUsersResponse } from '@/shared/api/tabUser'

/** 画面が使う項目だけ。 */
export type SourceItem = {
  source_id: string
  status: string
  description: string | null
  document_count: number
}

const SOURCES_PATH = '/api/search/v1/sources'
// Search View の一覧の取得と同じ期限。
const SOURCES_TIMEOUT_MS = 45_000

const SOURCES_SHAPE: ResponseShape = {
  fields: { items: 'array' },
  elements: {
    items: {
      source_id: 'string',
      status: 'string',
      description: 'string|null',
      document_count: 'number',
    },
  },
}

const fetchWithSourcesTimeout = createFetchWithTimeout(() => SOURCES_TIMEOUT_MS)

/** 失敗は `ApiError` を投げる。 */
export async function fetchSources(): Promise<SourceItem[]> {
  let response: Response | undefined
  try {
    response = await fetchWithSourcesTimeout(new URL(SOURCES_PATH, window.location.origin))
    await holdBackOtherUsersResponse(response)
    const body: unknown = await response.json()
    // エラーの本文は、そのまま分類に渡す。
    if (!response.ok) throw body
    const problem = findShapeProblem(SOURCES_SHAPE, body)
    if (problem !== null) throw new ResponseShapeError(problem)
    return (body as { items: SourceItem[] }).items
  } catch (error) {
    throw await leaveOnAuthError(normalizeFetchError(error, response))
  }
}
