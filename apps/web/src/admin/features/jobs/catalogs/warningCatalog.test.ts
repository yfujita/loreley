import { describe, expect, it } from 'vitest'

import { describeWarning, warningCodeOf } from './warningCatalog'

describe('warningCodeOf(`code` の型ガード。`warnings[]` の要素は `{[k: string]: unknown}` で、`code` が型に出ない)', () => {
  it('code が空でない文字列の要素だけ読める', () => {
    expect(warningCodeOf({ code: 'invalid_external_id' })).toBe('invalid_external_id')
    expect(warningCodeOf({ code: '' })).toBeNull()
    expect(warningCodeOf({ code: 42 })).toBeNull()
    expect(warningCodeOf({ code: null })).toBeNull()
    expect(warningCodeOf({ note: 'no code' })).toBeNull()
    expect(warningCodeOf(null)).toBeNull()
    expect(warningCodeOf('invalid_external_id')).toBeNull()
    expect(warningCodeOf(['code'])).toBeNull()
  })
})

describe('describeWarning(jobs 2.7。警告コードは Crawler 設計の案 CA-P-73)', () => {
  it('invalid_external_id: 件数と例(切り詰めた表示)。見出しに件数、コードは補足', () => {
    const item = describeWarning(
      {
        code: 'invalid_external_id',
        count: 1234,
        examples: [
          { reason: 'bad', external_id: 'dummy/file?.txt' },
          { reason: 'bad', external_id: 'a/b?.md' },
          { reason: 'bad', external_id: 'c' },
          { reason: 'bad', external_id: 'd' },
        ],
      },
      0,
    )

    expect(item.title).toBe('識別子が不正な文書があります(1,234 件)')
    expect(item.detail).toContain(
      'これらの文書は登録されません。TTL が経過する前に原因を確認してください。',
    )
    // 例は 3 件まで
    expect(item.detail).toContain('例: dummy/file?.txt、a/b?.md、c(切り詰めた表示)')
    expect(item.detail).not.toContain('、d')
    expect(item.code).toBe('invalid_external_id')
  })

  it('invalid_external_id: 件数・例がないときも壊れない(見出しに件数を書かず、例を出さない)', () => {
    const item = describeWarning({ code: 'invalid_external_id', examples: 'oops' }, 0)

    expect(item.title).toBe('識別子が不正な文書があります')
    expect(item.detail).not.toContain('例:')
  })

  it('enumerated_zero_after_nonzero: 前回の件数と、前回のジョブへのリンク', () => {
    const item = describeWarning(
      {
        code: 'enumerated_zero_after_nonzero',
        previous_job_id: 'job-prev',
        previous_enumerated_count: 1284,
      },
      1,
    )

    expect(item.title).toBe('列挙が 0 件でした(前回は 1,284 件)')
    expect(item.detail).toContain('共有のマウントが外れていないか確認してください。')
    expect(item.link).toEqual({
      label: '前回のジョブ job-prev',
      to: { name: 'job-detail', params: { jobId: 'job-prev' } },
    })
  })

  it('enumerated_zero_after_nonzero: 前回のジョブ ID が読めなければリンクを出さない', () => {
    const item = describeWarning({ code: 'enumerated_zero_after_nonzero', previous_job_id: 7 }, 1)

    expect(item.link).toBeUndefined()
    expect(item.title).toBe('列挙が 0 件でした')
  })

  it('finish_id_list_over_threshold: 件数としきい値', () => {
    const item = describeWarning(
      { code: 'finish_id_list_over_threshold', count: 12000, threshold: 10000 },
      2,
    )

    expect(item.title).toBe('終了通知に載せる文書 ID の一覧が多すぎます')
    expect(item.detail).toBe('12,000 件が、しきい値(10,000 件)を超えました。')
    expect(describeWarning({ code: 'finish_id_list_over_threshold' }, 2).detail).toBe(
      'しきい値を超えました。',
    )
  })

  it('finish_not_acknowledged・polling_aborted(確認結果の区分)', () => {
    expect(describeWarning({ code: 'finish_not_acknowledged' }, 3)).toMatchObject({
      title: '終了通知が受理されたか確認できませんでした',
      detail: '削除結果で確認してください。',
    })
    expect(
      describeWarning({ code: 'polling_aborted', confirmation: 'unconfirmed' }, 4).detail,
    ).toContain('結果未確認')
    expect(
      describeWarning({ code: 'polling_aborted', confirmation: 'unknown' }, 4).detail,
    ).toContain('結果不明')
    expect(describeWarning({ code: 'polling_aborted' }, 4).detail).toBe(
      '削除結果で確認してください。',
    )
  })

  it('未知のコード: 見出しを「未知の警告」にして詳細は空。コードは補足にだけ出す(見出しと重ねない)', () => {
    const item = describeWarning({ code: 'brand_new_warning', detail: 'x' }, 5)

    expect(item).toEqual({
      key: 'warning-5-brand_new_warning',
      title: '未知の警告',
      code: 'brand_new_warning',
    })
  })

  it('code が文字列でない要素・オブジェクトでない要素: 一般的な文言(内容は信用せず出さない)', () => {
    for (const raw of [{ code: 42 }, { note: 'no code' }, null, 'text', 7]) {
      expect(describeWarning(raw, 6)).toEqual({ key: 'warning-6', title: '警告があります' })
    }
  })

  it('プロトタイプのキー(constructor など)は既知のコードとして扱わない', () => {
    expect(describeWarning({ code: 'constructor' }, 0)).toMatchObject({
      title: '未知の警告',
      code: 'constructor',
    })
  })

  it('key は要素ごとに一意(同じコードが複数あっても)', () => {
    const keys = [0, 1].map(
      (index) => describeWarning({ code: 'finish_not_acknowledged' }, index).key,
    )

    expect(new Set(keys).size).toBe(2)
  })
})
