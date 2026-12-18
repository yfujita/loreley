// X1 の列の定義(documents 6 章・F 3.5)。タブごとに、列・見出し・揃え・並べ替え・セルの部品・どのレイアウトで出すかを持つ。
// 列の省略(DS 4.3・documents 10 章)は、S1 と同じく viewport 基準(`DocumentsLayout`)で決める。
// - full(1145px 以上)・compact(840〜1144px): 優先度の低い項目を文書の下の補足行へ移す(「回数」「ジョブ」「初回の検出」。compact は「形式」も)
// - stacked(840px 未満): 行を積み、補足行を使わず、ラベル付きで全項目を出す
// 並べ替えできる列は、タブごとに 1 つ(`documentTabs` の `sortKey`)。列の `key` は API の項目名にする(E 5.6)。
import type { Component } from 'vue'

import type { AdminColumn } from '@/admin/components/data-table/tableModel'

import AttemptsCell from '@/admin/features/documents/components/cells/AttemptsCell.vue'
import ByteSizeCell from '@/admin/features/documents/components/cells/ByteSizeCell.vue'
import DateCell from '@/admin/features/documents/components/cells/DateCell.vue'
import DetectedByCell from '@/admin/features/documents/components/cells/DetectedByCell.vue'
import ExistenceCell from '@/admin/features/documents/components/cells/ExistenceCell.vue'
import JobLink from '@/admin/features/documents/components/cells/JobLink.vue'
import OversizeDocumentCell from '@/admin/features/documents/components/cells/OversizeDocumentCell.vue'
import OversizeSizeCell from '@/admin/features/documents/components/cells/OversizeSizeCell.vue'
import SkipReasonCell from '@/admin/features/documents/components/cells/SkipReasonCell.vue'
import SkippedAtCell from '@/admin/features/documents/components/cells/SkippedAtCell.vue'
import SkippedDocumentCell from '@/admin/features/documents/components/cells/SkippedDocumentCell.vue'
import TextCell from '@/admin/features/documents/components/cells/TextCell.vue'
import TitledDocumentCell from '@/admin/features/documents/components/cells/TitledDocumentCell.vue'
import type { DocumentsLayout } from '@/admin/features/documents/documentsLayout'
import type { DocumentTabId } from '@/admin/features/documents/documentTabs'
import type {
  DocumentRowBase,
  ExtractFailedRow,
  OversizeRow,
  SkippedRow,
  SummaryPendingRow,
} from '@/admin/features/documents/models/documentRows'

export type DocumentColumn = {
  /** 列の key。並べ替えできる列は API の項目名(`sort` の値) */
  key: string
  title: string
  /** レイアウトごとの見出し(なければ `title`) */
  titleByLayout?: Partial<Record<DocumentsLayout, string>>
  align?: 'start' | 'end'
  sortable?: boolean
  /** この列を出すレイアウト */
  layouts: readonly DocumentsLayout[]
  /** セルの部品 */
  cell: Component
  /** セルの部品に渡す props(行モデルとレイアウトから作る) */
  cellProps: (row: DocumentRowBase, layout: DocumentsLayout) => Record<string, unknown>
}

type ColumnSpec<TRow extends DocumentRowBase> = Omit<DocumentColumn, 'cellProps'> & {
  cellProps: (row: TRow, layout: DocumentsLayout) => Record<string, unknown>
}

/**
 * 行型つきで列を定義する。表は行型を知らず `DocumentRowBase` で扱うので、行型へ戻す変換をここ 1 か所に閉じ込める
 * (列はそのタブの行だけを受け取る。タブと列の対応は `DOCUMENT_COLUMNS`)。
 */
function column<TRow extends DocumentRowBase>(spec: ColumnSpec<TRow>): DocumentColumn {
  return { ...spec, cellProps: (row, layout) => spec.cellProps(row as TRow, layout) }
}

const ALL: readonly DocumentsLayout[] = ['full', 'compact', 'stacked']
/** 補足行へ移す列(840px 以上では出さず、840px 未満の積み表示で出す) */
const STACKED_ONLY: readonly DocumentsLayout[] = ['stacked']
/** 形式の列(840〜1144px では文書の補足行へ移す) */
const NOT_COMPACT: readonly DocumentsLayout[] = ['full', 'stacked']

const SKIPPED_COLUMNS: readonly DocumentColumn[] = [
  column<SkippedRow>({
    key: 'document',
    title: '文書',
    layouts: ALL,
    cell: SkippedDocumentCell,
    cellProps: (row, layout) => ({ row, layout }),
  }),
  column<SkippedRow>({
    key: 'reason',
    title: '理由',
    layouts: ALL,
    cell: SkipReasonCell,
    cellProps: (row) => ({ row }),
  }),
  column<SkippedRow>({
    key: 'existence',
    title: '既存・新規',
    layouts: ALL,
    cell: ExistenceCell,
    cellProps: (row, layout) => ({ row, layout }),
  }),
  column<SkippedRow>({
    key: 'attempts',
    title: '回数',
    layouts: STACKED_ONLY,
    cell: AttemptsCell,
    cellProps: (row) => ({ row }),
  }),
  column<SkippedRow>({
    key: 'last_skipped_at',
    title: '初回 / 直近',
    titleByLayout: { compact: '直近' },
    sortable: true,
    layouts: ALL,
    cell: SkippedAtCell,
    cellProps: (row, layout) => ({ row, layout }),
  }),
  column<SkippedRow>({
    key: 'last_job_id',
    title: 'ジョブ',
    layouts: STACKED_ONLY,
    cell: JobLink,
    cellProps: (row) => ({ cell: row.lastJobId }),
  }),
]

