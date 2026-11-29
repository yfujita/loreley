import { describe, expect, it } from 'vitest'

import {
  EMPTY_VALUE_MARK,
  formatByteCount,
  formatBytes,
  formatCount,
  formatCountOrDash,
} from './number'

describe('formatCount', () => {
  it('3 桁区切りにする', () => {
    expect(formatCount(0)).toBe('0')
    expect(formatCount(999)).toBe('999')
    expect(formatCount(1284)).toBe('1,284')
    expect(formatCount(1234567)).toBe('1,234,567')
  })
})

describe('formatCountOrDash', () => {
  it('null・undefined は「—」(未取得)、0 は「0」(0 件)', () => {
    expect(formatCountOrDash(null)).toBe(EMPTY_VALUE_MARK)
    expect(formatCountOrDash(undefined)).toBe('—')
    expect(formatCountOrDash(0)).toBe('0')
    expect(formatCountOrDash(12345)).toBe('12,345')
  })
})

describe('formatBytes', () => {
  it('1024 区切りで、B・KB・MB・GB。小数は第 1 位まで、末尾の 0 は出さない', () => {
    expect(formatBytes(0)).toBe('0 B')
    expect(formatBytes(1023)).toBe('1,023 B')
    expect(formatBytes(1024)).toBe('1 KB')
    expect(formatBytes(655_360)).toBe('640 KB')
    expect(formatBytes(1536)).toBe('1.5 KB')
    expect(formatBytes(432_653_312)).toBe('412.6 MB')
    expect(formatBytes(19_293_798)).toBe('18.4 MB')
    expect(formatBytes(1_073_741_824)).toBe('1 GB')
  })

  it('丸めると 1,024 になる値は、次の単位で表す', () => {
    expect(formatBytes(1024 * 1024 - 1)).toBe('1 MB')
    expect(formatBytes(1024 * 1023.96)).toBe('1 MB')
    expect(formatBytes(1024 * 1023.9)).toBe('1,023.9 KB')
  })

  it('最大の単位(TB)を超えても、TB のまま桁区切りで表す', () => {
    expect(formatBytes(2 * 1024 ** 5)).toBe('2,048 TB')
  })
})

describe('formatByteCount', () => {
  it('3 桁区切りの正確なバイト数', () => {
    expect(formatByteCount(432_653_312)).toBe('432,653,312 B')
    expect(formatByteCount(0)).toBe('0 B')
  })
})
