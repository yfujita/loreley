import { describe, expect, it } from 'vitest'

import {
  emptyFileSystemConfig,
  hasNonDefaultAdvancedConfig,
  readFileSystemConfig,
  summarizeAdvancedConfig,
  toConnectorConfig,
} from './fileSystem'

describe('summarizeAdvancedConfig(「詳細な取得設定」の見出し行の要約)', () => {
  it('既定: 追加パターン なし / 除外パターン なし / たどらない / 対象にしない', () => {
    expect(summarizeAdvancedConfig(emptyFileSystemConfig())).toBe(
      '追加パターン なし / 除外パターン なし / シンボリックリンク: たどらない / 隠しファイル: 対象にしない',
    )
  })

  it('件数とスイッチの状態を出す', () => {
    expect(
      summarizeAdvancedConfig({
        root: '/a',
        includePatterns: ['a'],
        excludePatterns: ['b', 'c', 'd'],
        followSymlinks: true,
        includeHidden: true,
      }),
    ).toBe(
      '追加パターン 1 件 / 除外パターン 3 件 / シンボリックリンク: たどる / 隠しファイル: 対象にする',
    )
  })
})

describe('hasNonDefaultAdvancedConfig(S4 は既定と違う値があれば開いて始める)', () => {
  it.each([
    ['既定', {}, false],
    ['追加パターン', { includePatterns: ['a'] }, true],
    ['除外パターン', { excludePatterns: ['a'] }, true],
    ['シンボリックリンク', { followSymlinks: true }, true],
    ['隠しファイル', { includeHidden: true }, true],
  ])('%s', (_name, overrides, expected) => {
    expect(hasNonDefaultAdvancedConfig({ ...emptyFileSystemConfig(), ...overrides })).toBe(expected)
  })
})

describe('toConnectorConfig / readFileSystemConfig', () => {
  it('フォームの値 ↔ API の 5 項目(往復で同じ)', () => {
    const config = {
      root: '/data',
      includePatterns: ['a'],
      excludePatterns: ['b'],
      followSymlinks: true,
      includeHidden: false,
    }

    expect(readFileSystemConfig(toConnectorConfig(config))).toEqual(config)
  })

  it.each([
    ['root が文字列でない', { root: 1 }],
    ['root がない', { include_patterns: [] }],
    ['include_patterns が配列でない', { root: '/a', include_patterns: 'a' }],
    ['exclude_patterns に文字列でない要素', { root: '/a', exclude_patterns: [1] }],
    ['follow_symlinks が真偽値でない', { root: '/a', follow_symlinks: 'yes' }],
    ['include_hidden が真偽値でない', { root: '/a', include_hidden: 1 }],
  ])('型違い(%s)は読めない(5 キーそれぞれ)', (_name, raw) => {
    expect(readFileSystemConfig(raw)).toBeNull()
  })

  it.each([null, undefined, 'x', [], 1])('オブジェクトでない(%j)は読めない', (raw) => {
    expect(readFileSystemConfig(raw)).toBeNull()
  })
})
