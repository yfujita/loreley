import { describe, expect, it } from 'vitest'

import {
  FILE_SYSTEM_CONFIG,
  sourceDetail,
  sourceDetails,
  WEB_CONFIG,
} from '../../../../../tests/support/admin/fixtures/sources'

import { buildSourceSettingsRows, PATTERN_PREVIEW_COUNT, type SettingRow } from './settingsView'

const byKey = (rows: SettingRow[], key: string) => rows.find((row) => row.key === key)?.value

describe('buildSourceSettingsRows(S2 の設定値。sources 1.4)', () => {
  it('12 項目を並べる(識別子・種別・説明・取得設定 5 項目・実行周期・TTL・しきい値・最小件数)', () => {
    const rows = buildSourceSettingsRows(sourceDetails.normal(), 'Asia/Tokyo')

    expect(rows.map((row) => row.label)).toEqual([
      '識別子',
      '種別',
      '説明',
      '取得元のパス',
      '追加で対象にするパターン',
      '除外するパターン',
      'シンボリックリンクをたどる',
      '隠しファイルを対象にする',
      '実行周期',
      'TTL',
      '削除の割合しきい値',
      '最小件数',
    ])
    // 単位つきの値(日・%・件)の組み立ては 1 点だけ
    expect(byKey(rows, 'ttl')).toMatchObject({ text: '30 日' })
  })

  it('取得設定がすべて既定: パターンは「なし」、スイッチは「いいえ(既定)」', () => {
    const rows = buildSourceSettingsRows(sourceDetails.normal(), 'Asia/Tokyo')

    expect(byKey(rows, 'includePatterns')).toMatchObject({
      kind: 'patterns',
      count: 0,
      emptyText: 'なし(既定の拡張子だけが対象)',
      note: '既定の拡張子: .txt .md .markdown .html .htm .pdf .docx .xlsx .pptx .csv .tsv(固定)',
    })
    expect(byKey(rows, 'excludePatterns')).toMatchObject({
      count: 0,
      emptyText: 'なし',
      note: null,
    })
    expect(byKey(rows, 'followSymlinks')).toMatchObject({
      text: 'いいえ',
      suffix: '(既定)',
      notes: [],
    })
  })

  it('スイッチがオンなら「はい」+「既定と異なります」。隠しファイルは意味の補足も添える', () => {
    const rows = buildSourceSettingsRows(sourceDetails.withPatterns(), 'Asia/Tokyo')

    expect(byKey(rows, 'followSymlinks')).toMatchObject({
      text: 'はい',
      suffix: null,
      notes: ['既定(いいえ)と異なります。'],
    })
    expect(byKey(rows, 'includeHidden')).toMatchObject({
      text: 'はい',
      notes: ['既定(いいえ)と異なります。', '名前が「.」で始まるファイル・ディレクトリ'],
    })
  })

  it(`パターンは件数と最初の ${PATTERN_PREVIEW_COUNT} 件。残りは別に持つ(開閉式)`, () => {
    const patterns = Array.from({ length: 8 }, (_, i) => `dir${i}/**`)
    const rows = buildSourceSettingsRows(
      sourceDetail({ connector_config: { ...FILE_SYSTEM_CONFIG, exclude_patterns: patterns } }),
      'Asia/Tokyo',
    )

    expect(byKey(rows, 'excludePatterns')).toMatchObject({
      count: 8,
      preview: patterns.slice(0, PATTERN_PREVIEW_COUNT),
      rest: patterns.slice(PATTERN_PREVIEW_COUNT),
    })
  })

  describe('実行周期(UC-19。FARC-U-19)', () => {
    it('cron 式は等幅で、EP-14 のタイムゾーンを補足に出す', () => {
      expect(
        byKey(buildSourceSettingsRows(sourceDetails.normal(), 'Asia/Tokyo'), 'schedule'),
      ).toMatchObject({
        text: '0 3 * * *',
        mono: true,
        notes: ['Asia/Tokyo(Crawler の設定)で解釈'],
      })
    })

    it('タイムゾーンを取得できないときは、その旨。応答待ちのあいだは補足を出さない', () => {
      expect(
        byKey(buildSourceSettingsRows(sourceDetails.normal(), null), 'schedule'),
      ).toMatchObject({
        notes: ['適用されるタイムゾーンを取得できません'],
      })
      expect(
        byKey(buildSourceSettingsRows(sourceDetails.normal(), 'loading'), 'schedule'),
      ).toMatchObject({
        notes: [],
      })
    })

    it('null は「手動のみ」(タイムゾーンの補足なし)', () => {
      const rows = buildSourceSettingsRows(sourceDetail({ schedule_cron: null }), 'Asia/Tokyo')

      expect(byKey(rows, 'schedule')).toMatchObject({ text: '手動のみ', muted: true, notes: [] })
    })
  })

  describe('TTL・しきい値(保存値のまま。丸めない)', () => {
    it('日で割り切れない TTL は「N 秒」', () => {
      expect(
        byKey(buildSourceSettingsRows(sourceDetails.ttlNotInWholeDays(), 'Asia/Tokyo'), 'ttl'),
      ).toMatchObject({
        text: '90,061 秒',
      })
    })

    it('小数第 3 位以下のしきい値も、保存値のまま表示する', () => {
      const rows = buildSourceSettingsRows(sourceDetails.thresholdWithManyDecimals(), 'Asia/Tokyo')

      expect(byKey(rows, 'ratioThreshold')).toMatchObject({ text: '12.345 %' })
    })
  })

  describe('説明(sources v0.2 1.1)', () => {
    it('種別と取得元のパスの間に置く', () => {
      const rows = buildSourceSettingsRows(sourceDetails.normal(), 'Asia/Tokyo')
      const keys = rows.map((row) => row.key)

      expect(keys.indexOf('description')).toBe(keys.indexOf('connectorType') + 1)
      expect(keys.indexOf('root')).toBe(keys.indexOf('description') + 1)
    })

    it('入力した文字列を、改行・空行を含めてそのまま持つ(加工しない)', () => {
      const rows = buildSourceSettingsRows(sourceDetails.withDescription(), 'Asia/Tokyo')

      expect(byKey(rows, 'description')).toEqual({
        kind: 'multiline',
        text: '全社員向けの社内規程集。\n\n人事・総務・経理の規程を収録',
      })
    })

    it('HTML に見える文字も、そのままの文字列で持つ', () => {
      const rows = buildSourceSettingsRows(
        sourceDetail({ description: '<b>太字</b>\n<script>alert(1)</script>' }),
        'Asia/Tokyo',
      )

      expect(byKey(rows, 'description')).toEqual({
        kind: 'multiline',
        text: '<b>太字</b>\n<script>alert(1)</script>',
      })
    })

    it.each([null, '', ' \n '])('未設定(%j)は、補助色の「未設定」', (description) => {
      const rows = buildSourceSettingsRows(sourceDetail({ description }), 'Asia/Tokyo')

      expect(byKey(rows, 'description')).toMatchObject({
        kind: 'text',
        text: '未設定',
        muted: true,
      })
    })

    it('unavailable.description=malformed は、読めない値(「—」)。未設定とは区別する', () => {
      const rows = buildSourceSettingsRows(sourceDetails.malformedDescription(), 'Asia/Tokyo')

      expect(byKey(rows, 'description')).toEqual({ kind: 'unreadable' })
    })
  })

  describe('読めない項目(E 6.7)', () => {
    it('unavailable.<項目名>=malformed の項目だけが読めない値になる', () => {
      const rows = buildSourceSettingsRows(sourceDetails.malformedSettings(), 'Asia/Tokyo')

      expect(byKey(rows, 'ttl')).toEqual({ kind: 'unreadable' })
      expect(byKey(rows, 'minDeleteCount')).toEqual({ kind: 'unreadable' })
      expect(byKey(rows, 'ratioThreshold')).toMatchObject({ kind: 'text' })
    })

    it('connector_config が読めないと、取得設定の 5 項目がすべて読めない値(識別子・種別・周期は読める)', () => {
      const rows = buildSourceSettingsRows(sourceDetails.malformedConnectorConfig(), 'Asia/Tokyo')

      for (const key of [
        'root',
        'includePatterns',
        'excludePatterns',
        'followSymlinks',
        'includeHidden',
      ])
        expect(byKey(rows, key)).toEqual({ kind: 'unreadable' })
      expect(byKey(rows, 'sourceId')).toMatchObject({ kind: 'text' })
      expect(byKey(rows, 'schedule')).toMatchObject({ kind: 'text' })
    })

    it('取得設定の中の値が型違いなら、その項目だけが読めない値。キーがなければ既定として読む', () => {
      const rows = buildSourceSettingsRows(
        sourceDetail({ connector_config: { root: 42, follow_symlinks: 'yes' } }),
        'Asia/Tokyo',
      )

      expect(byKey(rows, 'root')).toEqual({ kind: 'unreadable' })
      expect(byKey(rows, 'followSymlinks')).toEqual({ kind: 'unreadable' })
      expect(byKey(rows, 'includePatterns')).toMatchObject({ count: 0 })
      expect(byKey(rows, 'includeHidden')).toMatchObject({ text: 'いいえ' })
    })
  })
})

