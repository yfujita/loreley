import { describe, expect, it } from 'vitest'

import type { ApiError } from '@/shared/api/apiError'

import { searchResults } from '../../../tests/support/search/fixtures/searchResults'
import { hasResultArea, shownResponse, toResultState, type ResultState } from './resultState'

const IDLE_QUERY = {
  isSearchTarget: true,
  response: undefined,
  error: null,
  retryingError: null,
  isFetching: false,
}
const unavailable = {
  kind: 'api',
  status: 503,
  code: 'unavailable',
  retryable: true,
  outcomeUnknown: false,
} satisfies ApiError

describe('toResultState', () => {
  it('検索の対象がなければ、前の応答やエラーがあっても何も出さない', () => {
    const state = toResultState({
      ...IDLE_QUERY,
      isSearchTarget: false,
      response: searchResults.mixed(),
      error: unavailable,
    })

    expect(state).toEqual({ status: 'none' })
  })

  it('応答もエラーもなければ読み込み中', () => {
    expect(toResultState({ ...IDLE_QUERY, isFetching: true })).toEqual({ status: 'loading' })
  })

  it.each([false, true])('応答があれば結果(取得中=%s を持つ)', (isFetching) => {
    const response = searchResults.mixed()

    expect(toResultState({ ...IDLE_QUERY, response, isFetching })).toEqual({
      status: 'ready',
      response,
      isRefetching: isFetching,
    })
  })

  it('範囲外のページの応答は、置き換えるまで読み込み中', () => {
    const response = searchResults.page(40, 25)

    expect(toResultState({ ...IDLE_QUERY, response })).toEqual({ status: 'loading' })
  })

  it('0 件の応答は、範囲外ではなく結果', () => {
    const response = searchResults.noMatches()

    expect(toResultState({ ...IDLE_QUERY, response }).status).toBe('ready')
  })

  it('失敗は、読み込み済みの応答があってもエラーを出す', () => {
    const state = toResultState({
      ...IDLE_QUERY,
      response: searchResults.mixed(),
      error: unavailable,
    })

    expect(state).toMatchObject({
      status: 'error',
      error: { kind: 'unavailable' },
      isRetrying: false,
    })
  })

  it('再試行の取得中は、直前の失敗を出したまま isRetrying', () => {
    const state = toResultState({ ...IDLE_QUERY, retryingError: unavailable, isFetching: true })

    expect(state).toMatchObject({ status: 'error', isRetrying: true })
  })

  it('400 の q は、入力欄のエラーにする', () => {
    const error = {
      kind: 'api',
      status: 400,
      code: 'invalid_request',
      retryable: false,
      outcomeUnknown: false,
      details: { errors: [{ field: 'q' }] },
    } satisfies ApiError

    expect(toResultState({ ...IDLE_QUERY, error })).toEqual({ status: 'keyword_rejected' })
  })
})

const response = searchResults.mixed()
const STATES: { state: ResultState; hasArea: boolean }[] = [
  { state: { status: 'none' }, hasArea: false },
  { state: { status: 'keyword_rejected' }, hasArea: false },
  { state: { status: 'loading' }, hasArea: true },
  {
    state: {
      status: 'error',
      error: { kind: 'unavailable', isRetryable: true, note: null },
      isRetrying: false,
    },
    hasArea: true,
  },
  { state: { status: 'ready', response, isRefetching: false }, hasArea: true },
]

describe('hasResultArea', () => {
  it.each(STATES)('$state.status なら $hasArea', ({ state, hasArea }) => {
    expect(hasResultArea(state)).toBe(hasArea)
  })
})

describe('shownResponse', () => {
  it.each(STATES)('$state.status は、結果のときだけ応答を返す', ({ state }) => {
    expect(shownResponse(state)).toBe(state.status === 'ready' ? response : null)
  })
})
