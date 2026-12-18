// API の `details.errors[].field`(Admin API のリクエストの項目名)→ フォームの入力欄・行・上部アラート(E 6.4・F 3.5)。
// 1 つの表(関数)に持ち、画面で分岐を散らさない。取得設定の項目は、選択中の種別の表で引く。
//
// - `ttl_days`・`ttl_seconds`: TTL の欄(日・秒のモードによらず 1 つ)。**排他・必須の違反は `field` が両方とも `ttl_days` 固定**で返る(S-D5)
// - `connector_config.include_patterns[2]`: その行。**添字なし**(`connector_config.include_patterns`。件数の超過など)は、その一覧の下(S-E3)
// - `connector_config`(プレフィックスなし。「オブジェクトでない」「未知の項目がある」。特定の入力欄に結びつかない): 上部アラートに Crawler の固定文
// - 表にない `field`(`follow_symlinks`・`obey_robots` などスイッチの項目を含む。画面は送らない・起きない): 上部アラートに「想定外の応答です」+項目名
import type {
  ConfigFieldKey,
  ConnectorType,
  ListKey,
} from '@/admin/features/sources/form/connectors/registry'

export type FieldKey =
  | 'sourceId'
  | 'connectorType'
  | 'description'
  | 'scheduleCron'
  | 'ttl'
  | 'ratioThresholdPercent'
  | 'minDeleteCount'
  | ConfigFieldKey

export type FieldTarget =
  | { kind: 'field'; key: FieldKey }
  | { kind: 'list-row'; list: ListKey; index: number }
  | { kind: 'list'; list: ListKey }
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
}

type ConfigFieldTable = {
  fields: Readonly<Record<string, ConfigFieldKey>>
  lists: Readonly<Record<string, ListKey>>
}

const CONFIG_FIELDS: Readonly<Record<ConnectorType, ConfigFieldTable>> = {
  file_system: {
    fields: { 'connector_config.root': 'root' },
    lists: {
      'connector_config.include_patterns': 'includePatterns',
      'connector_config.exclude_patterns': 'excludePatterns',
    },
  },
  web: {
    fields: {
      'connector_config.request_interval_seconds': 'requestIntervalSeconds',
      'connector_config.max_pages': 'maxPages',
    },
    lists: {
      'connector_config.start_urls': 'startUrls',
      'connector_config.include_prefixes': 'includePrefixes',
      'connector_config.exclude_prefixes': 'excludePrefixes',
      'connector_config.login_url_prefixes': 'loginUrlPrefixes',
    },
  },
}

const LIST_ROW_FIELD = /^(connector_config\.[a-z_]+)\[(\d+)\]$/

function lookup<T>(table: Readonly<Record<string, T>>, field: string): T | undefined {
  return Object.hasOwn(table, field) ? table[field] : undefined
}

export function resolveFieldTarget(field: string, connectorType: ConnectorType): FieldTarget {
  const { fields, lists } = CONFIG_FIELDS[connectorType]

  const key = lookup(TOP_LEVEL_FIELDS, field) ?? lookup(fields, field)
  if (key !== undefined) return { kind: 'field', key }
  const list = lookup(lists, field)
  if (list !== undefined) return { kind: 'list', list }
  if (field === 'connector_config') return { kind: 'config-alert' }

  const row = LIST_ROW_FIELD.exec(field)
  const rowList = lookup(lists, row?.[1] ?? '')
  const index = Number(row?.[2])
  // 桁あふれなどで安全な整数にならない添字は、行に結びつけない
  if (rowList !== undefined && Number.isSafeInteger(index)) {
    return { kind: 'list-row', list: rowList, index }
  }
  return { kind: 'unknown' }
}