describe('buildSourceSettingsRows: web の取得設定(sources v0.4 1.4)', () => {
  const rowsOf = (config?: Record<string, unknown>) =>
    buildSourceSettingsRows(sourceDetails.web(config), 'Asia/Tokyo')

  it('取得設定の行を web の 7 項目に置き換える', () => {
    const rows = rowsOf()

    expect(rows.map((row) => row.label)).toEqual([
      '識別子',
      '種別',
      '説明',
      '起点の URL',
      '巡回する範囲',
      '除外する URL',
      'ログイン画面の URL',
      'リクエストの間隔',
      'ページ数の上限',
      'robots.txt に従う',
      '実行周期',
      'TTL',
      '削除の割合しきい値',
      '最小件数',
    ])
    expect(byKey(rows, 'connectorType')).toMatchObject({ text: 'Web サイト' })
    // ラベルと値の対応(一覧の取り違えは、件数だけでは分からない)
    const previewOf = (key: string) => {
      const value = byKey(rows, key)
      return value?.kind === 'patterns' ? value.preview : undefined
    }
    expect(previewOf('startUrls')).toEqual(WEB_CONFIG.start_urls)
    expect(previewOf('includePrefixes')).toEqual(WEB_CONFIG.include_prefixes)
    expect(previewOf('excludePrefixes')).toEqual(WEB_CONFIG.exclude_prefixes)
    expect(previewOf('loginUrlPrefixes')).toEqual(WEB_CONFIG.login_url_prefixes)
    expect(byKey(rows, 'requestIntervalSeconds')).toMatchObject({ text: '2.5 秒', suffix: null })
    expect(byKey(rows, 'maxPages')).toMatchObject({ text: '50,000 ページ', suffix: null })
    expect(byKey(rows, 'obeyRobots')).toMatchObject({
      text: 'はい',
      suffix: '(既定)',
      warning: false,
    })
  })

  it('任意の項目がなければ、既定の表示(範囲は「自動」、一覧は「なし」)', () => {
    const rows = rowsOf({ start_urls: ['https://a.example/'] })

    expect(byKey(rows, 'includePrefixes')).toMatchObject({
      text: '自動',
      muted: false,
      notes: ['各起点の URL の場所から決まります。'],
    })
    expect(byKey(rows, 'excludePrefixes')).toMatchObject({ count: 0, emptyText: 'なし' })
    expect(byKey(rows, 'loginUrlPrefixes')).toMatchObject({ count: 0, emptyText: 'なし' })
    expect(byKey(rows, 'requestIntervalSeconds')).toMatchObject({
      text: '1 秒',
      suffix: '(既定)',
    })
    expect(byKey(rows, 'maxPages')).toMatchObject({ text: '10,000 ページ', suffix: '(既定)' })
  })

  it('robots.txt がオフなら、警告と補足', () => {
    const rows = rowsOf({ start_urls: ['https://a.example/'], obey_robots: false })

    expect(byKey(rows, 'obeyRobots')).toMatchObject({
      text: 'いいえ',
      warning: true,
      suffix: null,
      notes: ['サイトが robots.txt で禁止している URL も取得します。'],
    })
  })

  it('型が違う・範囲外の項目は、その行だけ読めない', () => {
    const rows = rowsOf({
      start_urls: 'https://a.example/',
      request_interval_seconds: 0,
      max_pages: '10',
      obey_robots: false,
    })

    for (const key of ['startUrls', 'requestIntervalSeconds', 'maxPages']) {
      expect(byKey(rows, key)).toEqual({ kind: 'unreadable' })
    }
    expect(byKey(rows, 'obeyRobots')).toMatchObject({ text: 'いいえ' })
  })
})
