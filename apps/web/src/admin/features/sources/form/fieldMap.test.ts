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
    expect(resolveFieldTarget(field, 'file_system')).toEqual(expected)
  })

  it('ttl_days・ttl_seconds は、どちらも TTL の欄(日・秒のモードによらず 1 つ。排他・必須は ttl_days 固定で返る)', () => {
    expect(resolveFieldTarget('ttl_days', 'file_system')).toEqual({ kind: 'field', key: 'ttl' })
    expect(resolveFieldTarget('ttl_seconds', 'file_system')).toEqual({ kind: 'field', key: 'ttl' })
  })

  it.each<[string, FieldTarget]>([
    [
      'connector_config.include_patterns[0]',
      { kind: 'list-row', list: 'includePatterns', index: 0 },
    ],
    [
      'connector_config.include_patterns[2]',
      { kind: 'list-row', list: 'includePatterns', index: 2 },
    ],
    [
      'connector_config.exclude_patterns[99]',
      { kind: 'list-row', list: 'excludePatterns', index: 99 },
    ],
  ])('添字つき %s → 該当の行(0 起点)', (field, expected) => {
    expect(resolveFieldTarget(field, 'file_system')).toEqual(expected)
  })

  it('添字なしの配列(100 件超など)は、その一覧の下', () => {
    expect(resolveFieldTarget('connector_config.include_patterns', 'file_system')).toEqual({
      kind: 'list',
      list: 'includePatterns',
    })
    expect(resolveFieldTarget('connector_config.exclude_patterns', 'file_system')).toEqual({
      kind: 'list',
      list: 'excludePatterns',
    })
  })

  it('connector_config 自身(プレフィックスなし)は、上部アラート(特定の入力欄に結びつかない)', () => {
    expect(resolveFieldTarget('connector_config', 'file_system')).toEqual({ kind: 'config-alert' })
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
    expect(resolveFieldTarget(field, 'file_system')).toEqual({ kind: 'unknown' })
  })

  it.each<[string, FieldTarget]>([
    ['connector_config.start_urls', { kind: 'list', list: 'startUrls' }],
    ['connector_config.start_urls[2]', { kind: 'list-row', list: 'startUrls', index: 2 }],
    [
      'connector_config.include_prefixes[0]',
      { kind: 'list-row', list: 'includePrefixes', index: 0 },
    ],
    [
      'connector_config.exclude_prefixes[1]',
      { kind: 'list-row', list: 'excludePrefixes', index: 1 },
    ],
    [
      'connector_config.login_url_prefixes[3]',
      { kind: 'list-row', list: 'loginUrlPrefixes', index: 3 },
    ],
    ['connector_config.request_interval_seconds', { kind: 'field', key: 'requestIntervalSeconds' }],
    ['connector_config.max_pages', { kind: 'field', key: 'maxPages' }],
    ['connector_config', { kind: 'config-alert' }],
    ['schedule_cron', { kind: 'field', key: 'scheduleCron' }],
    // 別の種別の項目・スイッチの項目は、対応する入力欄がない
    ['connector_config.root', { kind: 'unknown' }],
    ['connector_config.include_patterns[0]', { kind: 'unknown' }],
    ['connector_config.obey_robots', { kind: 'unknown' }],
  ])('web の %s', (field, expected) => {
    expect(resolveFieldTarget(field, 'web')).toEqual(expected)
  })

  it('file_system では、web の項目は想定外', () => {
    expect(resolveFieldTarget('connector_config.start_urls[0]', 'file_system')).toEqual({
      kind: 'unknown',
    })
  })

  it('桁あふれして安全な整数にならない添字は、行に結びつけない', () => {
    expect(
      resolveFieldTarget(`connector_config.include_patterns[${'9'.repeat(30)}]`, 'file_system'),
    ).toEqual({
      kind: 'unknown',
    })
  })
})
