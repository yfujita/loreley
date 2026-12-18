// J2 の失敗アラート(jobs 2.5)の「次の行動」。見出しは S2 の「直近のジョブ」と共有する `lib/failureReasons.ts`。
// コードの名称は上流設計の案(CA-P-10)。未知のコードは、見出しを「失敗しました(コード)」にして、次の行動は出さない(B 5.2)。
import { failureReasonHeadline } from '@/admin/lib/failureReasons'

/** 次の行動の文言と、導く先の画面(あれば)。 */
export type FailureAdvice = {
  text: string
  /** `source-edit`=設定の確認(S4)、`documents`=文書の確認(X1) */
  link: 'source-edit' | 'documents' | null
}

type FailureAdviceEntry = FailureAdvice & {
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
  },
  indexer_unavailable: {
    text: 'しばらくしてから再実行してください。',
    withoutRerun: null,
    link: null,
  },
  indexer_rejected: { text: '詳細を確認し、管理者に連絡してください。', link: null },
  external_id_collision: { text: '取得元の文書名を確認してください。', link: null },
  enumeration_too_large: { text: 'データソースの範囲を見直してください。', link: null },
  skip_limit_exceeded: {
    text: '文書の確認で原因を解消してから、再実行してください。',
    withoutRerun: '文書の確認で原因を解消してください。',
    link: 'documents',
  },
  conflict_unresolved: { text: '再実行してください。', withoutRerun: null, link: null },
  lock_lost: { text: '再実行してください。', withoutRerun: null, link: null },
  document_id_mismatch: { text: '管理者に連絡してください。', link: null },
  maintenance: {
    text: 'メンテナンスの解除後に、再実行してください。',
    withoutRerun: null,
    link: null,
  },
  finish_notice_failed: { text: '削除結果を確認してください。', link: null },
  internal_error: { text: '時間をおいて、再実行してください。', withoutRerun: null, link: null },
  store_unavailable: { text: '時間をおいて、再実行してください。', withoutRerun: null, link: null },
  crawler_restart: { text: '再実行してください。', withoutRerun: null, link: null },
  lock_released: { text: '再実行してください。', withoutRerun: null, link: null },
}

export type FailureDescription = {
  title: string
  /** `failure_detail`(Crawler が切り詰め・エスケープ済みの説明)。なければ null */
  detail: string | null
  advice: FailureAdvice | null
}

function adviceFor(reason: string | null, rerunOffered: boolean): FailureAdvice | null {
  if (reason === null || !Object.hasOwn(FAILURE_ADVICE, reason)) return null
  const entry = FAILURE_ADVICE[reason]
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
  return {
    title: failureReasonHeadline(reason) ?? '失敗しました',
    detail: hasDetail ? detail : null,
    advice: adviceFor(reason, options.rerunOffered),
  }
}
