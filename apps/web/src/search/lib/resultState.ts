// SEP-01 の取得の状態を、結果の領域が表示する形にまとめる(UI 5.8・5.9、SFE 5.7)。
import type { DocumentSearchResponse } from '@/search/api'
import { describeSearchError, type SearchErrorView } from '@/search/lib/errorView'

export type ResultState =
  /** 検索の対象がない(未入力・長すぎるキーワード)。結果の領域には何も出さない */
  | { status: 'none' }
  /** API がキーワードを長すぎると断った(400 `q`)。入力欄にエラーを出し、結果の領域には何も出さない */
  | { status: 'keyword_rejected' }
  /** 表示できる結果がまだない */
  | { status: 'loading' }
  | { status: 'error'; error: SearchErrorView; isRetrying: boolean }
  /** `isRefetching`: 前の結果(同じ条件の別のページを含む)を残したまま、取得している */
  | { status: 'ready'; response: DocumentSearchResponse; isRefetching: boolean }

/** 結果の領域(件数行の見出し・状態ブロックか一覧)を出す。 */
export function hasResultArea(state: ResultState): boolean {
  return state.status !== 'none' && state.status !== 'keyword_rejected'
}

/** 表示している応答。結果を出していなければ null。 */
export function shownResponse(state: ResultState): DocumentSearchResponse | null {
  return state.status === 'ready' ? state.response : null
}

export function toResultState({
  isSearchTarget,
  response,
  error,
  retryingError,
  isFetching,
}: {
  isSearchTarget: boolean
  /** 取得できていないときは undefined */
  response: DocumentSearchResponse | undefined
  /** 失敗していないときは null */
  error: unknown
  /** 再試行の取得中だけ、直前の失敗。それ以外は null */
  retryingError: unknown
  isFetching: boolean
}): ResultState {
  if (!isSearchTarget) return { status: 'none' }

  // 再試行の取得中は `error` が消えるので、直前の失敗を先に見る。
  const shownError = retryingError ?? error
  if (shownError !== null) {
    const view = describeSearchError(shownError, 'search')
    if (view.kind === 'keyword_too_long') return { status: 'keyword_rejected' }
    return { status: 'error', error: view, isRetrying: isFetching }
  }

  if (response === undefined) return { status: 'loading' }
  // 範囲外のページの応答は、最後のページに置き換えるまでの途中なので、結果として出さない。
  const isOutOfRange = response.total > 0 && response.offset >= response.total
  if (isOutOfRange) return { status: 'loading' }
  return { status: 'ready', response, isRefetching: isFetching }
}
