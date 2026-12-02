import { describe, expect, it } from 'vitest'

import { emptySourceFormValues, type SourceFormValues } from './sourceFormModel'
import { toRegisterRequest, toUpdateRequest } from './toRequest'

function valid(overrides: Partial<SourceFormValues> = {}): SourceFormValues {
  return {
    ...emptySourceFormValues(),
    sourceId: 'demo-handbook',
    connectorConfig: {
      root: '/data/handbook',
      includePatterns: [],
      excludePatterns: [],
      followSymlinks: false,
      includeHidden: false,
    },
    scheduleCron: '0 3 * * *',
    ttlMode: 'days',
    ttlValue: '30',
    ratioThresholdPercent: '20',
    minDeleteCount: '10',
    ...overrides,
  }
}

describe('toRegisterRequest(S3。EP-03 の本文。E 7.5)', () => {
  it('source_id・connector_type・connector_config・ttl_days・しきい値・最小件数・cron を、JSON の型どおりに作る', () => {
    expect(toRegisterRequest(valid())).toEqual({
      source_id: 'demo-handbook',
      connector_type: 'file_system',
      description: null,
      connector_config: {
        root: '/data/handbook',
        include_patterns: [],
        exclude_patterns: [],
        follow_symlinks: false,
        include_hidden: false,
      },
      ttl_days: 30,
      ratio_threshold_percent: 20,
      min_delete_count: 10,
      schedule_cron: '0 3 * * *',
    })
  })

  it('数値は文字列で送らない(入力欄の文字列を、検証してから数値にする)', () => {
    const body = toRegisterRequest(valid({ ratioThresholdPercent: '12.5', minDeleteCount: '0' }))

    expect(body?.ratio_threshold_percent).toBe(12.5)
    expect(body?.min_delete_count).toBe(0)
    expect(typeof body?.ttl_days).toBe('number')
  })

  it('識別子が形式違反なら作らない(null)', () => {
    expect(toRegisterRequest(valid({ sourceId: '' }))).toBeNull()
    expect(toRegisterRequest(valid({ sourceId: '-bad' }))).toBeNull()
  })
})

describe('toUpdateRequest(S4。EP-04 の本文)', () => {
  it('source_id・connector_type を含めない(含めると 400 unknown_field)', () => {
    const body = toUpdateRequest(valid())

    expect(body).not.toBeNull()
    expect(Object.keys(body ?? {})).not.toContain('source_id')
    expect(Object.keys(body ?? {})).not.toContain('connector_type')
    expect(Object.keys(body ?? {}).sort()).toEqual([
      'connector_config',
      'description',
      'min_delete_count',
      'ratio_threshold_percent',
      'schedule_cron',
      'ttl_days',
    ])
  })

  it('S4 の識別子の欄(読み取り専用)が不正でも、本文には影響しない', () => {
    expect(toUpdateRequest(valid({ sourceId: '' }))).not.toBeNull()
  })
})

describe('TTL: 使う方だけをキーに持たせ、もう一方はキーごと省く(null を送らない)', () => {
  it('日モード: ttl_days だけ。ttl_seconds のキーがない', () => {
    const body = toUpdateRequest(valid({ ttlMode: 'days', ttlValue: '7' }))

    expect(body).toHaveProperty('ttl_days', 7)
    expect('ttl_seconds' in (body ?? {})).toBe(false)
  })

  it('秒モード: ttl_seconds だけ。ttl_days のキーがない', () => {
    const body = toUpdateRequest(valid({ ttlMode: 'seconds', ttlValue: '90061' }))

    expect(body).toHaveProperty('ttl_seconds', 90061)
    expect('ttl_days' in (body ?? {})).toBe(false)
  })

  it('JSON にしたとき、使わない側のキーが出ない', () => {
    const json = JSON.stringify(toRegisterRequest(valid({ ttlMode: 'seconds', ttlValue: '90061' })))

    expect(json).not.toContain('ttl_days')
    expect(JSON.parse(json)).toMatchObject({ ttl_seconds: 90061 })
  })

  it('検証に通らない TTL(0・小数・10 桁・空)は作らない', () => {
    for (const ttlValue of ['0', '1.5', '1234567890', '']) {
      expect(toUpdateRequest(valid({ ttlValue }))).toBeNull()
    }
  })
})

