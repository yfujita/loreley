import { describe, expect, it } from 'vitest'

import {
  emptyWebConfig,
  hasNonDefaultWebAdvancedConfig,
  hasScopeChanged,
  summarizeWebAdvancedConfig,
  type WebFormConfig,
} from './web'

const config = (overrides: Partial<WebFormConfig> = {}): WebFormConfig => ({
  ...emptyWebConfig(),
  startUrls: ['https://a.example/'],
  ...overrides,
})

describe('「詳細な取得設定」の初期の開閉と要約(sources v0.4 2.3.3)', () => {
  it('既定のままなら、閉じて始める', () => {
    expect(hasNonDefaultWebAdvancedConfig(config())).toBe(false)
    expect(summarizeWebAdvancedConfig(config())).toBe(
      '範囲: 自動 / 除外 0 件 / ログイン画面 0 件 / 間隔 1 秒 / 上限 10,000 ページ / robots.txt: 従う',
    )
  })

  it.each<Partial<WebFormConfig>>([
    { includePrefixes: ['https://a.example/x/'] },
    { excludePrefixes: ['https://a.example/x/'] },
    { loginUrlPrefixes: ['https://sso.example/'] },
    { requestIntervalSeconds: '2' },
    { maxPages: '500' },
    { obeyRobots: false },
  ])('既定と違う値(%o)があれば、開いて始める', (overrides) => {
    expect(hasNonDefaultWebAdvancedConfig(config(overrides))).toBe(true)
  })

  it('robots.txt がオフのときは、要約の本文に含めない(目立たせて別に出す)', () => {
    expect(
      summarizeWebAdvancedConfig(
        config({ includePrefixes: ['https://a.example/x/'], obeyRobots: false }),
      ),
    ).toBe('範囲: 指定 1 件 / 除外 0 件 / ログイン画面 0 件 / 間隔 1 秒 / 上限 10,000 ページ')
  })
})

describe('hasScopeChanged(S4 の影響の注意。WU-P-8)', () => {
  const saved = config({
    startUrls: ['https://a.example/', 'https://b.example/'],
    excludePrefixes: ['https://a.example/x/'],
  })

  it.each<[string, Partial<WebFormConfig>]>([
    ['変更なし', {}],
    ['並べ替えだけ', { startUrls: ['https://b.example/', 'https://a.example/'] }],
    [
      '空の行を足しただけ・前後の空白',
      { startUrls: [' https://a.example/ ', 'https://b.example/', ''] },
    ],
    [
      'ログイン画面・間隔・上限・robots.txt',
      { loginUrlPrefixes: ['https://s.example/'], maxPages: '1' },
    ],
  ])('%s: 出さない', (_name, overrides) => {
    expect(hasScopeChanged(saved, { ...saved, ...overrides })).toBe(false)
  })

  it.each<[string, Partial<WebFormConfig>]>([
    ['起点を足した', { startUrls: [...saved.startUrls, 'https://c.example/'] }],
    ['起点を消した', { startUrls: ['https://a.example/'] }],
    ['スキームを変えた', { startUrls: ['http://a.example/', 'https://b.example/'] }],
    ['範囲を指定した', { includePrefixes: ['https://a.example/docs/'] }],
    ['除外を消した', { excludePrefixes: [] }],
  ])('%s: 出す', (_name, overrides) => {
    expect(hasScopeChanged(saved, { ...saved, ...overrides })).toBe(true)
  })
})
