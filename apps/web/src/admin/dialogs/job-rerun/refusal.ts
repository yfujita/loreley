// DLG-4(失敗したクロールの再実行。EP-06)の拒否・失敗の組み立て(jobs 2.10・admin-view 7.7・E 6.3)。
// 起動(DLG-1)と同じ EP-06 なので、拒否の組み立ては共通。違いは見出しの動詞と、指定が反映されなかったときの注記(引き継ぐ指定)。
import { describeError, type ErrorDescription, type JobDetailResponse } from '@/admin/api'
import { optionNames, type CrawlStartOptions } from '@/admin/dialogs/crawl-start/crawlOptions'
import {
  commonFailure,
  stateChangedFailure,
  stateUnverifiedFailure,
  type OperationFailure,
} from '@/admin/dialogs/operationFailure'
import { rerunBlockedText } from '@/admin/lib/rerunBlockedReason'

import type { RerunFlags } from './rerunOptions'

const HEADLINE = '再実行できませんでした'

export function jobRerunFailure(
  description: ErrorDescription,
  context: { sourceId: string; options: CrawlStartOptions },
): OperationFailure {
  return commonFailure(description, {
    sourceId: context.sourceId,
    headline: HEADLINE,
    retryVerb: '再実行',
    noun: 'クロールの再実行',
    maintenanceText:
      'メンテナンスが終わるまでクロールを起動できません。メンテナンスの解除は運用者が行います。解除後にもう一度再実行してください。',
    ignoredOptions: optionNames(context.options),
  })
}

/**
 * 実行直前に取り直した最新のジョブ(EP-10)から、再実行を送ってよいかを決める。送らないなら理由の表示を返す。
 * `rerunnable` が true でなければ送らない(別のジョブが起動・成功した・ロックが残っている・データソースがない、など)。
 * 再実行は元のジョブの指定を引き継ぐので、ダイアログに表示している指定と最新の記録が食い違うときも送らない。
 */
export function rerunPrecheckFailure(
  latest: Pick<
    JobDetailResponse,
    'rerunnable' | 'rerun_blocked_reason' | 'force_delete' | 'rewrite_mode'
  >,
  shown: RerunFlags,
): OperationFailure | null {
  if (latest.rerunnable !== true) {
    return stateChangedFailure({
      headline: HEADLINE,
      reason: rerunBlockedText(latest.rerun_blocked_reason),
    })
  }
  if (latest.force_delete !== shown.forceDelete || latest.rewrite_mode !== shown.rewriteMode) {
    return stateChangedFailure({
      headline: HEADLINE,
      reason:
        '再実行で引き継ぐ指定が、ジョブの最新の記録と異なります。ジョブの詳細を読み込み直してから、もう一度開いてください。',
    })
  }
  return null
}

/** 最新のジョブの取得に失敗したとき。404(ジョブの記録がない)は状態が変わった扱い、それ以外は送らず再試行できる。 */
export function rerunPrecheckFetchFailure(thrown: unknown): OperationFailure {
  const description = describeError(thrown, { operation: 'read' })
  if (description.notFound) {
    return stateChangedFailure({
      headline: HEADLINE,
      reason: 'ジョブの記録が見つかりません。一覧で確認してください。',
    })
  }
  return stateUnverifiedFailure({ headline: HEADLINE })
}
