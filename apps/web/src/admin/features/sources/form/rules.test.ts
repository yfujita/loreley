import { describe, expect, it } from 'vitest'

import {
  withFileSystemConfig,
  withWebConfig,
} from '../../../../../tests/support/admin/sourceFormValues'

import {
  CRON_UNREADABLE_MESSAGE,
  hasFormErrors,
  mergeFormErrors,
  toSummaryItems,
  validateSourceForm,
} from './rules'
import { emptySourceFormValues, type SourceFormValues } from './sourceFormModel'

function valid(overrides: Partial<SourceFormValues> = {}): SourceFormValues {
  return {
    ...emptySourceFormValues(),
    sourceId: 'demo',
    connectorConfigs: withFileSystemConfig({ root: '/data' }),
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

  it('説明は任意: 空・空白だけはエラーにしない。前後の空白を除いて 1,000 文字までは通る', () => {
    expect(validateSourceForm(valid({ description: '' }), 'create')).toEqual({})
    expect(validateSourceForm(valid({ description: '  \n ' }), 'create')).toEqual({})
    expect(validateSourceForm(valid({ description: ` ${'あ'.repeat(1000)} ` }), 'edit')).toEqual({})
  })

  it('説明が 1,001 文字なら、説明の欄にエラー(現在の文字数つき。要約は項目名の順に並ぶ)', () => {
    const errors = validateSourceForm(
      valid({ sourceId: '', description: '😀'.repeat(1001) }),
      'create',
    )

    expect(errors.description).toBe('1,000 文字以内で入力してください(現在 1,001 文字)')
    expect(toSummaryItems(errors)).toEqual([
      { fieldId: 'source-form-source-id', message: errors.sourceId },
      { fieldId: 'source-form-description', message: errors.description },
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
        connectorConfigs: withFileSystemConfig({ root: '/data', includePatterns: patterns }),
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

describe('読めない cron(requireCron。E 7.6): cron 式の入力か「手動実行のみにする」の選択まで保存できない', () => {
  it('cron が空で requireCron のとき、cron 欄にエラー(要約にも同じ文)', () => {
    const errors = validateSourceForm(valid({ scheduleCron: '' }), 'edit', { requireCron: true })

    expect(errors.scheduleCron).toBe(CRON_UNREADABLE_MESSAGE)
    expect(CRON_UNREADABLE_MESSAGE).toBe(
      '保存されている cron 式を読めません。cron 式を入力するか、「手動実行のみにする」を選んでください',
    )
    expect(toSummaryItems(errors)).toEqual([
      { fieldId: 'source-form-schedule-cron', message: CRON_UNREADABLE_MESSAGE },
    ])
  })

  it('空白だけも空として扱う。cron 式があれば通る(書式は検証しない)', () => {
    expect(
      validateSourceForm(valid({ scheduleCron: '   ' }), 'edit', { requireCron: true })
        .scheduleCron,
    ).toBe(CRON_UNREADABLE_MESSAGE)
    expect(
      validateSourceForm(valid({ scheduleCron: '0 3 * * *' }), 'edit', { requireCron: true }),
    ).toEqual({})
  })

  it('requireCron でなければ(通常の null の cron)、空でもエラーにしない', () => {
    expect(validateSourceForm(valid({ scheduleCron: '' }), 'edit')).toEqual({})
    expect(validateSourceForm(valid({ scheduleCron: '' }), 'edit', { requireCron: false })).toEqual(
      {},
    )
  })
})

describe('web の検証とエラー要約(sources v0.4 2.3.4・2.4)', () => {
  const webValues = (overrides: Parameters<typeof withWebConfig>[0]) =>
    valid({ connectorType: 'web', connectorConfigs: withWebConfig(overrides) })

  it('S3 の初期値で送ると、起点の URL の 1 行目だけがエラー。FS の項目は検証しない', () => {
    const errors = validateSourceForm(webValues({}), 'create')

    expect(errors).toEqual({ startUrls: { rows: { 0: '起点の URL を入力してください' } } })
  })

  it('起点が 0 行なら、一覧のエラー', () => {
    const errors = validateSourceForm(webValues({ startUrls: [] }), 'create')

    expect(errors.startUrls?.list).toBe('起点の URL を 1 件以上入力してください')
  })

  it.each([
    ['startUrls', 20, '起点の URL は 20 件までです'],
    ['includePrefixes', 50, '巡回する範囲は 50 件までです'],
    ['excludePrefixes', 100, '除外する URL は 100 件までです'],
    ['loginUrlPrefixes', 20, 'ログイン画面の URL は 20 件までです'],
  ] as const)('%s は %i 件まで', (list, max, message) => {
    const urls = (count: number) =>
      Array.from({ length: count }, (_, index) => `https://a.example/${index}/`)
    const withList = (count: number) =>
      validateSourceForm(
        webValues({ startUrls: ['https://a.example/'], [list]: urls(count) }),
        'create',
      )[list]

    expect(withList(max)).toBeUndefined()
    expect(withList(max + 1)?.list).toBe(message)
  })

  it('要約は画面の順で、行は「ラベル(n 行目)」、数値は「ラベル」を付ける', () => {
    const errors = validateSourceForm(
      webValues({
        startUrls: ['https://a.example/', 'a.example'],
        excludePrefixes: [''],
        requestIntervalSeconds: '90',
        maxPages: '1.5',
      }),
      'create',
    )

    expect(toSummaryItems(errors)).toEqual([
      {
        fieldId: 'source-form-start-urls-1',
        message: '起点の URL(2 行目): http:// または https:// で始まる URL で入力してください',
      },
      {
        fieldId: 'source-form-exclude-prefixes-0',
        message: '除外する URL(1 行目): URL を入力するか、この行を削除してください',
      },
      {
        fieldId: 'source-form-request-interval-seconds',
        message: 'リクエストの間隔: 0.5 以上 60 以下で入力してください',
      },
      { fieldId: 'source-form-max-pages', message: 'ページ数の上限: 整数で入力してください' },
    ])
  })
})

describe('toSummaryItems(エラー要約。画面の上から下の順。要約の文言は項目のエラーと同一)', () => {
  it('項目へのリンク先(id)と文言を、画面の順に並べる', () => {
    const errors = validateSourceForm(
      valid({
        sourceId: '',
        connectorConfigs: withFileSystemConfig({
          root: 'relative',
          includePatterns: ['ok', ''],
          excludePatterns: ['\\'],
        }),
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

  it('merge: サーバーの説明のエラーが、同じ項目の画面のエラーに先立つ', () => {
    expect(mergeFormErrors({ description: 'server' }, { description: 'client' }).description).toBe(
      'server',
    )
    expect(mergeFormErrors({}, { description: 'client' }).description).toBe('client')
  })

  it('添字のない配列のエラーは、追加ボタンへのリンクにする(行ではなく一覧のエラー)', () => {
    const errors = validateSourceForm(
      valid({
        connectorConfigs: withFileSystemConfig({
          root: '/data',
          excludePatterns: Array.from({ length: 101 }, () => 'a'),
        }),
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
