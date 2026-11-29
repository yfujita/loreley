// J2 の失敗アラート(jobs 2.5)の「次の行動」。見出しは S2 の「直近のジョブ」と共有する `lib/failureReasons.ts`。
// コードの名称は上流設計の案(CA-P-10)。未知のコードは、見出しを「失敗しました(コード)」にして、次の行動は出さない(B 5.2)。
import { failureReasonHeadline } from '@/admin/lib/failureReasons'

/** 次の行動の文言と、導く先の画面(あれば)。 */
export type FailureAdvice = {
  text: string
  /** `source-edit`=設定の確認(S4)、`documents`=文書の確認(X1) */
  link: 'source-edit' | 'documents' | null
}

const FAILURE_ADVICE: Readonly<Record<string, FailureAdvice>> = {
  config_invalid: { text: '設定を確認してください。', link: 'source-edit' },
  enumeration_failed: {
    text: '取得元のパスと共有のマウントを確認してから、再実行してください。',
    link: null,
  },
  indexer_unavailable: { text: 'しばらくしてから再実行してください。', link: null },
  indexer_rejected: { text: '詳細を確認し、管理者に連絡してください。', link: null },
  external_id_collision: { text: '取得元の文書名を確認してください。', link: null },
  enumeration_too_large: { text: 'データソースの範囲を見直してください。', link: null },
  skip_limit_exceeded: {
    text: '文書の確認で原因を解消してから、再実行してください。',
    link: 'documents',
  },
  conflict_unresolved: { text: '再実行してください。', link: null },
  lock_lost: { text: '再実行してください。', link: null },
  document_id_mismatch: { text: '管理者に連絡してください。', link: null },
  maintenance: { text: 'メンテナンスの解除後に、再実行してください。', link: null },
  finish_notice_failed: { text: '削除結果を確認してください。', link: null },
  internal_error: { text: '時間をおいて、再実行してください。', link: null },
  store_unavailable: { text: '時間をおいて、再実行してください。', link: null },
  crawler_restart: { text: '再実行してください。', link: null },
  lock_released: { text: '再実行してください。', link: null },
}

export type FailureDescription = {
  title: string
  /** `failure_detail`(Crawler が切り詰め・エスケープ済みの説明)。なければ null */
  detail: string | null
  advice: FailureAdvice | null
}

/** クロールのジョブの失敗の見出し・詳細・次の行動。 */
export function describeFailure(reason: string | null, detail: string | null): FailureDescription {
  const hasDetail = detail !== null && detail !== ''
  return {
    title: failureReasonHeadline(reason) ?? '失敗しました',
    detail: hasDetail ? detail : null,
    advice:
      reason !== null && Object.hasOwn(FAILURE_ADVICE, reason)
        ? (FAILURE_ADVICE[reason] ?? null)
        : null,
  }
}
