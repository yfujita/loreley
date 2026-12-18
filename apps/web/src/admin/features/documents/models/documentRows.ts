// X1 の行モデル(EP-11 の 4 つの行型 → 表が描く値。E 5.7・F 3.5・3.9)。
// 行の各項目は、取得できなかった(行の `unavailable`)・値がない・保存値が読めない(値があるはずの項目)を区別する
// セルの状態(`CellState`)にする。「値があるはず」の項目は `expectedFields`(FMOD-U-13)の表で決める。
import type {
  ExtractFailedDocument,
  OversizeDocument,
  SkippedDocument,
  SummaryPendingDocument,
} from '@/admin/api'
import { expectedFor, type ExpectedFieldsKind } from '@/admin/lib/expectedFields'
import { rowCell, UNAVAILABLE_PATH, type CellState } from '@/admin/lib/unavailable'
import { formatCountOrDash } from '@/shared/lib/number'

import { parseSkipReason, skipStageLabel } from '@/admin/features/documents/catalogs/skipReasons'

/** どの行型にも付く、表の行を識別するキー(ページ内の位置から作る。`document_id` は null になりうる)。 */
export type DocumentRowBase = { rowKey: string }

/** 行の 1 項目のセル。`unavailable` のキーは項目名と同じ(行内の相対パス)。 */
function cellOf<TValue>(
  kind: ExpectedFieldsKind,
  doc: { unavailable: SkippedDocument['unavailable'] },
  field: string,
  value: TValue | null | undefined,
): CellState<TValue> {
  return rowCell(doc, field, value, expectedFor(kind, field))
}

/**
 * 更新日時。`null` は「更新日時のない文書」(値がない。DOC-P-1)。キーの欠落・型の違いは、読めない値にする
 * (`null` と区別するために、`cellState` に渡す前に調べる)。
 */
function sourceUpdatedAtCell(
  kind: ExpectedFieldsKind,
  doc: ExtractFailedDocument | SummaryPendingDocument,
): CellState<string> {
  const value = doc.source_updated_at
  if (value !== null && typeof value !== 'string') return { kind: 'unreadable' }
  return cellOf(kind, doc, 'source_updated_at', value)
}

// ---- スキップ(AF-11) ----

export type SkipReasonView =
  /** 理由が読めない */
  | { kind: 'unreadable' }
  | {
      kind: 'value'
      /** 1 行目 */
      summary: string
      /** 2 行目: 「取得段階 · fetch_permission_denied」の前半(段階が読めない・未知のときは null) */
      stageLabel: string | null
      /** 2 行目: 分類名(形が違う理由では null) */
      code: string | null
    }

export type ExistenceKind = 'existing' | 'new' | 'unknown'

export type SkippedRow = DocumentRowBase & {
  externalId: CellState<string>
  reason: SkipReasonView
  /** 「既存」(古い内容で検索に残る)「新規」(検索に未登録)「—」(確認できません) */
  existence: ExistenceKind
  /** 「試行 3 回」(読めないときは「試行 — 回」) */
  attemptsLabel: string
  /** 「連続 5 回」 */
  consecutiveSkipsLabel: string
  firstSkippedAt: CellState<string>
  lastSkippedAt: CellState<string>
  lastJobId: CellState<string>
}

function skipReasonView(doc: SkippedDocument): SkipReasonView {
  const reason = cellOf('skippedDocument', doc, 'reason', doc.reason)
  if (reason.kind !== 'value') return { kind: 'unreadable' }
  const stage = cellOf('skippedDocument', doc, 'stage', doc.stage)
  const parts = parseSkipReason(reason.value)
  return {
    kind: 'value',
    summary: parts.summary,
    stageLabel: stage.kind === 'value' ? skipStageLabel(stage.value) : null,
    code: parts.code,
  }
}

/** `existence` が読めない(`unknown`・行の `unavailable`)とき、または未知の値のときは「確認できません」。 */
function existenceKind(doc: SkippedDocument): ExistenceKind {
  const known = doc.existence === 'existing' || doc.existence === 'new' ? doc.existence : null
  const cell = rowCell(doc, UNAVAILABLE_PATH.documentRow.existence, known, { expected: true })
  return cell.kind === 'value' ? cell.value : 'unknown'
}

