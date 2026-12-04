import { describe, expect, it } from 'vitest'

import {
  FILE_SYSTEM_CONFIG,
  sourceDetail,
  sourceDetails,
} from '../../../../../tests/support/admin/fixtures/sources'
import { fromSettings, roundedNoticeText, UNREADABLE_FIELD_LABELS } from './fromSettings'

function ok(result: ReturnType<typeof fromSettings>) {
  if (result.kind !== 'ok') throw new Error('フォームを出せる結果ではありません')
  return result
}

describe('fromSettings(EP-02 → S4 のフォームの値。E 7.3・7.6・7.7)', () => {
  it('通常の設定: 文字列の入力値にし、TTL は日モード', () => {
    const result = ok(fromSettings(sourceDetails.normal()))

    expect(result.values).toEqual({
      sourceId: 'demo-handbook',
      connectorType: 'file_system',
      connectorConfig: {
        root: '/data/handbook',
        includePatterns: [],
        excludePatterns: [],
        followSymlinks: false,
        includeHidden: false,
      },
      description: '',
      scheduleCron: '0 3 * * *',
      ttlMode: 'days',
      ttlValue: '30',
      ratioThresholdPercent: '20',
      minDeleteCount: '10',
    })
    expect(result.status).toBe('active')
    expect(result.roundedNotice).toBeNull()
    expect(result.unreadableFields).toEqual([])
  })

  it('cron が null なら空欄(手動のみ。読めない値ではない)', () => {
    const result = ok(fromSettings(sourceDetail({ schedule_cron: null })))

    expect(result.values.scheduleCron).toBe('')
    expect(result.unreadableFields).toEqual([])
  })

  describe('説明(任意。sources v0.2 2.5)', () => {
    it('保存されている説明を、改行を含めてそのまま入れる', () => {
      const result = ok(fromSettings(sourceDetails.withDescription()))

      expect(result.values.description).toBe(
        '全社員向けの社内規程集。\n\n人事・総務・経理の規程を収録',
      )
      expect(result.unreadableFields).toEqual([])
    })

    it('null(未設定)は空欄。読めないのではないので、警告に出さない', () => {
      const result = ok(fromSettings(sourceDetail({ description: null })))

      expect(result.values.description).toBe('')
      expect(result.unreadableFields).toEqual([])
    })

    it('unavailable.description=malformed は空欄にして、警告の対象に加える', () => {
      const result = ok(fromSettings(sourceDetails.malformedDescription()))

      expect(result.values.description).toBe('')
      expect(result.unreadableFields).toEqual(['description'])
    })

    it('説明と他の項目が同時に読めないときは、両方を警告の対象にする(説明は最後)', () => {
      const result = ok(
        fromSettings(
          sourceDetail({
            ttl_seconds: null,
            ttl_days: null,
            unavailable: { ttl_seconds: 'malformed', description: 'malformed' },
          }),
        ),
      )

      expect(result.unreadableFields).toEqual(['ttl', 'description'])
    })

    it('「(対象: …)」に並べる項目の表に、説明を含めない(説明は入力しなくても保存できるため)', () => {
      expect(Object.keys(UNREADABLE_FIELD_LABELS)).not.toContain('description')
    })
  })

  it('パターン・スイッチがあれば、そのまま入れる', () => {
    const result = ok(fromSettings(sourceDetails.withPatterns()))

    expect(result.values.connectorConfig).toEqual({
      root: '/data/handbook',
      includePatterns: ['docs/**'],
      excludePatterns: ['**/*.draft.md', '**/node_modules/**'],
      followSymlinks: true,
      includeHidden: true,
    })
  })

  it('connector_config のキーがなければ既定(パターンなし・スイッチはオフ)として読む', () => {
    const result = ok(fromSettings(sourceDetail({ connector_config: { root: '/data/x' } })))

    expect(result.values.connectorConfig).toEqual({
      root: '/data/x',
      includePatterns: [],
      excludePatterns: [],
      followSymlinks: false,
      includeHidden: false,
    })
  })

  describe('TTL のモード(応答の ttl_days の有無で決める)', () => {
    it('ttl_days があれば日', () => {
      const result = ok(fromSettings(sourceDetail({ ttl_days: 7, ttl_seconds: 604_800 })))

      expect(result.values.ttlMode).toBe('days')
      expect(result.values.ttlValue).toBe('7')
    })

    it('日で割り切れない(ttl_days=null)なら、秒をそのまま編集できる(丸めない)', () => {
      const result = ok(fromSettings(sourceDetails.ttlNotInWholeDays()))

      expect(result.values.ttlMode).toBe('seconds')
      expect(result.values.ttlValue).toBe('90061')
      expect(result.unreadableFields).toEqual([])
    })
  })

  describe('しきい値が小数第 3 位以下を持つとき(Crawler の API を直接使った登録。E 7.7)', () => {
    it('小数第 2 位に四捨五入して入れ、元の値と丸めた値の注意を返す', () => {
      const result = ok(fromSettings(sourceDetails.thresholdWithManyDecimals()))

      expect(result.values.ratioThresholdPercent).toBe('12.35')
      expect(result.roundedNotice).toEqual({ original: 12.345, rounded: 12.35 })
    })

    it.each([
      [2.675, '2.68'],
      [1.005, '1.01'],
      [99.999, '100'],
    ])('丸めは十進で行う(toFixed の誤差に頼らない): %s → %s', (ratio, expected) => {
      const result = ok(fromSettings(sourceDetail({ ratio_threshold_percent: ratio })))

      expect(result.values.ratioThresholdPercent).toBe(expected)
      expect(result.roundedNotice).not.toBeNull()
    })

    it('極小の値(指数表記になる値)も、桁を数え誤らず丸める', () => {
      const result = ok(fromSettings(sourceDetail({ ratio_threshold_percent: 1e-7 })))

      expect(result.values.ratioThresholdPercent).toBe('0')
      expect(result.roundedNotice).toEqual({ original: 1e-7, rounded: 0 })
    })

    it.each([12.35, 99.99, 12, 0, 0.5])(
      '小数第 2 位までの値(%s)は丸めず、注意も出さない',
      (ratio) => {
        const result = ok(fromSettings(sourceDetail({ ratio_threshold_percent: ratio })))

        expect(result.values.ratioThresholdPercent).toBe(String(ratio))
        expect(result.roundedNotice).toBeNull()
      },
    )
  })

  describe('読めない項目(unavailable=malformed または null)は空欄にして、警告に挙げる', () => {
    it('TTL・最小件数が読めない: 空欄(日モード)・既定を補わない', () => {
      const result = ok(fromSettings(sourceDetails.malformedSettings()))

      expect(result.values.ttlValue).toBe('')
      expect(result.values.ttlMode).toBe('days')
      expect(result.values.minDeleteCount).toBe('')
      // 読めた項目はそのまま
      expect(result.values.ratioThresholdPercent).toBe('20')
      expect(result.unreadableFields).toEqual(['ttl', 'minDeleteCount'])
    })

    it('しきい値が null: 空欄', () => {
      const result = ok(fromSettings(sourceDetail({ ratio_threshold_percent: null })))

      expect(result.values.ratioThresholdPercent).toBe('')
      expect(result.unreadableFields).toEqual(['ratioThresholdPercent'])
    })

    it.each([
      [
        'TTL',
        { ttl_days: 7, ttl_seconds: 604_800, unavailable: { ttl_seconds: 'malformed' } },
        'ttlValue',
        'ttl',
      ],
      [
        'しきい値',
        { ratio_threshold_percent: 5, unavailable: { ratio_threshold_percent: 'malformed' } },
        'ratioThresholdPercent',
        'ratioThresholdPercent',
      ],
      [
        '最小件数',
        { min_delete_count: 5, unavailable: { min_delete_count: 'malformed' } },
        'minDeleteCount',
        'minDeleteCount',
      ],
      [
        'cron',
        { schedule_cron: '0 3 * * *', unavailable: { schedule_cron: 'malformed' } },
        'scheduleCron',
        'scheduleCron',
      ],
    ] as const)(
      '値があっても malformed と示された項目(%s)は、その値を信用しない',
      (_name, overrides, valueKey, fieldKey) => {
        const result = ok(fromSettings(sourceDetail({ ...overrides })))

        expect(result.values[valueKey]).toBe('')
        expect(result.unreadableFields).toEqual([fieldKey])
      },
    )

    it('cron が malformed: 空にして警告に挙げる(空のままでは保存させない。cron 式の入力か「手動実行のみ」の選択は、フォーム側の rules・useSourceForm が求める)', () => {
      const result = ok(
        fromSettings(
          sourceDetail({ schedule_cron: null, unavailable: { schedule_cron: 'malformed' } }),
        ),
      )

      expect(result.values.scheduleCron).toBe('')
      expect(result.unreadableFields).toEqual(['scheduleCron'])
    })
  })

  describe('取得設定(または種別)が読めないときは、フォームを出さない', () => {
    it.each([
      ['connector_config が null(malformed)', sourceDetails.malformedConnectorConfig()],
      [
        'unavailable に connector_config',
        sourceDetail({ unavailable: { connector_config: 'malformed' } }),
      ],
      ['root がない', sourceDetail({ connector_config: { include_patterns: [] } })],
      [
        'root が文字列でない',
        sourceDetail({ connector_config: { ...FILE_SYSTEM_CONFIG, root: 1 } }),
      ],
      [
        'パターンが文字列の配列でない',
        sourceDetail({ connector_config: { ...FILE_SYSTEM_CONFIG, include_patterns: [1] } }),
      ],
      [
        '真偽値が真偽値でない',
        sourceDetail({ connector_config: { ...FILE_SYSTEM_CONFIG, follow_symlinks: 'yes' } }),
      ],
      ['種別が null', sourceDetail({ connector_type: null })],
      ['種別が未対応', sourceDetail({ connector_type: 'web' })],
    ])('%s', (_name, detail) => {
      expect(fromSettings(detail)).toEqual({ kind: 'unreadable-config' })
    })
  })

  it('status を返す(削除中は S4 が編集不可にする)', () => {
    expect(ok(fromSettings(sourceDetails.deleting())).status).toBe('deleting')
    expect(ok(fromSettings(sourceDetails.statusNull())).status).toBeNull()
  })

  it('9 桁を超える既存値(FARC-U-13)は、そのまま入力欄に入る(丸めも切り詰めもしない)', () => {
    const result = ok(
      fromSettings(
        sourceDetail({
          ttl_days: null,
          ttl_seconds: 12_345_678_901,
          min_delete_count: 1_234_567_890,
        }),
      ),
    )

    expect(result.values.ttlValue).toBe('12345678901')
    expect(result.values.minDeleteCount).toBe('1234567890')
  })
})

