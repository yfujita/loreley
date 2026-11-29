// J2 の削除結果(jobs 2.9。loreley-deletions 3・3.1)の状態・理由の日本語表記。状態名・理由コードは案。
// 状態は `StatusTag kind="deletion"` の対応表(shared/ui/statusMaps)にある値だけをタグにし、未知の値はタグにしない。
import type { DeletionConfirmation } from '@/admin/api'

const DELETION_STATUSES = [
  'deleted',
  'skipped_by_ratio',
  'failed',
  'validation_failed',
  'discarded',
  'running',
] as const

export type DeletionStatus = (typeof DELETION_STATUSES)[number]

export function isDeletionStatus(value: unknown): value is DeletionStatus {
  return typeof value === 'string' && DELETION_STATUSES.some((status) => status === value)
}

const FAILED_REASONS: Readonly<Record<string, string>> = {
  outcome_failed: 'クロールが失敗したため、削除は行われませんでした。',
  outcome_cancelled: 'クロールが取消されたため、削除は行われませんでした。',
  maintenance: 'メンテナンス中のため、削除は行われませんでした。',
  indexer_restart: 'Indexer の再起動により、削除は行われませんでした。',
  delete_error: '削除でエラーが発生しました。',
}

/** `failed` の理由の文言。未知のコードは、コードを添えた一般的な文言(画面が壊れない)。理由がなければ null。 */
export function failedReasonText(reason: string | null): string | null {
  if (reason === null || reason === '') return null
  return Object.hasOwn(FAILED_REASONS, reason)
    ? (FAILED_REASONS[reason] ?? null)
    : `削除は行われませんでした(理由コード: ${reason})。`
}

export const SKIPPED_BY_RATIO_TEXT =
  '削除対象が割合のしきい値を超えたため、このクロールでは削除しませんでした。'
export const SKIPPED_BY_RATIO_NOTE =
  '承認・却下の操作はありません。削除してよい場合は、データソースの設定を見直して再度クロールします。'

/** Crawler の記録(確認結果の区分)の表示。`confirmed` と確認に入っていないジョブ(null)は出さない。 */
export function confirmationLabel(confirmation: DeletionConfirmation | null): string | null {
  switch (confirmation) {
    case 'unconfirmed':
      return '結果未確認'
    case 'unknown':
      return '結果不明'
    default:
      return null
  }
}
