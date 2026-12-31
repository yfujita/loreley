// DLG-4 の「引き継ぐ指定」(jobs 2.10・E 7.5・FARC-P-46)。J2 の `force_delete`・`rewrite_mode`(ジョブ記録の受付時の指定)を、
// 読み取り専用で提示し、そのまま `startCrawl`(EP-06)に渡す。**null(記録なし・読めない)は false として送る**(EP-06 の本文は
// null を受けない。破壊的な指定を推測で付けない)。提示では「記録なし(なしとして実行)」と示す。
import {
  crawlStartAppearance,
  type CrawlStartAppearance,
  type CrawlStartOptions,
} from '@/admin/dialogs/crawl-start/crawlOptions'

export type RerunFlags = {
  forceDelete: boolean | null
  rewriteMode: boolean | null
}

/** 引き継ぐ指定の提示(指定ごと)。 */
export type InheritedOption = 'on' | 'off' | 'unrecorded'

export function inheritedOption(value: boolean | null): InheritedOption {
  if (value === null) return 'unrecorded'
  return value ? 'on' : 'off'
}

/** EP-06 に送る指定。null は false。再実行は最初から始めるので、再開は元のジョブの指定にかかわらず false。 */
export function toStartOptions(flags: RerunFlags): CrawlStartOptions {
  return {
    resumeIfAvailable: false,
    forceDelete: flags.forceDelete === true,
    rewriteMode: flags.rewriteMode === true,
  }
}

export type RerunAppearance = CrawlStartAppearance

/**
 * ダイアログの水準・色・実行ボタンの文言・無効の理由。指定がどちらも「なし」(null を含む)なら、確認チェックなしの要確認・標準。強制削除・再書き込みがあるときは警告つきで、確認チェックまで実行できない(最も重い指定の色)。
 */
export function rerunAppearance(flags: RerunFlags, confirmed: boolean): RerunAppearance {
  const options = toStartOptions(flags)
  // 確認チェックは 1 つ(「引き継がれる指定とその影響を確認しました」)。指定ごとの確認として渡す。
  const base = crawlStartAppearance(options, { forceDelete: confirmed, rewriteMode: confirmed })
  return {
    ...base,
    // 指定の有無によらず「同じ指定で再実行」(jobs 2.10。「なし」の指定も引き継ぐ)。
    executeLabel: '同じ指定で再実行',
    disabledReason: base.disabledReason === null ? null : '確認にチェックすると再実行できます。',
  }
}
