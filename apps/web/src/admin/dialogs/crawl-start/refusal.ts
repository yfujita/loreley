// DLG-1(クロール起動。EP-06)の拒否・失敗の組み立て(admin-view 7.7・E 6.3。FARC-P-35)。
import type { ErrorDescription } from '@/admin/api'
import { commonFailure, type OperationFailure } from '@/admin/dialogs/operationFailure'

import { optionNames, type CrawlStartOptions } from './crawlOptions'

export function crawlStartFailure(
  description: ErrorDescription,
  context: { sourceId: string; options: CrawlStartOptions },
): OperationFailure {
  return commonFailure(description, {
    sourceId: context.sourceId,
    headline: '起動できませんでした',
    retryVerb: '起動',
    noun: 'クロールの起動',
    maintenanceText:
      'メンテナンスが終わるまでクロールを起動できません。メンテナンスの解除は運用者が行います。解除後にもう一度起動してください。',
    ignoredOptions: optionNames(context.options),
  })
}
