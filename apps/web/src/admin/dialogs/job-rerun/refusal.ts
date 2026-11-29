// DLG-4(失敗したクロールの再実行。EP-06)の拒否・失敗の組み立て(jobs 2.10・admin-view 7.7・E 6.3)。
// 起動(DLG-1)と同じ EP-06 なので、拒否の組み立ては共通。違いは見出しの動詞と、指定が反映されなかったときの注記(引き継ぐ指定)。
import type { ErrorDescription } from '@/admin/api'
import { optionNames, type CrawlStartOptions } from '@/admin/dialogs/crawl-start/crawlOptions'
import { commonFailure, type OperationFailure } from '@/admin/dialogs/operationFailure'

export function jobRerunFailure(
  description: ErrorDescription,
  context: { sourceId: string; options: CrawlStartOptions },
): OperationFailure {
  return commonFailure(description, {
    sourceId: context.sourceId,
    headline: '再実行できませんでした',
    retryVerb: '再実行',
    noun: 'クロールの再実行',
    maintenanceText:
      'メンテナンスが終わるまでクロールを起動できません。メンテナンスの解除は運用者が行います。解除後にもう一度再実行してください。',
    ignoredOptions: optionNames(context.options),
  })
}