export function toSkippedRow(doc: SkippedDocument, rowKey: string): SkippedRow {
  const attempts = cellOf('skippedDocument', doc, 'attempts', doc.attempts)
  const consecutive = cellOf('skippedDocument', doc, 'consecutive_skips', doc.consecutive_skips)
  return {
    rowKey,
    externalId: cellOf('skippedDocument', doc, 'external_id', doc.external_id),
    reason: skipReasonView(doc),
    existence: existenceKind(doc),
    attemptsLabel: `試行 ${formatCountOrDash(attempts.kind === 'value' ? attempts.value : null)} 回`,
    consecutiveSkipsLabel: `連続 ${formatCountOrDash(consecutive.kind === 'value' ? consecutive.value : null)} 回`,
    firstSkippedAt: cellOf('skippedDocument', doc, 'first_skipped_at', doc.first_skipped_at),
    lastSkippedAt: cellOf('skippedDocument', doc, 'last_skipped_at', doc.last_skipped_at),
    lastJobId: cellOf('skippedDocument', doc, 'last_job_id', doc.last_job_id),
  }
}

// ---- 抽出失敗(AF-12)・要約未生成(AF-14) ----

/** タイトルは「なければ null」(画面は「(タイトルなし)」)。空文字も、タイトルがないものとして扱う。 */
function titleOf(title: string | null): string | null {
  if (title === null) return null
  // キーの欠落(undefined)・文字列でない値は、「タイトルなし」にせず想定外の応答にする(アダプタが例外を捕捉する)。
  if (typeof title !== 'string') throw new TypeError('title is not a string')
  return title.trim() === '' ? null : title
}

export type ExtractFailedRow = DocumentRowBase & {
  title: string | null
  externalId: CellState<string>
  mimeType: CellState<string>
  size: CellState<number>
  sourceUpdatedAt: CellState<string>
  lastSeenAt: CellState<string>
}

export function toExtractFailedRow(doc: ExtractFailedDocument, rowKey: string): ExtractFailedRow {
  return {
    rowKey,
    title: titleOf(doc.title),
    externalId: cellOf('extractFailedDocument', doc, 'external_id', doc.external_id),
    mimeType: cellOf('extractFailedDocument', doc, 'mime_type', doc.mime_type),
    size: cellOf('extractFailedDocument', doc, 'size', doc.size),
    sourceUpdatedAt: sourceUpdatedAtCell('extractFailedDocument', doc),
    lastSeenAt: cellOf('extractFailedDocument', doc, 'last_seen_at', doc.last_seen_at),
  }
}

export type SummaryPendingRow = DocumentRowBase & {
  title: string | null
  externalId: CellState<string>
  mimeType: CellState<string>
  sourceUpdatedAt: CellState<string>
  indexedAt: CellState<string>
}

export function toSummaryPendingRow(
  doc: SummaryPendingDocument,
  rowKey: string,
): SummaryPendingRow {
  return {
    rowKey,
    title: titleOf(doc.title),
    externalId: cellOf('summaryPendingDocument', doc, 'external_id', doc.external_id),
    mimeType: cellOf('summaryPendingDocument', doc, 'mime_type', doc.mime_type),
    sourceUpdatedAt: sourceUpdatedAtCell('summaryPendingDocument', doc),
    indexedAt: cellOf('summaryPendingDocument', doc, 'indexed_at', doc.indexed_at),
  }
}

// ---- 原本サイズ超過(AF-13) ----

/** 拒否した側の表示。未知の値は、記録の文字列をそのまま出す。 */
export type DetectedByView =
  { kind: 'crawler' } | { kind: 'indexer' } | { kind: 'other'; text: string }

export type OversizeRow = DocumentRowBase & {
  externalId: CellState<string>
  /** 読めなければ null(値があるはずの項目) */
  detectedBy: DetectedByView | null
  /** 分かる場合だけ。なければ null(「不明」) */
  size: number | null
  firstDetectedAt: CellState<string>
  lastDetectedAt: CellState<string>
  lastJobId: CellState<string>
}

function detectedByView(doc: OversizeDocument): DetectedByView | null {
  const cell = cellOf('oversizeDocument', doc, 'detected_by', doc.detected_by)
  if (cell.kind !== 'value') return null
  const text: string = cell.value
  if (text === 'crawler') return { kind: 'crawler' }
  if (text === 'indexer') return { kind: 'indexer' }
  return { kind: 'other', text }
}

export function toOversizeRow(doc: OversizeDocument, rowKey: string): OversizeRow {
  return {
    rowKey,
    externalId: cellOf('oversizeDocument', doc, 'external_id', doc.external_id),
    detectedBy: detectedByView(doc),
    size: doc.size,
    firstDetectedAt: cellOf('oversizeDocument', doc, 'first_detected_at', doc.first_detected_at),
    lastDetectedAt: cellOf('oversizeDocument', doc, 'last_detected_at', doc.last_detected_at),
    lastJobId: cellOf('oversizeDocument', doc, 'last_job_id', doc.last_job_id),
  }
}
