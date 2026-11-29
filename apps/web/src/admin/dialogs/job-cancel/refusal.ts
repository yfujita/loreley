// DLG-3(ジョブの取消。EP-07)の拒否・失敗の組み立て(jobs 2.10・E 6.3・6.5)。
// 409 `job_already_finished` は成功扱い(`useOperationDialog` が `onAlreadyDone` へ渡す。ここには来ない)。
import type { ErrorDescription } from '@/admin/api'
import { commonFailure, type OperationFailure } from '@/admin/dialogs/operationFailure'
import { findStatusEntry } from '@/shared/ui/statusMaps'

const HEADLINE = '取消を要求できませんでした'

/** すでに終端だったジョブの取消(409 `job_already_finished`)を成功として伝えるスナックバーの文言(AF-P-2)。 */
export function alreadyFinishedNotice(finishedStatus: string | null): string {
  const label = finishedStatus === null ? undefined : findStatusEntry('job', finishedStatus)?.label
  return label === undefined
    ? 'ジョブはすでに終了しています'
    : `ジョブはすでに終了しています(状態: ${label})`
}

export function jobCancelFailure(
  description: ErrorDescription,
  context: { sourceId: string },
): OperationFailure {
  if (!description.outcomeUnknown) {
    switch (description.diagnostic.code) {
      case 'job_not_found':
        return {
          variant: 'error',
          title: `${HEADLINE}: ジョブが見つかりません`,
          paragraphs: [
            {
              strong: null,
              text: 'ジョブの記録がなくなっています。一覧を更新して確認してください。',
            },
          ],
          existingJob: null,
          actions: [{ kind: 'reload', label: '一覧を更新' }],
          diagnostic: null,
          canRetry: false,
        }
      case 'job_not_cancellable':
        // 画面の「取消できる」の判断が実態とずれていた(状態が変わった)。取消できる状態に戻ることはないので、再試行は出さない。
        return {
          variant: 'error',
          title: `${HEADLINE}: 取消できない状態です`,
          paragraphs: [
            {
              strong: null,
              text: 'ジョブの状態が変わった可能性があります。一覧を更新して、最新の状態を確認してください。',
            },
          ],
          existingJob: null,
          actions: [{ kind: 'reload', label: '一覧を更新' }],
          diagnostic: null,
          canRetry: false,
        }
    }
  }
  return commonFailure(description, {
    sourceId: context.sourceId,
    headline: HEADLINE,
    retryVerb: '取消',
    noun: 'ジョブの取消',
    maintenanceText:
      'メンテナンスが終わるまで取消を受け付けられません。メンテナンスの解除は運用者が行います。解除後にもう一度実行してください。',
  })
}
