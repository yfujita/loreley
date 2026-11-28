// フォームの入力欄の `id`(エラー要約のリンク先・`data-testid`)。画面仕様 2.7 の `data-testid` と同じ名前にする。
import type { PatternListKey } from '@/admin/features/sources/form/connectors/fileSystem'

export const FORM_FIELD_IDS = {
  sourceId: 'source-form-source-id',
  connectorType: 'source-form-connector-type',
  root: 'source-form-root',
  scheduleCron: 'source-form-schedule-cron',
  ttl: 'source-form-ttl',
  ratioThresholdPercent: 'source-form-ratio-threshold',
  minDeleteCount: 'source-form-min-delete-count',
  /** 「詳細な取得設定」(折りたたみ) */
  configDetails: 'source-form-config-details',
} as const

const PATTERN_LIST_IDS: Readonly<Record<PatternListKey, string>> = {
  includePatterns: 'source-form-include-patterns',
  excludePatterns: 'source-form-exclude-patterns',
}

/** パターン一覧の `id`(一覧のコンテナ・各行・追加ボタンの接頭辞)。 */
export function patternListId(list: PatternListKey): string {
  return PATTERN_LIST_IDS[list]
}

/** `i` 行目(0 起点)の入力欄の `id`。 */
export function patternRowId(list: PatternListKey, index: number): string {
  return `${PATTERN_LIST_IDS[list]}-${index}`
}

/** 追加ボタンの `id`。添字のない配列のエラーの要約リンクの行き先(画面仕様 2.3.2)。 */
export function patternAddId(list: PatternListKey): string {
  return `${PATTERN_LIST_IDS[list]}-add`
}