const EXTRACT_FAILED_COLUMNS: readonly DocumentColumn[] = [
  column<ExtractFailedRow>({
    key: 'document',
    title: '文書',
    layouts: ALL,
    cell: TitledDocumentCell,
    cellProps: (row, layout) => ({
      title: row.title,
      externalId: row.externalId,
      mimeType: row.mimeType,
      layout,
    }),
  }),
  column<ExtractFailedRow>({
    key: 'mime_type',
    title: '形式',
    layouts: NOT_COMPACT,
    cell: TextCell,
    cellProps: (row) => ({ cell: row.mimeType, mono: true }),
  }),
  column<ExtractFailedRow>({
    key: 'size',
    title: 'サイズ',
    align: 'end',
    layouts: ALL,
    cell: ByteSizeCell,
    cellProps: (row) => ({ cell: row.size }),
  }),
  column<ExtractFailedRow>({
    key: 'source_updated_at',
    title: '更新日',
    layouts: ALL,
    cell: DateCell,
    cellProps: (row) => ({ cell: row.sourceUpdatedAt, noneText: 'なし' }),
  }),
  column<ExtractFailedRow>({
    key: 'last_seen_at',
    title: '存在確認日時',
    sortable: true,
    layouts: ALL,
    cell: DateCell,
    cellProps: (row) => ({ cell: row.lastSeenAt }),
  }),
]

const OVERSIZE_COLUMNS: readonly DocumentColumn[] = [
  column<OversizeRow>({
    key: 'document',
    title: '文書',
    layouts: ALL,
    cell: OversizeDocumentCell,
    cellProps: (row, layout) => ({ row, layout }),
  }),
  column<OversizeRow>({
    key: 'detected_by',
    title: '拒否した側',
    layouts: ALL,
    cell: DetectedByCell,
    cellProps: (row) => ({ row }),
  }),
  column<OversizeRow>({
    key: 'size',
    title: '原本のサイズ',
    align: 'end',
    layouts: ALL,
    cell: OversizeSizeCell,
    cellProps: (row) => ({ row }),
  }),
  column<OversizeRow>({
    key: 'first_detected_at',
    title: '初回の検出',
    layouts: STACKED_ONLY,
    cell: DateCell,
    cellProps: (row) => ({ cell: row.firstDetectedAt }),
  }),
  column<OversizeRow>({
    key: 'last_detected_at',
    title: '直近の検出',
    sortable: true,
    layouts: ALL,
    cell: DateCell,
    cellProps: (row) => ({ cell: row.lastDetectedAt }),
  }),
  column<OversizeRow>({
    key: 'last_job_id',
    title: 'ジョブ',
    layouts: STACKED_ONLY,
    cell: JobLink,
    cellProps: (row) => ({ cell: row.lastJobId }),
  }),
]

const SUMMARY_PENDING_COLUMNS: readonly DocumentColumn[] = [
  column<SummaryPendingRow>({
    key: 'document',
    title: '文書',
    layouts: ALL,
    cell: TitledDocumentCell,
    cellProps: (row, layout) => ({
      title: row.title,
      externalId: row.externalId,
      mimeType: row.mimeType,
      layout,
    }),
  }),
  column<SummaryPendingRow>({
    key: 'mime_type',
    title: '形式',
    layouts: NOT_COMPACT,
    cell: TextCell,
    cellProps: (row) => ({ cell: row.mimeType, mono: true }),
  }),
  column<SummaryPendingRow>({
    key: 'source_updated_at',
    title: '更新日',
    layouts: ALL,
    cell: DateCell,
    cellProps: (row) => ({ cell: row.sourceUpdatedAt, noneText: 'なし' }),
  }),
  column<SummaryPendingRow>({
    key: 'indexed_at',
    title: '登録日時',
    sortable: true,
    layouts: ALL,
    cell: DateCell,
    cellProps: (row) => ({ cell: row.indexedAt }),
  }),
]

/** タブごとの列。タブの追加(AF-29)は、ここに行を足す。 */
export const DOCUMENT_COLUMNS: Readonly<Record<DocumentTabId, readonly DocumentColumn[]>> = {
  skipped: SKIPPED_COLUMNS,
  'extract-failed': EXTRACT_FAILED_COLUMNS,
  oversize: OVERSIZE_COLUMNS,
  'summary-pending': SUMMARY_PENDING_COLUMNS,
}

/** そのレイアウトで出す列(表の見出しの形)。 */
export function visibleColumns(
  columns: readonly DocumentColumn[],
  layout: DocumentsLayout,
): DocumentColumn[] {
  return columns.filter((candidate) => candidate.layouts.includes(layout))
}

/** 表の列の定義(見出し)にする。 */
export function toAdminColumns(
  columns: readonly DocumentColumn[],
  layout: DocumentsLayout,
): AdminColumn[] {
  return columns.map(({ key, title, titleByLayout, align, sortable }) => ({
    key,
    title: titleByLayout?.[layout] ?? title,
    ...(align !== undefined && { align }),
    ...(sortable === true && { sortable }),
  }))
}
