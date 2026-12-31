// DLG-1 の起動オプション(途中から再開・強制削除モード・再書き込みモード)と、そこからダイアログの水準・色・実行ボタンの文言・無効の理由を決める純関数
// (admin-view 6 章・7.6。DS 4.8 の色の規則: 複数の指定を含むときは最も重い指定に合わせる)。
import type { DialogLevel, Severity } from '@/shared/ui/confirm-dialog/dialogLevel'

export type CrawlStartOptions = {
  /** 中断したクロールの再開。データを消さず負荷も増やさないので、水準・色・確認には影響させない(sources v0.9) */
  resumeIfAvailable: boolean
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

/** 水準・色・確認・実行ボタンの文言を決める指定。 */
type DestructiveOptions = Pick<CrawlStartOptions, 'forceDelete' | 'rewriteMode'>

export function crawlStartAppearance(
  options: DestructiveOptions,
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

function executeLabel({ forceDelete, rewriteMode }: DestructiveOptions): string {
  if (forceDelete && rewriteMode) return '強制削除・再書き込みモードで起動'
  if (forceDelete) return '強制削除モードで起動'
  if (rewriteMode) return '再書き込みモードで起動'
  return 'クロールを起動'
}

/**
 * 起動オプションの表示文言(DLG-1 と DLG-4 が共有。DLG-4 は「S1 の DLG-1 と同じ文言」で指定とその影響を示す。jobs 2.10)。
 * `tone` は影響の警告枠の色(強制削除=赤、再書き込み=琥珀)。
 */
export const CRAWL_OPTION_TEXTS = {
  resumeIfAvailable: {
    title: '中断したクロールがあれば途中から再開する',
    description:
      '前回と設定や起動オプションが違うとき、または中断したクロールがないときは、最初から始めます。オフのまま起動すると、中断したクロールの途中の状態は破棄されます。',
  },
  forceDelete: {
    title: '強制削除モード',
    description: '削除の割合ルール・最小件数ルールを無視して削除します。',
    tone: 'error',
    consequenceTitle: '次のようになります',
    consequences: [
      '削除対象が割合のしきい値を超えていても削除されます。',
      'TTL が経過した文書だけが対象です。経過していない文書は消えません。',
      '削除された文書は検索から消え、元に戻せません。',
    ],
    confirmLabel: '割合ルールを無視して削除されることを理解しました',
  },
  rewriteMode: {
    title: '再書き込みモード',
    description: '差分チェックをせず、全文書を再書き込みします。',
    tone: 'warning',
    consequenceTitle: '実行前に確認してください',
    consequences: [
      '全文書を書き直すため、時間がかかります。削除の判断には影響しません。',
      '要約を有効にしている場合は、全文書が「要約未生成」に戻ります。実行前に Indexer の要約生成を止め、終えておく必要があります(手順は Indexer の運用手順)。',
    ],
    confirmLabel: '上記を確認しました',
  },
} as const

/** 反映されなかった指定の名前(拒否の注記に使う。admin-view 7.7)。 */
export function optionNames(options: CrawlStartOptions): string[] {
  return [
    ...(options.resumeIfAvailable ? ['途中からの再開'] : []),
    ...(options.forceDelete ? ['強制削除モード'] : []),
    ...(options.rewriteMode ? ['再書き込みモード'] : []),
  ]
}
