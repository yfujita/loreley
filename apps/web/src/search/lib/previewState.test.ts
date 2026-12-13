import { describe, expect, it } from 'vitest'

import { documentContent } from '../../../tests/support/search/fixtures/documentContent'
import { toPreviewState } from './previewState'

const UNAVAILABLE = {
  kind: 'api',
  status: 503,
  code: 'unavailable',
  message: 'x',
  retryable: true,
  outcomeUnknown: false,
} as const

const idle = {
  pages: undefined,
  error: null,
  retryingError: null,
  isFetchNextPageError: false,
  isFetchingNextPage: false,
}

describe('toPreviewState', () => {
  it('本文も失敗もないときは loading', () => {
    expect(toPreviewState(idle)).toEqual({ status: 'loading' })
  })

  it('最初の読み込みの失敗は error', () => {
    expect(toPreviewState({ ...idle, error: UNAVAILABLE })).toMatchObject({
      status: 'error',
      isRetrying: false,
      error: { kind: 'unavailable', note: 'HTTP 503(unavailable)' },
    })
  })

  it('最初の読み込みの再試行中は、直前の失敗のまま isRetrying にする', () => {
    expect(toPreviewState({ ...idle, retryingError: UNAVAILABLE })).toMatchObject({
      status: 'error',
      isRetrying: true,
    })
  })

  it('続きの失敗は、読み込んだ本文を残して moreError にする(全体の失敗にしない)', () => {
    const state = toPreviewState({
      ...idle,
      pages: [documentContent.firstPage()],
      error: UNAVAILABLE,
      isFetchNextPageError: true,
    })

    expect(state).toMatchObject({
      status: 'ready',
      pages: [documentContent.firstPage()],
      moreError: { kind: 'unavailable' },
      isLoadingMore: false,
    })
  })

  it('読み込んだ本文があれば、続きの取得中は isLoadingMore にする', () => {
    const state = toPreviewState({
      ...idle,
      pages: [documentContent.firstPage()],
      isFetchingNextPage: true,
    })

    expect(state).toMatchObject({ status: 'ready', moreError: null, isLoadingMore: true })
  })
})