describe('roundedNoticeText(しきい値の丸めの注意。E 7.7)', () => {
  const notice = { original: 12.345, rounded: 12.35 }

  it('現在の入力が丸めた初期値のままのときだけ出す(直したら消え、戻したら再び出る)', () => {
    expect(roundedNoticeText(notice, '12.35')).toContain('12.345 %')
    expect(roundedNoticeText(notice, ' 12.35 ')).not.toBeNull()
    expect(roundedNoticeText(notice, '20')).toBeNull()
    expect(roundedNoticeText(notice, '')).toBeNull()
    expect(roundedNoticeText(notice, '12.35')).toContain('12.35 % に丸めて保存されます')
  })

  it('丸めの注意がなければ(null)出さない', () => {
    expect(roundedNoticeText(null, '12.35')).toBeNull()
  })

  it('丸めた値が 100 以上(99.999 → 100)のときは、保存できない旨と、100 % 未満に直す旨の文', () => {
    const text = roundedNoticeText({ original: 99.999, rounded: 100 }, '100')

    expect(text).toContain('99.999 %')
    expect(text).toContain('丸めると 100 % になり、保存できません')
    expect(text).toContain('100 % 未満の値に直してください')
    expect(text).not.toContain('丸めて保存されます')
    expect(roundedNoticeText({ original: 99.999, rounded: 100 }, '99')).toBeNull()
  })
})
