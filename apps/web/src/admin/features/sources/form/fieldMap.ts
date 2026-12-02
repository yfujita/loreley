// API の `details.errors[].field`(Admin API のリクエストの項目名)→ フォームの入力欄・行・上部アラート(E 6.4・F 3.5)。
// 1 つの表(関数)に持ち、画面で分岐を散らさない。
//
// - `ttl_days`・`ttl_seconds`: TTL の欄(日・秒のモードによらず 1 つ)。**排他・必須の違反は `field` が両方とも `ttl_days` 固定**で返る(S-D5)
// - `connector_config.include_patterns[2]`: その行。**添字なし**(`connector_config.include_patterns`。100 件超)は、その一覧の下(S-E3)
// - `connector_config`(プレフィックスなし。「オブジェクトでない」「未知の項目がある」。特定の入力欄に結びつかない): 上部アラートに Crawler の固定文
// - 表にない `field`(`follow_symlinks` などスイッチの項目を含む。画面は送らない・起きない): 上部アラートに「想定外の応答です」+項目名
import type { PatternListKey } from '@/admin/features/sources/form/connectors/fileSystem'

export type FieldKey =
  | 'sourceId'
  | 'connectorType'
  | 'description'
  | 'root'
  | 'scheduleCron'
  | 'ttl'
  | 'ratioThresholdPercent'
  | 'minDeleteCount'

export type FieldTarget =
  | { kind: 'field'; key: FieldKey }
  | { kind: 'pattern-row'; list: PatternListKey; index: number }
  | { kind: 'pattern-list'; list: PatternListKey }
  // `connector_config` 自身の違反(Crawler の固定文を上部アラートに出す)
  | { kind: 'config-alert' }
  // 表にない `field`(想定外の応答)
  | { kind: 'unknown' }

const TOP_LEVEL_FIELDS: Readonly<Record<string, FieldKey>> = {
  source_id: 'sourceId',
  connector_type: 'connectorType',
  description: 'description',
  schedule_cron: 'scheduleCron',
  ttl_days: 'ttl',
  ttl_seconds: 'ttl',
  ratio_threshold_percent: 'ratioThresholdPercent',
  min_delete_count: 'minDeleteCount',
  'connector_config.root': 'root',
}

const PATTERN_LIST_FIELDS: Readonly<Record<string, PatternListKey>> = {
  'connector_config.include_patterns': 'includePatterns',
  'connector_config.exclude_patterns': 'excludePatterns',
}

const PATTERN_ROW_FIELD = /^(connector_config\.(?:include|exclude)_patterns)\[(\d+)\]$/

export function resolveFieldTarget(field: string): FieldTarget {
  if (Object.hasOwn(TOP_LEVEL_FIELDS, field)) {
    return { kind: 'field', key: TOP_LEVEL_FIELDS[field] as FieldKey }
  }
  if (Object.hasOwn(PATTERN_LIST_FIELDS, field)) {
    return { kind: 'pattern-list', list: PATTERN_LIST_FIELDS[field] as PatternListKey }
  }
  if (field === 'connector_config') return { kind: 'config-alert' }

  const row = PATTERN_ROW_FIELD.exec(field)
  const listField = row?.[1]
  const index = Number(row?.[2])
  if (listField !== undefined && Object.hasOwn(PATTERN_LIST_FIELDS, listField)) {
    // 桁あふれなどで安全な整数にならない添字は、行に結びつけない
    if (Number.isSafeInteger(index)) {
      return { kind: 'pattern-row', list: PATTERN_LIST_FIELDS[listField] as PatternListKey, index }
    }
  }
  return { kind: 'unknown' }
}
