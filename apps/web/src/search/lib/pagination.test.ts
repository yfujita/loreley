import { describe, expect, it } from 'vitest'

import {
  correctOutOfRangePage,
  lastPageOf,
  MAX_PAGE,
  MAX_RESULT_WINDOW,
  PAGE_SIZE,
  pageOffset,
  resultRange,
} from './pagination'

describe('定数と offset', () => {
  it('1 ページ 10 件・先頭 10,000 件・最大 1,000 ページ', () => {
    expect(PAGE_SIZE).toBe(10)
    expect(MAX_RESULT_WINDOW).toBe(10_000)
    expect(MAX_PAGE).toBe(1000)
  })

  it('offset は (page − 1) × 10。最後のページでも offset + limit は上限以内', () => {
    expect(pageOffset(1)).toBe(0)
    expect(pageOffset(3)).toBe(20)
    expect(pageOffset(MAX_PAGE) + PAGE_SIZE).toBe(MAX_RESULT_WINDOW)
  })
})

describe('lastPageOf(最大ページ)', () => {
  it.each([
    [0, 0],
    [1, 1],
    [10, 1],
    [11, 2],
    [9_990, 999],
    [9_991, 1000],
    [10_000, 1000],
    [10_001, 1000],
    [48_213, 1000],
  ])('total=%i は %i ページ', (total, expected) => {
    expect(lastPageOf(total)).toBe(expected)
  })

  it('次ページの有無は、S 3.4 の規則(offset + limit < min(total, 10,000))と一致する', () => {
    const totals = [0, 1, 9, 10, 11, 20, 21, 9_990, 9_991, 10_000, 10_001, 50_000]
    for (const total of totals) {
      for (let page = 1; page <= MAX_PAGE; page += 1) {
        const hasNextByRule = pageOffset(page) + PAGE_SIZE < Math.min(total, MAX_RESULT_WINDOW)
        expect(page < lastPageOf(total), `total=${total} page=${page}`).toBe(hasNextByRule)
      }
    }
  })
})

describe('correctOutOfRangePage(範囲外の補正)', () => {
  it.each([
    [1, 1],
    [2, 11],
    [3, 25],
    [1000, 10_000],
    [1000, 48_213],
  ])('範囲内は置き換えない: page=%i total=%i', (page, total) => {
    expect(correctOutOfRangePage(page, total)).toBeNull()
  })

  it.each([
    [2, 10, 1],
    [3, 20, 2],
    [99, 25, 3],
    [1000, 9_990, 999],
  ])('offset ≥ total は最後のページにして案内する: page=%i total=%i → %i', (page, total, last) => {
    expect(correctOutOfRangePage(page, total)).toEqual({ page: last, isNoticeNeeded: true })
  })

  it('0 件は、2 ページ目以降なら 1 ページ目にする(案内しない)', () => {
    expect(correctOutOfRangePage(1, 0)).toBeNull()
    expect(correctOutOfRangePage(5, 0)).toEqual({ page: 1, isNoticeNeeded: false })
  })
})

describe('resultRange', () => {
  it.each([
    [
      { offset: 0, limit: 10, total: 128 },
      { first: 1, last: 10 },
    ],
    [
      { offset: 120, limit: 10, total: 128 },
      { first: 121, last: 128 },
    ],
    [
      { offset: 0, limit: 10, total: 4 },
      { first: 1, last: 4 },
    ],
  ])('%o は %o', (input, expected) => {
    expect(resultRange(input)).toEqual(expected)
  })
})
