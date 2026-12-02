import { describe, expect, it } from 'vitest'

import { resolveFieldTarget, type FieldTarget } from './fieldMap'

describe('resolveFieldTarget(API の field → 入力欄・行・上部アラート。E 6.4)', () => {
  it.each<[string, FieldTarget]>([
    ['source_id', { kind: 'field', key: 'sourceId' }],
    ['connector_type', { kind: 'field', key: 'connectorType' }],
    ['description', { kind: 'field', key: 'description' }],
    ['schedule_cron', { kind: 'field', key: 'scheduleCron' }],
    ['ratio_threshold_percent', { kind: 'field', key: 'ratioThresholdPercent' }],
    ['min_delete_count', { kind: 'field', key: 'minDeleteCount' }],
    ['connector_config.root', { kind: 'field', key: 'root' }],
  ])('%s → 入力欄', (field, expected) => {
    expect(resolveFieldTarget(field)).toEqual(expected)
  })

  it('ttl_days・ttl_seconds は、どちらも TTL の欄(日・秒のモードによらず 1 つ。排他・必須は ttl_days 固定で返る)', () => {
    expect(resolveFieldTarget('ttl_days')).toEqual({ kind: 'field', key: 'ttl' })
    expect(resolveFieldTarget('ttl_seconds')).toEqual({ kind: 'field', key: 'ttl' })
  })

  it.each<[string, FieldTarget]>([
    [
      'connector_config.include_patterns[0]',
      { kind: 'pattern-row', list: 'includePatterns', index: 0 },
    ],
    [
      'connector_config.include_patterns[2]',
      { kind: 'pattern-row', list: 'includePatterns', index: 2 },
    ],
    [
      'connector_config.exclude_patterns[99]',
      { kind: 'pattern-row', list: 'excludePatterns', index: 99 },
    ],
  ])('添字つき %s → 該当の行(0 起点)', (field, expected) => {
    expect(resolveFieldTarget(field)).toEqual(expected)
  })

  it('添字なしの配列(100 件超など)は、その一覧の下', () => {
    expect(resolveFieldTarget('connector_config.include_patterns')).toEqual({
      kind: 'pattern-list',
      list: 'includePatterns',
    })
    expect(resolveFieldTarget('connector_config.exclude_patterns')).toEqual({
      kind: 'pattern-list',
      list: 'excludePatterns',
    })
  })

  it('connector_config 自身(プレフィックスなし)は、上部アラート(特定の入力欄に結びつかない)', () => {
    expect(resolveFieldTarget('connector_config')).toEqual({ kind: 'config-alert' })
  })

  it.each([
    'connector_config.follow_symlinks',
    'connector_config.include_hidden',
    'connector_config.unknown',
    'body',
    'unknown_key',
    '',
    'connector_config.include_patterns[]',
    'connector_config.include_patterns[-1]',
    'connector_config.include_patterns[1.5]',
    'connector_config.include_patterns[1][2]',
    'connector_config.other_patterns[0]',
    'constructor',
    '__proto__',
    'toString',
  ])('表にない field「%s」は想定外(上部アラートに「想定外の応答です」)', (field) => {
    expect(resolveFieldTarget(field)).toEqual({ kind: 'unknown' })
  })

  it('桁あふれして安全な整数にならない添字は、行に結びつけない', () => {
    expect(resolveFieldTarget(`connector_config.include_patterns[${'9'.repeat(30)}]`)).toEqual({
      kind: 'unknown',
    })
  })
})
