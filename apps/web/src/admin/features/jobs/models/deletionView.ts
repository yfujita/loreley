// J2「削除結果」カードの表示モデル(AF-10。jobs 2.9)。EP-10 の `deletion`(クロールのジョブだけ。ソース削除ジョブは null)を、カードが描く値にする。
//
// - 通常: 削除結果の現在値(`deletion.current`。`loreley-deletions`)の状態で出し分ける(状態名・理由コードは案。未知の値は一般的な文言)
// - 結果未確認・結果不明(`deletion.confirmation` が `unconfirmed`・`unknown`): warning の案内と、Crawler の記録と現在値の 2 行の併記(再確認の操作は置かない)
// - 取得時刻(`deletion.fetched_at`)は、現在値を読めた(`current_state=available`)ときだけ出す。
//   `unavailable`・`not_found` では、実装が「読もうとした時刻」を入れていても、現在値の取得時刻として出さない(J-E10)
import type { Deletion, DeletionCurrent, JobStatus } from '@/admin/api'
import type { KeyValueItem } from '@/admin/components/key-value-list/KeyValueList.vue'
import { formatCount } from '@/shared/lib/number'

import {
  confirmationLabel,
  failedReasonText,
  isDeletionStatus,
  SKIPPED_BY_RATIO_NOTE,
  SKIPPED_BY_RATIO_TEXT,
  type DeletionStatus,
} from '@/admin/features/jobs/catalogs/deletionStatus'

/** 削除結果の現在値の表示(状態タグと、状態ごとの項目)。 */
export type DeletionResultView = {
  /** `StatusTag kind="deletion"` の値。未知の状態・読めない状態は null */
  status: DeletionStatus | null
  /** 状態が読めない・未知のときの表記(タグの代わり) */
  statusFallback: string
  /** 状態の下の項目(理由・しきい値・件数など)。状態は先頭の行として、画面が足す */
  items: KeyValueItem[]
  /** 項目の下の補足 */
  note: string | null
  /** 削除件数(結果未確認・結果不明の併記の現在値に添える)。記録がなければ null */
  deletedCount: number | null
}

export type DeletionCurrentView =
  | { kind: 'result'; result: DeletionResultView; fetchedAt: string | null }
  // 現在値の記録がない(`not_found`)
  | { kind: 'not-found' }
  // 現在値を読めなかった(`unavailable`)
  | { kind: 'unavailable' }

export type DeletionView =
  // クロールが終わっていないので、削除の判断はまだ(「クロールが完了すると…」)
  | { kind: 'waiting' }
  | {
      kind: 'shown'
      /** Crawler の記録(確認結果の区分)が結果未確認・結果不明のときの表記(`結果未確認` / `結果不明`)。それ以外は null */
      recorded: string | null
      current: DeletionCurrentView
    }

function percentText(numerator: number, denominator: number): string {
  return `${(Math.round((numerator / denominator) * 1000) / 10).toFixed(1)} %`
}

function countText(value: number | null): string {
  return value === null ? '—' : `${formatCount(value)} 件`
}

function skippedByRatioItems(
  current: DeletionCurrent,
  settings: Deletion['settings'],
): KeyValueItem[] {
  const { target_count: target, denominator } = current
  const ratio =
    target !== null && denominator !== null && denominator > 0
      ? `${formatCount(target)} 件 / ${formatCount(denominator)} 件(${percentText(target, denominator)})`
      : null
  const threshold = settings?.ratio_threshold_percent
  return [
    { key: 'reason', label: '理由', value: SKIPPED_BY_RATIO_TEXT },
    {
      key: 'threshold',
      label: 'しきい値',
      value: threshold === null || threshold === undefined ? null : `${threshold} %`,
    },
    { key: 'ratio', label: '削除対象 / 削除前の登録文書数', value: ratio },
    { key: 'deleted', label: '削除件数', value: countText(current.deleted_count ?? 0) },
  ]
}

function detailItem(current: DeletionCurrent): KeyValueItem {
  return { key: 'detail', label: '詳細', value: current.reason_detail ?? current.reason }
}

function resultView(current: DeletionCurrent, settings: Deletion['settings']): DeletionResultView {
  const rawStatus = current.status
  if (!isDeletionStatus(rawStatus)) {
    // 未知・読めない状態。タグにせず、コードがあればそのまま添える。
    return {
      status: null,
      statusFallback: rawStatus === null ? '状態を確認できません' : `不明な状態(${rawStatus})`,
      items: [],
      note: null,
      deletedCount: current.deleted_count,
    }
  }
  const base = { status: rawStatus, statusFallback: '', deletedCount: current.deleted_count }
  switch (rawStatus) {
    case 'deleted':
      return {
        ...base,
        items: [{ key: 'deleted', label: '削除件数', value: countText(current.deleted_count) }],
        note: null,
      }
    case 'skipped_by_ratio':
      return { ...base, items: skippedByRatioItems(current, settings), note: SKIPPED_BY_RATIO_NOTE }
    case 'failed': {
      const reason = failedReasonText(current.reason)
      const items: KeyValueItem[] = [{ key: 'reason', label: '理由', value: reason }]
      // `delete_error` は、理由に加えて詳細(削除でのエラーの説明)がある。
      if (current.reason_detail !== null && current.reason_detail !== '') {
        items.push({ key: 'detail', label: '詳細', value: current.reason_detail })
      }
      return { ...base, items, note: null }
    }
    case 'validation_failed':
    case 'discarded':
      return { ...base, items: [detailItem(current)], note: null }
    case 'running':
      return {
        ...base,
        items: [{ key: 'running', label: '状況', value: '削除の判断を実行しています' }],
        note: null,
      }
  }
}

function currentView(deletion: Deletion): DeletionCurrentView {
  if (deletion.current_state === 'unavailable') return { kind: 'unavailable' }
  if (deletion.current_state === 'not_found' || deletion.current === null) {
    return { kind: 'not-found' }
  }
  return {
    kind: 'result',
    result: resultView(deletion.current, deletion.settings),
    fetchedAt: deletion.fetched_at,
  }
}

/** `deletion` が null(ソース削除ジョブ)のときは、カードを出さない(呼び出し側が判断する)。 */
export function deletionView(deletion: Deletion, jobStatus: JobStatus | null): DeletionView {
  const recorded = confirmationLabel(deletion.confirmation)
  const current = currentView(deletion)
  const finished = jobStatus !== 'queued' && jobStatus !== 'running'
  if (recorded === null && current.kind === 'not-found' && !finished) return { kind: 'waiting' }
  return { kind: 'shown', recorded, current }
}
