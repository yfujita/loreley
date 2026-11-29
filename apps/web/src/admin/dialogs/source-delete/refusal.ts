// DLG-2(データソース削除)と削除の再実行(EP-05)の拒否・失敗の組み立て(admin-view 7.7・E 6.3)。
import { describeError, type ErrorDescription, type SourceDetailResponse } from '@/admin/api'
import {
  commonFailure,
  stateChangedFailure,
  stateUnverifiedFailure,
  type OperationFailure,
} from '@/admin/dialogs/operationFailure'
import { isFailedDeleteJobOfSource } from '@/admin/lib/deleteRerun'

const HEADLINE = '削除を受け付けられませんでした'

export function sourceDeleteFailure(
  description: ErrorDescription,
  context: { sourceId: string },
): OperationFailure {
  return commonFailure(description, {
    sourceId: context.sourceId,
    headline: HEADLINE,
    retryVerb: '実行',
    noun: 'データソースの削除',
    maintenanceText:
      'メンテナンスが終わるまで削除を受け付けられません。メンテナンスの解除は運用者が行います。解除後にもう一度実行してください。',
  })
}

/**
 * J2 から開いた「削除を再実行」の実行直前に取り直した、現在のデータソース(EP-02)から、送ってよいかを決める。
 * 削除中で、削除ジョブがこのジョブ(`jobId`)かつ失敗しているときだけ送る(J2 の出し分けと同じ判定)。
 * 古い削除ジョブの J2 から、再登録されたデータソースを削除してしまわないための確認。
 */
export function deleteRerunPrecheckFailure(
  latest: Pick<SourceDetailResponse, 'status' | 'delete_job'>,
  context: { sourceId: string; jobId: string },
): OperationFailure | null {
  if (isFailedDeleteJobOfSource(latest, context.jobId)) return null
  return stateChangedFailure(
    {
      headline: HEADLINE,
      reason:
        'データソースの現在の状態では、このジョブの削除を再実行できません。削除中でない、または別の削除ジョブが記録されています。',
    },
    [{ kind: 'source', sourceId: context.sourceId, label: 'データソースの詳細で確認' }],
  )
}

/** 現在のデータソースの取得に失敗したとき。404(データソースがない)は削除済み、それ以外は送らず再試行できる。 */
export function deleteRerunPrecheckFetchFailure(thrown: unknown): OperationFailure {
  const description = describeError(thrown, { operation: 'read' })
  if (description.notFound) {
    return stateChangedFailure({
      headline: HEADLINE,
      reason: 'データソースは既に削除されています。',
    })
  }
  return stateUnverifiedFailure({ headline: HEADLINE })
}
