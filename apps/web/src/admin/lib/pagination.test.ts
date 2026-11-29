import { describe, expect, it } from 'vitest'

import {
  DEFAULT_ITEMS_PER_PAGE,
  isItemsPerPage,
  ITEMS_PER_PAGE_OPTIONS,
  parseItemsPerPage,
  parsePage,
  WINDOW_LIMIT,
} from './pagination'

describe('ページング', () => {
  it('25・50・100(既定 25)', () => {
    expect(ITEMS_PER_PAGE_OPTIONS).toEqual([25, 50, 100])
    expect(DEFAULT_ITEMS_PER_PAGE).toBe(25)
  })

  it('isItemsPerPage は 3 つの値だけ true', () => {
    expect([25, 50, 100].every(isItemsPerPage)).toBe(true)
    for (const value of [0, 10, 24, 26, '25', null, undefined, NaN]) {
      expect(isItemsPerPage(value)).toBe(false)
    }
  })
})

describe('URL の size・page の読み取り', () => {
  it('size は 25・50・100 だけ。それ以外・不正な表記は既定値', () => {
    expect(parseItemsPerPage('50')).toBe(50)
    expect(parseItemsPerPage('100')).toBe(100)
    for (const text of ['', '10', '0', 'abc', '25.0', '050', '-25']) {
      expect(parseItemsPerPage(text)).toBe(25)
    }
  })

  it('page は 1 以上の整数。不正な表記(0・負・小数・指数・桁あふれ)は 1', () => {
    expect(parsePage('3', 25)).toBe(3)
    for (const text of ['', '0', '-1', '1.5', '1e3', 'abc', '9999999999', '01']) {
      expect(parsePage(text, 25)).toBe(1)
    }
  })

  it('page × size が窓の上限(10,000)を超えるときは 1。ちょうど上限は許す', () => {
    expect(WINDOW_LIMIT).toBe(10_000)
    expect(parsePage('400', 25)).toBe(400)
    expect(parsePage('401', 25)).toBe(1)
    expect(parsePage('100', 100)).toBe(100)
    expect(parsePage('101', 100)).toBe(1)
  })
})
