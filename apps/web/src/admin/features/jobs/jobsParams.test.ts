import { describe, expect, it } from 'vitest'

import { fromAdminSort, isJobsStatusFilter, jobsParams, toAdminSort } from './jobsParams'

describe('jobsParams.parse(URL → 条件。E 5.6・jobs 1.1)', () => {
  it('URL なしは既定値(1 ページ目・25 件・指定なし)', () => {
    expect(jobsParams.parse({})).toEqual({
      page: 1,
      itemsPerPage: 25,
      sort: null,
      sourceId: null,
      status: null,
    })
  })

  it('source・status・page・size・sort を読む', () => {
    expect(
      jobsParams.parse({
        source: 'demo-handbook',
        status: 'failed',
        page: '3',
        size: '50',
        sort: 'queued_at',
      }),
    ).toEqual({
      page: 3,
      itemsPerPage: 50,
      sort: 'queued_at',
      sourceId: 'demo-handbook',
      status: 'failed',
    })
  })

  it('status は保存上の状態と複合値 active だけ。未知の値は条件なし', () => {
    expect(jobsParams.parse({ status: 'active' }).status).toBe('active')
    expect(jobsParams.parse({ status: 'partially_succeeded' }).status).toBe('partially_succeeded')
    expect(jobsParams.parse({ status: 'failed_lease_expired' }).status).toBeNull()
    // プロトタイプのキーは状態として扱わない
    expect(jobsParams.parse({ status: 'constructor' }).status).toBeNull()
    expect(isJobsStatusFilter('toString')).toBe(false)
  })

  it('不正な page(0・負・小数・数字以外・桁あふれ)は 1。不正な size は 25', () => {
    for (const page of ['0', '-1', '1.5', 'abc', '', '1e3', '9999999999']) {
      expect(jobsParams.parse({ page }).page).toBe(1)
    }
    for (const size of ['10', '0', 'abc', '25.0']) {
      expect(jobsParams.parse({ size }).itemsPerPage).toBe(25)
    }
  })

  it('page × size が取得できる窓(10,000)を超えるときは 1 ページ目。ちょうど 10,000 は許す', () => {
    expect(jobsParams.parse({ page: '400' }).page).toBe(400)
    expect(jobsParams.parse({ page: '401' }).page).toBe(1)
    expect(jobsParams.parse({ page: '100', size: '100' }).page).toBe(100)
    expect(jobsParams.parse({ page: '101', size: '100' }).page).toBe(1)
  })

  it('sort は queued_at(昇順)だけ。-queued_at(既定の並び)・未知の値は指定なし', () => {
    expect(jobsParams.parse({ sort: 'queued_at' }).sort).toBe('queued_at')
    expect(jobsParams.parse({ sort: '-queued_at' }).sort).toBeNull()
    expect(jobsParams.parse({ sort: 'status' }).sort).toBeNull()
  })

  it('同じキーが繰り返されたときは最初の値。空の source は指定なし', () => {
    expect(jobsParams.parse({ source: ['a', 'b'] }).sourceId).toBe('a')
    expect(jobsParams.parse({ source: '' }).sourceId).toBeNull()
    expect(jobsParams.parse({ source: null }).sourceId).toBeNull()
  })
})

describe('jobsParams.serialize(条件 → URL。既定値は省略する)', () => {
  const DEFAULT = { page: 1, itemsPerPage: 25, sort: null, sourceId: null, status: null } as const

  it('既定値だけなら空', () => {
    expect(jobsParams.serialize(DEFAULT)).toEqual({})
  })

  it('既定と違うものだけを出す', () => {
    expect(
      jobsParams.serialize({
        page: 2,
        itemsPerPage: 100,
        sort: 'queued_at',
        sourceId: 'demo',
        status: 'active',
      }),
    ).toEqual({ source: 'demo', status: 'active', page: '2', size: '100', sort: 'queued_at' })
  })

  it('降順(-queued_at)は既定の並びなので出さない', () => {
    expect(jobsParams.serialize({ ...DEFAULT, sort: '-queued_at' })).toEqual({})
  })

  it('parse → serialize → parse で変わらない(正規化は冪等)', () => {
    const query = { source: 'a', status: 'failed', page: '2', size: '50', sort: 'queued_at' }
    const params = jobsParams.parse(query)
    expect(jobsParams.serialize(params)).toEqual(query)
    expect(jobsParams.parse(jobsParams.serialize(params))).toEqual(params)
  })

  it('条件の変更は push(戻る・再読み込み・共有で再現)。絞り込み・件数の変更で 1 ページ目に戻る', () => {
    expect(jobsParams.navigation).toBe('push')
    expect(jobsParams.pageKey).toBe('page')
    expect(jobsParams.resetPageOn).toEqual(['sourceId', 'status', 'itemsPerPage'])
  })
})

describe('並べ替えの表と URL の変換', () => {
  it('指定なし(既定)は開始の降順、queued_at は昇順', () => {
    expect(toAdminSort(null)).toEqual({ key: 'queued_at', order: 'desc' })
    expect(toAdminSort('queued_at')).toEqual({ key: 'queued_at', order: 'asc' })
    expect(toAdminSort('-queued_at')).toEqual({ key: 'queued_at', order: 'desc' })
  })

  it('表の昇順は queued_at、降順・解除は指定なし', () => {
    expect(fromAdminSort({ key: 'queued_at', order: 'asc' })).toBe('queued_at')
    expect(fromAdminSort({ key: 'queued_at', order: 'desc' })).toBeNull()
    expect(fromAdminSort(null)).toBeNull()
    expect(fromAdminSort({ key: 'other', order: 'asc' })).toBeNull()
  })
})
