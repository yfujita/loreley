// データソースの絞り込み(CF 3.5)の、画面の表示に必要な判定と文。
import { isApiError } from '@/shared/api/apiError'
import type { SourceListFailure, SourceOption } from '@/shared/lib/sourceFilter'

/** 一覧の取得の失敗。再試行で直らないのは HTTP 4xx だけ(Search View の一覧と同じ)。 */
export function toSourceListFailure(error: unknown): SourceListFailure {
  if (!isApiError(error) || !('status' in error) || error.status === undefined) {
    return { isRetryable: true, note: null }
  }
  const code = error.kind === 'api' ? `(${error.code})` : ''
  return {
    isRetryable: error.status < 400 || error.status >= 500,
    note: `HTTP ${error.status}${code}`,
  }
}

export function findUnlistedIds(
  selectedIds: readonly string[],
  sources: readonly SourceOption[],
): string[] {
  const listedIds = new Set(sources.map((source) => source.source_id))
  return selectedIds.filter((sourceId) => !listedIds.has(sourceId))
}

/** 質問の対象を知らせる文(読み上げと、入力欄の説明)。 */
export function describeScope(selectedIds: readonly string[]): string {
  return selectedIds.length === 0
    ? 'すべてのデータソースが対象です'
    : `対象のデータソースは ${selectedIds.length} 件です`
}
