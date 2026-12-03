// 応答の HTTP ステータスの区分(opensearch 2.5.1): 2xx=success・3xx=中立・4xx=warning・5xx=error・それ以外=中立で数字だけ。
import { describe, expect, it } from 'vitest'

import { classifyStatus, isErrorStatus, statusLabel } from './responseStatus'

describe('classifyStatus', () => {
  it.each([
    [200, 'success'],
    [204, 'success'],
    [299, 'success'],
    [301, 'secondary'],
    [399, 'secondary'],
    [400, 'warning'],
    [404, 'warning'],
    [499, 'warning'],
    [500, 'error'],
    [503, 'error'],
    [599, 'error'],
    [100, 'secondary'],
    [199, 'secondary'],
    [600, 'secondary'],
  ])('%i の色は %s', (status, tone) => {
    expect(classifyStatus(status).tone).toBe(tone)
  })

  it('区分ごとにアイコン(形)が違う: 2xx=円・4xx=三角・5xx=八角形(色だけで示さない)', () => {
    const icons = [200, 404, 500].map((status) => classifyStatus(status).icon)

    expect(new Set(icons).size).toBe(3)
  })
})

describe('statusLabel', () => {
  it('「{ステータス} {区分}」。区分がない値は数字だけ', () => {
    expect(statusLabel(200)).toBe('200 成功')
    expect(statusLabel(301)).toBe('301 リダイレクト(追従しない)')
    expect(statusLabel(404)).toBe('404 クライアントエラー')
    expect(statusLabel(500)).toBe('500 サーバーエラー')
    expect(statusLabel(100)).toBe('100')
  })
})

describe('isErrorStatus: OpenSearch が返した応答の補足を添える範囲', () => {
  it('400 以上', () => {
    expect([200, 399].map(isErrorStatus)).toEqual([false, false])
    expect([400, 404, 500, 599].map(isErrorStatus)).toEqual([true, true, true, true])
  })
})