describe('connector_config は 5 項目を常に全部送る(admin-view 10.4)', () => {
  it('空の配列・false も省略しない', () => {
    const config = toUpdateRequest(valid())?.connector_config

    expect(config).toEqual({
      root: '/data/handbook',
      include_patterns: [],
      exclude_patterns: [],
      follow_symlinks: false,
      include_hidden: false,
    })
  })

  it('パターンは入力のまま(前後の空白も自動で除かない。行と添字を 1 対 1 に保つ)', () => {
    const config = toUpdateRequest(
      valid({
        connectorConfig: {
          root: '/data',
          includePatterns: ['docs/**', ' padded '],
          excludePatterns: ['**/*.draft.md'],
          followSymlinks: true,
          includeHidden: true,
        },
      }),
    )?.connector_config

    expect(config).toEqual({
      root: '/data',
      include_patterns: ['docs/**', ' padded '],
      exclude_patterns: ['**/*.draft.md'],
      follow_symlinks: true,
      include_hidden: true,
    })
  })

  it('値は複製する(フォームの配列を、そのまま本文に載せない)', () => {
    const values = valid()
    const config = toUpdateRequest(values)?.connector_config as { include_patterns: string[] }
    config.include_patterns.push('x')

    expect(values.connectorConfig.includePatterns).toEqual([])
  })
})

describe('schedule_cron: 空は null(手動のみ)', () => {
  it.each([
    ['', null],
    ['   ', null],
    ['0 3 * * *', '0 3 * * *'],
    ['  0 3 * * *  ', '0 3 * * *'],
  ])('%j → %j', (scheduleCron, expected) => {
    expect(toUpdateRequest(valid({ scheduleCron }))?.schedule_cron).toBe(expected)
  })

  it('書式は検証しない(Crawler に任せる。複製しない)', () => {
    expect(toUpdateRequest(valid({ scheduleCron: 'every day' }))?.schedule_cron).toBe('every day')
  })
})

describe('数値の境界', () => {
  it.each([
    ['0', 0],
    ['99.99', 99.99],
    ['0.01', 0.01],
  ])('しきい値 %s → %s', (text, expected) => {
    expect(toUpdateRequest(valid({ ratioThresholdPercent: text }))?.ratio_threshold_percent).toBe(
      expected,
    )
  })

  it.each(['100', '-1', '1.234', 'abc', ''])('しきい値 %j は作らない', (text) => {
    expect(toUpdateRequest(valid({ ratioThresholdPercent: text }))).toBeNull()
  })

  it('最小件数は 0 以上、9 桁まで', () => {
    expect(toUpdateRequest(valid({ minDeleteCount: '999999999' }))?.min_delete_count).toBe(
      999999999,
    )
    expect(toUpdateRequest(valid({ minDeleteCount: '1000000000' }))).toBeNull()
    expect(toUpdateRequest(valid({ minDeleteCount: '-1' }))).toBeNull()
  })
})

describe('description: 前後の空白を除き、空は null。S3・S4 とも常に明示して送る(省略すると全置換で null になる)', () => {
  it('入力がなくてもキーを持つ(null)', () => {
    expect(toRegisterRequest(valid())).toHaveProperty('description', null)
    expect(toUpdateRequest(valid())).toHaveProperty('description', null)
  })

  it('前後の空白(全角・改行を含む)を除く。中の改行・空行は保つ', () => {
    const request = toUpdateRequest(valid({ description: ' \u3000\n行 1\n\n行 3\n ' }))

    expect(request?.description).toBe('行 1\n\n行 3')
  })

  it('空白だけは null', () => {
    expect(toRegisterRequest(valid({ description: ' \n\u3000 ' }))?.description).toBeNull()
  })

  it('HTML に見える文字も、そのまま文字列として送る(加工しない)', () => {
    expect(toUpdateRequest(valid({ description: '<b>太字</b> & <script>' }))?.description).toBe(
      '<b>太字</b> & <script>',
    )
  })

  it('S3・S4 で同じ値', () => {
    const values = valid({ description: '  社内規程集 ' })

    expect(toRegisterRequest(values)?.description).toBe('社内規程集')
    expect(toUpdateRequest(values)?.description).toBe('社内規程集')
  })

  it('上限を超えても、変換自体は行わない(検証は validateSourceForm の役目。サーバーが最終判定)', () => {
    expect(toUpdateRequest(valid({ description: 'あ'.repeat(1001) }))?.description).toHaveLength(
      1001,
    )
  })
})
