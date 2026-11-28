// DLG-5(ロック解放。EP-08)の失敗の組み立て(sources 1.5・E 6.3)。
import type { ErrorDescription } from '@/admin/api'
import {
  commonFailure,
  releaseInUseFailure,
  type FailureContext,
  type OperationFailure,
} from '@/admin/dialogs/operationFailure'

export function lockReleaseFailure(
  description: ErrorDescription,
  context: { sourceId: string },
): OperationFailure {
  const failureContext: FailureContext = {
    sourceId: context.sourceId,
    headline: '解放できませんでした',
    retryVerb: '実行',
    noun: 'ロックの解放',
    maintenanceText: 'メンテナンス中です。',
  }
  // 409 `lock_in_use`: リース期限内のジョブ・取得直後は解放できない(理由と次の行動を示す)。それ以外は共通の扱い。
  return description.diagnostic.code === 'lock_in_use' && !description.outcomeUnknown
    ? releaseInUseFailure(description, failureContext)
    : commonFailure(description, failureContext)
}

/**
 * EP-08 が 200 で `released=false` を返したとき(ロック文書がなく、解放するものがなかった)。成功の文言にしない(E 6.3)。
 * ダイアログは閉じず、info のアラートで示す。状態を確認できるよう、`releaseLock` の invalidate が再取得させる。
 */
export function nothingToReleaseNotice(sourceId: string): OperationFailure {
  return {
    variant: 'info',
    title: '解放するロックがありませんでした',
    paragraphs: [
      {
        strong: null,
        text: 'ロックはすでに解放されたか、残っていませんでした。最新の状態を確認してください。',
      },
    ],
    existingJob: null,
    actions: [{ kind: 'source', sourceId, label: 'データソースの詳細を確認' }],
    diagnostic: null,
    canRetry: false,
  }
}
