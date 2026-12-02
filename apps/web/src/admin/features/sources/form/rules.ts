// フォーム全体の画面の検証(sources 2.3・2.4・E 7.1)。項目ごとの規則は `admin/lib/validation`(純関数)にあり、ここは
// それを項目に当てはめて、エラーの一覧(`SourceFormErrors`)と、エラー要約の項目にする。
import {
  parseMinDeleteCount,
  parseRatioThreshold,
  parseSourceId,
  parseTtl,
  validateDescription,
} from '@/admin/lib/validation/rules'
import { validatePatternList, validateRoot } from '@/admin/lib/validation/patterns'
import type { ErrorSummaryItem } from '@/shared/ui/ErrorSummary.vue'

import type { PatternListKey } from '@/admin/features/sources/form/connectors/fileSystem'
import { FORM_FIELD_IDS, patternAddId, patternRowId } from '@/admin/features/sources/form/fieldIds'
import type {
  PatternListErrors,
  SourceFormErrors,
  SourceFormMode,
  SourceFormValues,
} from '@/admin/features/sources/form/sourceFormModel'

function failureOf(result: { ok: true } | { ok: false; message: string }): string | undefined {
  return result.ok ? undefined : result.message
}

function patternErrors(patterns: readonly string[]): PatternListErrors | undefined {
  const { listMessage, rowMessages } = validatePatternList(patterns)
  const rows: Record<number, string> = {}
  rowMessages.forEach((message, index) => {
    if (message !== null) rows[index] = message
  })
  if (listMessage === null && Object.keys(rows).length === 0) return undefined
  return { ...(listMessage !== null && { list: listMessage }), rows }
}

/**
 * 全項目を検証する(すべて出す。画面は 1 件ずつ直させない)。S4 は識別子・種別を検証しない(読み取り専用)。
 * `schedule_cron` は書式を検証しない(Crawler に任せる。複製しない。E 7.2)。
 */
export const CRON_UNREADABLE_MESSAGE =
  '保存されている cron 式を読めません。cron 式を入力するか、「手動実行のみにする」を選んでください'

export type ValidateOptions = {
  /** 読めない cron のまま、cron 式も「手動実行のみにする」の選択もない(S4。E 7.6)。保存できない */
  requireCron?: boolean
}

export function validateSourceForm(
  values: SourceFormValues,
  mode: SourceFormMode,
  options: ValidateOptions = {},
): SourceFormErrors {
  const errors: SourceFormErrors = {}
  if (mode === 'create') {
    const sourceId = failureOf(parseSourceId(values.sourceId))
    if (sourceId !== undefined) errors.sourceId = sourceId
  }

  const description = validateDescription(values.description)
  if (description !== null) errors.description = description

  const root = validateRoot(values.connectorConfig.root)
  if (root !== null) errors.root = root
  const includePatterns = patternErrors(values.connectorConfig.includePatterns)
  if (includePatterns !== undefined) errors.includePatterns = includePatterns
  const excludePatterns = patternErrors(values.connectorConfig.excludePatterns)
  if (excludePatterns !== undefined) errors.excludePatterns = excludePatterns

  if (options.requireCron === true && values.scheduleCron.trim() === '') {
    errors.scheduleCron = CRON_UNREADABLE_MESSAGE
  }

  const ttl = failureOf(parseTtl(values.ttlValue))
  if (ttl !== undefined) errors.ttl = ttl
  const ratio = failureOf(parseRatioThreshold(values.ratioThresholdPercent))
  if (ratio !== undefined) errors.ratioThresholdPercent = ratio
  const minDeleteCount = failureOf(parseMinDeleteCount(values.minDeleteCount))
  if (minDeleteCount !== undefined) errors.minDeleteCount = minDeleteCount
  return errors
}

const PATTERN_LISTS: readonly PatternListKey[] = ['includePatterns', 'excludePatterns']

/** エラー要約の項目(画面の上から下の順。行・項目のエラーと同じ文言)。 */
export function toSummaryItems(errors: SourceFormErrors): ErrorSummaryItem[] {
  const items: ErrorSummaryItem[] = []
  const add = (fieldId: string, message: string | undefined) => {
    if (message !== undefined) items.push({ fieldId, message })
  }

  add(FORM_FIELD_IDS.sourceId, errors.sourceId)
  add(FORM_FIELD_IDS.connectorType, errors.connectorType)
  add(FORM_FIELD_IDS.description, errors.description)
  add(FORM_FIELD_IDS.root, errors.root)
  for (const list of PATTERN_LISTS) {
    const listErrors = errors[list]
    if (listErrors === undefined) continue
    for (const [index, message] of Object.entries(listErrors.rows)) {
      add(patternRowId(list, Number(index)), message)
    }
    // 添字のない配列のエラーは、追加ボタンへ導く(行ではなく一覧のエラー)
    add(patternAddId(list), listErrors.list)
  }
  add(FORM_FIELD_IDS.scheduleCron, errors.scheduleCron)
  add(FORM_FIELD_IDS.ttl, errors.ttl)
  add(FORM_FIELD_IDS.ratioThresholdPercent, errors.ratioThresholdPercent)
  add(FORM_FIELD_IDS.minDeleteCount, errors.minDeleteCount)
  return items
}

export function hasFormErrors(errors: SourceFormErrors): boolean {
  return toSummaryItems(errors).length > 0
}

const SCALAR_ERROR_KEYS = [
  'sourceId',
  'connectorType',
  'description',
  'root',
  'scheduleCron',
  'ttl',
  'ratioThresholdPercent',
  'minDeleteCount',
] as const

function mergePatternErrors(
  server: PatternListErrors | undefined,
  client: PatternListErrors | undefined,
): PatternListErrors | undefined {
  if (server === undefined && client === undefined) return undefined
  const list = server?.list ?? client?.list
  return { ...(list !== undefined && { list }), rows: { ...client?.rows, ...server?.rows } }
}

/** 項目の下に出すエラー(サーバーのエラーが先。同じ項目なら、サーバーのエラーで置き換える)。エラー要約の元。 */
export function mergeFormErrors(
  server: SourceFormErrors,
  client: SourceFormErrors,
): SourceFormErrors {
  const merged: SourceFormErrors = {}
  for (const key of SCALAR_ERROR_KEYS) {
    const message = server[key] ?? client[key]
    if (message !== undefined) merged[key] = message
  }
  const include = mergePatternErrors(server.includePatterns, client.includePatterns)
  if (include !== undefined) merged.includePatterns = include
  const exclude = mergePatternErrors(server.excludePatterns, client.excludePatterns)
  if (exclude !== undefined) merged.excludePatterns = exclude
  return merged
}
