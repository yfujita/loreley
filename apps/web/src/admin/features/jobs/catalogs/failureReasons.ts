// J2 の失敗アラート(jobs 2.5)の「次の行動」。見出しは S2 の「直近のジョブ」と共有する `lib/failureReasons.ts`。
// コードの名称は上流設計の案(CA-P-10)。未知のコードは、見出しを「失敗しました(コード)」にして、次の行動は出さない(B 5.2)。
import { failureReasonHeadline } from '@/admin/lib/failureReasons'

/** 次の行動の文言と、導く先の画面(あれば)。 */
export type FailureAdvice = {
  text: string
  /** `source-edit`=設定の確認(S4)、`documents`=文書の確認(X1) */
  link: 'source-edit' | 'documents' | null
}

/**
 * 「再実行」は最初から始まり、中断したクロールの途中の状態を破棄する。再開できる失敗には、再開の指定ができる操作を添えて案内する。
 */
export const RESUME_ADVICE =
  '途中から再開するには、データソースの「クロール起動」で再開を指定してください。'

type FailureAdviceEntry = FailureAdvice & {
  /**
   * 中断したクロールが途中から再開できる理由(crawl-state 2.2.1 の「再開できない終わり方」以外)。
   * `config_invalid` は、設定を直すと指定が変わって最初からになるため、付けない。
   */
  resumable?: true
  /**
   * 「再実行」の操作を出さないとき(新しいジョブがある・ロックが残っている・データソースがない、など)に使う文。
   * 操作がないのに「再実行してください」と案内しない。再実行に触れない文は省略(`text` を使う)。再実行しか案内がないときは null(案内なし)。
   */
  withoutRerun?: string | null
}

const FAILURE_ADVICE: Readonly<Record<string, FailureAdviceEntry>> = {
  config_invalid: { text: '設定を確認してください。', link: 'source-edit' },
  enumeration_failed: {
    text: '取得元の設定とアクセスを確認してから、再実行してください。',
    withoutRerun: '取得元の設定とアクセスを確認してください。',
    link: 'source-edit',
    resumable: true,
  },
  indexer_unavailable: {
    text: 'しばらくしてから再実行してください。',
    withoutRerun: null,
    link: null,
    resumable: true,
  },
  indexer_rejected: {
    text: '詳細を確認し、管理者に連絡してください。',
    link: null,
    resumable: true,
  },
  external_id_collision: { text: '取得元の文書名を確認してください。', link: null },
  enumeration_too_large: { text: 'データソースの範囲を見直してください。', link: null },
  skip_limit_exceeded: {
    text: '文書の確認で原因を解消してから、再実行してください。',
    withoutRerun: '文書の確認で原因を解消してください。',
    link: 'documents',
    resumable: true,
  },
  conflict_unresolved: {
    text: '再実行してください。',
    withoutRerun: null,
    link: null,
    resumable: true,
  },
  lock_lost: { text: '再実行してください。', withoutRerun: null, link: null, resumable: true },
  document_id_mismatch: { text: '管理者に連絡してください。', link: null },
  maintenance: {
    text: 'メンテナンスの解除後に、再実行してください。',
    withoutRerun: null,
    link: null,
    resumable: true,
  },
  finish_notice_failed: { text: '削除結果を確認してください。', link: null, resumable: true },
  // 件数の確認の失敗(再開できない)も同じコードになり、画面では区別できない。再開を指定しても最初から始まるだけなので案内する。
  internal_error: {
    text: '時間をおいて、再実行してください。',
    withoutRerun: null,
    link: null,
    resumable: true,
  },
  store_unavailable: {
    text: '時間をおいて、再実行してください。',
    withoutRerun: null,
    link: null,
    resumable: true,
  },
  crawler_restart: {
    text: '再実行してください。',
    withoutRerun: null,
    link: null,
    resumable: true,
  },
  lock_released: { text: '再実行してください。', withoutRerun: null, link: null, resumable: true },
}

export type FailureDescription = {
  title: string
  /** `failure_detail`(Crawler が切り詰め・エスケープ済みの説明)。なければ null */
  detail: string | null
  advice: FailureAdvice | null
  /** 途中から再開する方法の案内(`RESUME_ADVICE`)。再開できない理由、再実行の操作が出ていないときは null */
  resumeAdvice: string | null
}

function findEntry(reason: string | null): FailureAdviceEntry | undefined {
  if (reason === null || !Object.hasOwn(FAILURE_ADVICE, reason)) return undefined
  return FAILURE_ADVICE[reason]
}

function adviceFor(
  entry: FailureAdviceEntry | undefined,
  rerunOffered: boolean,
): FailureAdvice | null {
  if (entry === undefined) return null
  if (rerunOffered || entry.withoutRerun === undefined)
    return { text: entry.text, link: entry.link }
  return entry.withoutRerun === null ? null : { text: entry.withoutRerun, link: entry.link }
}

/**
 * クロールのジョブの失敗の見出し・詳細・次の行動。
 * `rerunOffered`: 画面に「再実行」の操作が出ている(有効)か。出ていないときは、再実行を案内しない文にする。
 */
export function describeFailure(
  reason: string | null,
  detail: string | null,
  options: { rerunOffered: boolean },
): FailureDescription {
  const hasDetail = detail !== null && detail !== ''
  const entry = findEntry(reason)
  const offersResume = entry?.resumable === true && options.rerunOffered
  return {
    title: failureReasonHeadline(reason) ?? '失敗しました',
    detail: hasDetail ? detail : null,
    advice: adviceFor(entry, options.rerunOffered),
    resumeAdvice: offersResume ? RESUME_ADVICE : null,
  }
}
