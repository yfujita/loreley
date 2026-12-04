// S1 の行モデル(`SourceListItem` → 表示用。F 3.9)。取得失敗(行の `unavailable`)・未実行・読めない値を区別し、
// 操作は `sourceActions` の表から引く。**`status=null` の行は「削除中」と判定せず**、状態は「—」+読み取れません(FARC-P-36)。
//
// `last_completed_at`・`connector_type` は S1 では使わない(使う画面仕様がない。要件にない追加をしない)。
import type { JobBrief, SourceListItem } from '@/admin/api'
import type { ActionSpec } from '@/admin/lib/actions'
import { expectedFor } from '@/admin/lib/expectedFields'
import { rowCell, UNAVAILABLE_PATH, type CellState } from '@/admin/lib/unavailable'

import {
  rowPrimaryActionId,
  sourceActions,
  type SourceActionId,
  type SourceActionState,
} from '@/admin/features/sources/sourceActions'
import { lastCrawlView, type LastCrawlView } from './lastCrawl'

export type RowDeletion = {
  /** 補足文(削除ジョブの状態) */
  note: string
  /** 操作が出ない行の、読み上げ用の説明 */
  hasActions: boolean
}

export type SourceRow = {
  sourceId: string
  scheduleCron: string | null
  /** 並べ替えのキー(取得できない行は null) */
  documentCount: number | null
  documentCountCell: CellState<number>
  /** 状態の列。`status=null` は読み取れない値として、タグを出さない */
  statusUnreadable: boolean
  isDeleting: boolean
  lastCrawl: LastCrawlView
  /** 削除中の行の補足 */
  deletion: RowDeletion | null
  /** 削除ジョブの ID(「削除を再実行」が `rerun_of` で送る)。取得できない行・削除ジョブがない行は null */
  deleteJobId: string | null
  actions: readonly ActionSpec[]
  primaryActionId: SourceActionId | null
}

function deleteJobCell(item: SourceListItem): CellState<JobBrief> {
  return rowCell(item, UNAVAILABLE_PATH.sourceRow.deleteJob, item.delete_job, { expected: false })
}

export function toSourceRow(item: SourceListItem): SourceRow {
  const status = item.status
  const isDeleting = status === 'deleting'
  const deleteJob = deleteJobCell(item)
  const deleteJobFailed = deleteJob.kind === 'value' && deleteJob.value.status === 'failed'
  const actionState: SourceActionState = { status, deleteJobFailed }
  const actions = sourceActions(actionState)
  const statusCell = rowCell(item, 'status', status, expectedFor('sourceListRow', 'status'))

  return {
    sourceId: item.source_id,
    scheduleCron: item.schedule_cron,
    documentCount: item.document_count,
    documentCountCell: rowCell(
      item,
      UNAVAILABLE_PATH.sourceRow.documentCount,
      item.document_count,
      {
        expected: false,
      },
    ),
    statusUnreadable: statusCell.kind === 'unreadable',
    isDeleting,
    lastCrawl: lastCrawlView(
      rowCell(item, UNAVAILABLE_PATH.sourceRow.lastCrawl, item.last_crawl, { expected: false }),
    ),
    deletion: isDeleting ? deletionNote(deleteJob, deleteJobFailed, actions) : null,
    deleteJobId: deleteJob.kind === 'value' ? deleteJob.value.job_id : null,
    actions,
    primaryActionId: rowPrimaryActionId(actionState),
  }
}

function deletionNote(
  deleteJob: CellState<JobBrief>,
  failed: boolean,
  actions: readonly ActionSpec[],
): RowDeletion {
  const hasActions = actions.some((action) => action.visible)
  if (failed) return { note: '削除ジョブが失敗しました', hasActions }
  if (deleteJob.kind === 'unavailable')
    return { note: '削除ジョブの状態を取得できません', hasActions }
  return { note: '削除ジョブの完了を待ってください', hasActions }
}
