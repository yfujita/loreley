// SEP-02 の取得の状態を、本文プレビューが表示する形にまとめる(UI 6.4・6.5、SFE 5.8)。
import type { DocumentContentResponse } from '@/search/api'
import { describeSearchError, type SearchErrorView } from '@/search/lib/errorView'

/** 読み込んだ範囲(先頭から順)。 */
export type PreviewPages = readonly [DocumentContentResponse, ...DocumentContentResponse[]]

export type PreviewState =
  /** 表示できる本文がまだない */
  | { status: 'loading' }
  /** 最初の読み込みの失敗 */
  | { status: 'error'; error: SearchErrorView; isRetrying: boolean }
  | {
      status: 'ready'
      pages: PreviewPages
      /** 続きの失敗。失敗していなければ null */
      moreError: SearchErrorView | null
      /** 続きを取得している(失敗の後の再試行を含む) */
      isLoadingMore: boolean
    }

export function toPreviewState({
  pages,
  error,
  retryingError,
  isFetchNextPageError,
  isFetchingNextPage,
}: {
  /** 1 件も取得できていないときは undefined */
  pages: readonly DocumentContentResponse[] | undefined
  /** 失敗していないときは null */
  error: unknown
  /** 最初の読み込みの再試行の取得中だけ、直前の失敗。それ以外は null */
  retryingError: unknown
  isFetchNextPageError: boolean
  isFetchingNextPage: boolean
}): PreviewState {
  // 続きの失敗でも `error` が入る(`isError` になる)。読み込んだ本文を消さないように、全体の失敗より先に判定する。
  const [first, ...rest] = pages ?? []
  if (first !== undefined) {
    return {
      status: 'ready',
      pages: [first, ...rest],
      moreError: isFetchNextPageError ? describeSearchError(error, 'document') : null,
      isLoadingMore: isFetchingNextPage,
    }
  }

  // 再試行の取得中は `error` が消えるので、直前の失敗を先に見る。
  const shownError = retryingError ?? error
  if (shownError === null) return { status: 'loading' }
  return {
    status: 'error',
    error: describeSearchError(shownError, 'document'),
    isRetrying: retryingError !== null,
  }
}
