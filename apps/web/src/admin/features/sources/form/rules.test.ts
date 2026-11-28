import { describe, expect, it } from 'vitest'

import { hasFormErrors, toSummaryItems, validateSourceForm } from './rules'
import { emptySourceFormValues, type SourceFormValues } from './sourceFormModel'

function valid(overrides: Partial<SourceFormValues> = {}): SourceFormValues {
  return {
    ...emptySourceFormValues(),
    sourceId: 'demo',
    connectorConfig: {
      root: '/data',
      includePatterns: [],
      excludePatterns: [],
      followSymlinks: false,
      includeHidden: false,
    },
    ttlValue: '30',
    ratioThresholdPercent: '20',
    minDeleteCount: '10',
    ...overrides,
  }
}

describe('validateSourceForm(送信時に全項目を検証する。sources 2.3・2.4)', () => {
  it('有効な値ならエラーなし(cron は書式を検証しない)', () => {
    expect(validateSourceForm(valid({ scheduleCron: 'every day' }), 'create')).toEqual({})
  })

  it('空のフォーム(S3)は、必須の項目すべてにエラー。任意の項目(cron・パターン)は出さない', () => {
    const errors = validateSourceForm(emptySourceFormValues(), 'create')

    expect(Object.keys(errors).sort()).toEqual([
      'minDeleteCount',
      'ratioThresholdPercent',
      'root',
      'sourceId',
      'ttl',
    ])
  })

  it('S4 は識別子を検証しない(読み取り専用)', () => {
    expect(validateSourceForm(valid({ sourceId: '' }), 'edit')).toEqual({})
    expect(validateSourceForm(valid({ sourceId: '' }), 'create').sourceId).toBeDefined()
  })

  it('パターンは全行を検証し、行ごと(添字 0 起点)と一覧(件数の超過)に分ける', () => {
    const patterns = Array.from({ length: 101 }, () => 'a/**')
    patterns[1] = ''
    patterns[2] = '/lead'

    const errors = validateSourceForm(
      valid({
        connectorConfig: { ...valid().connectorConfig, includePatterns: patterns },
      }),
      'create',
    )

    expect(errors.includePatterns?.list).toBe('パターンは 100 件までです')
    expect(Object.keys(errors.includePatterns?.rows ?? {})).toEqual(['1', '2'])
    expect(errors.excludePatterns).toBeUndefined()
  })

  it('秒モードの TTL も、1 以上の整数・9 桁まで', () => {
    expect(validateSourceForm(valid({ ttlMode: 'seconds', ttlValue: '90061' }), 'edit')).toEqual({})
    expect(
      validateSourceForm(valid({ ttlMode: 'seconds', ttlValue: '0' }), 'edit').ttl,
    ).toBeDefined()
  })
})

describe('toSummaryItems(エラー要約。画面の上から下の順。要約の文言は項目のエラーと同一)', () => {
  it('項目へのリンク先(id)と文言を、画面の順に並べる', () => {
    const errors = validateSourceForm(
      valid({
        sourceId: '',
        connectorConfig: {
          ...valid().connectorConfig,
          root: 'relative',
          includePatterns: ['ok', ''],
          excludePatterns: ['\\'],
        },
        ttlValue: '',
        minDeleteCount: 'x',
      }),
      'create',
    )

    expect(toSummaryItems(errors)).toEqual([
      { fieldId: 'source-form-source-id', message: errors.sourceId },
      { fieldId: 'source-form-root', message: errors.root },
      { fieldId: 'source-form-include-patterns-1', message: errors.includePatterns?.rows[1] },
      { fieldId: 'source-form-exclude-patterns-0', message: errors.excludePatterns?.rows[0] },
      { fieldId: 'source-form-ttl', message: errors.ttl },
      { fieldId: 'source-form-min-delete-count', message: errors.minDeleteCount },
    ])
  })

  it('添字のない配列のエラーは、追加ボタンへのリンクにする(行ではなく一覧のエラー)', () => {
    const errors = validateSourceForm(
      valid({
        connectorConfig: {
          ...valid().connectorConfig,
          excludePatterns: Array.from({ length: 101 }, () => 'a'),
        },
      }),
      'create',
    )

    expect(toSummaryItems(errors)).toEqual([
      { fieldId: 'source-form-exclude-patterns-add', message: 'パターンは 100 件までです' },
    ])
  })

  it('エラーがなければ空', () => {
    expect(toSummaryItems({})).toEqual([])
    expect(hasFormErrors({})).toBe(false)
    expect(hasFormErrors({ ttl: 'x' })).toBe(true)
  })
})
