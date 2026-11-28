// DLG-2(データソース削除)と削除の再実行(EP-05)の拒否・失敗の組み立て(admin-view 7.7・E 6.3)。
import type { ErrorDescription } from '@/admin/api'
import { commonFailure, type OperationFailure } from '@/admin/dialogs/operationFailure'

export function sourceDeleteFailure(
  description: ErrorDescription,
  context: { sourceId: string },
): OperationFailure {
  return commonFailure(description, {
    sourceId: context.sourceId,
    headline: '削除を受け付けられませんでした',
    retryVerb: '実行',
    noun: 'データソースの削除',
    maintenanceText:
      'メンテナンスが終わるまで削除を受け付けられません。メンテナンスの解除は運用者が行います。解除後にもう一度実行してください。',
  })
}
