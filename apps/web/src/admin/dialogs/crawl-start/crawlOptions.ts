// DLG-1 の起動オプション(強制削除モード・再書き込みモード)から、ダイアログの水準・色・実行ボタンの文言・無効の理由を決める純関数
// (admin-view 6 章・7.6。DS 4.8 の色の規則: 複数の指定を含むときは最も重い指定に合わせる)。
import type { DialogLevel, Severity } from '@/admin/components/confirm-dialog/dialogLevel'

export type CrawlStartOptions = {
  forceDelete: boolean
  rewriteMode: boolean
}

/** 指定ごとの確認チェック。オンにした指定ごとに置き、すべてチェックするまで実行できない。 */
export type CrawlStartConfirmations = {
  forceDelete: boolean
  rewriteMode: boolean
}

export type CrawlStartAppearance = {
  level: DialogLevel
  severities: Severity[]
  executeLabel: string
  /** 実行できない理由(実行ボタンの下に出す)。実行できるときは null */
  disabledReason: string | null
}

export function crawlStartAppearance(
  options: CrawlStartOptions,
  confirmations: CrawlStartConfirmations,
): CrawlStartAppearance {
  const { forceDelete, rewriteMode } = options
  const severities: Severity[] = [
    ...(forceDelete ? (['danger'] as const) : []),
    ...(rewriteMode ? (['warning'] as const) : []),
  ]
  const unconfirmed =
    (forceDelete && !confirmations.forceDelete) || (rewriteMode && !confirmations.rewriteMode)

  return {
    level: severities.length === 0 ? 'confirm' : 'confirm-warning',
    severities,
    executeLabel: executeLabel(options),
    disabledReason: unconfirmed ? '確認にチェックすると起動できます。' : null,
  }
}

function executeLabel({ forceDelete, rewriteMode }: CrawlStartOptions): string {
  if (forceDelete && rewriteMode) return '強制削除・再書き込みモードで起動'
  if (forceDelete) return '強制削除モードで起動'
  if (rewriteMode) return '再書き込みモードで起動'
  return 'クロールを起動'
}

/** 反映されなかった指定の名前(拒否の注記に使う。admin-view 7.7)。 */
export function optionNames(options: CrawlStartOptions): string[] {
  return [
    ...(options.forceDelete ? ['強制削除モード'] : []),
    ...(options.rewriteMode ? ['再書き込みモード'] : []),
  ]
}
