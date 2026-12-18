// フォームの入力欄の `id`(エラー要約のリンク先・`data-testid`)。画面仕様 2.7 の `data-testid` と同じ名前にする。
import { FILE_SYSTEM_FIELDS } from '@/admin/features/sources/form/connectors/fileSystem'
import type { ConfigKey, ListKey } from '@/admin/features/sources/form/connectors/registry'
import { WEB_FIELDS } from '@/admin/features/sources/form/connectors/web'

export const FORM_FIELD_IDS = {
  sourceId: 'source-form-source-id',
  connectorType: 'source-form-connector-type',
  description: 'source-form-description',
  root: FILE_SYSTEM_FIELDS.root.testid,
  requestIntervalSeconds: WEB_FIELDS.requestIntervalSeconds.testid,
  maxPages: WEB_FIELDS.maxPages.testid,
  scheduleCron: 'source-form-schedule-cron',
  ttl: 'source-form-ttl',
  ratioThresholdPercent: 'source-form-ratio-threshold',
  minDeleteCount: 'source-form-min-delete-count',
  /** 「詳細な取得設定」(折りたたみ) */
  configDetails: 'source-form-config-details',
} as const

const LIST_IDS: Readonly<Record<ListKey, string>> = {
  includePatterns: FILE_SYSTEM_FIELDS.includePatterns.testid,
  excludePatterns: FILE_SYSTEM_FIELDS.excludePatterns.testid,
  startUrls: WEB_FIELDS.startUrls.testid,
  includePrefixes: WEB_FIELDS.includePrefixes.testid,
  excludePrefixes: WEB_FIELDS.excludePrefixes.testid,
  loginUrlPrefixes: WEB_FIELDS.loginUrlPrefixes.testid,
}

export function isListKey(key: ConfigKey): key is ListKey {
  return Object.hasOwn(LIST_IDS, key)
}

/** 項目の `id`(一覧の項目は、行と追加ボタンの `id` の接頭辞)。 */
export function configFieldId(key: ConfigKey): string {
  return isListKey(key) ? LIST_IDS[key] : FORM_FIELD_IDS[key]
}

/** `i` 行目(0 起点)の入力欄の `id`。 */
export function listRowId(list: ListKey, index: number): string {
  return `${LIST_IDS[list]}-${index}`
}

/** 追加ボタンの `id`。添字のない配列のエラーの要約リンクの行き先(画面仕様 2.3.2)。 */
export function listAddId(list: ListKey): string {
  return `${LIST_IDS[list]}-add`
}
