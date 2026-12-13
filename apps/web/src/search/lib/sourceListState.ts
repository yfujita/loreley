// SEP-03 の取得の状態を、データソースの絞り込みが表示する形にまとめる(UI 5.4)。
import type { SearchSourceItem } from '@/search/api'
import { describeSearchError, type SearchErrorView } from '@/search/lib/errorView'

export type SourceListState =
  | { status: 'loading' }
  | { status: 'ready'; sources: readonly SearchSourceItem[] }
  | { status: 'error'; error: SearchErrorView; isRetrying: boolean }

export function toSourceListState({
  sources,
  error,
  retryingError,
}: {
  /** 取得できていないときは undefined */
  sources: readonly SearchSourceItem[] | undefined
  /** 失敗していないときは null */
  error: unknown
  /** 再試行の取得中だけ、直前の失敗。それ以外は null */
  retryingError: unknown
}): SourceListState {
  if (sources !== undefined) return { status: 'ready', sources }
  // 再試行の取得中は `error` が消えるので、直前の失敗を先に見る。
  const shownError = retryingError ?? error
  if (shownError === null) return { status: 'loading' }
  return {
    status: 'error',
    error: describeSearchError(shownError, 'sources'),
    isRetrying: retryingError !== null,
  }
}

/** データソースが 1 件も登録されていない(取得に成功して 0 件)。 */
export function hasNoSources(state: SourceListState): boolean {
  return state.status === 'ready' && state.sources.length === 0
}
