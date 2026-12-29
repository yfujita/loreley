// 失敗の文言のうち、検索の結果とプレビューで同じもの(UI 5.9・6.5)。
import type { SearchErrorKind } from '@/search/lib/errorView'
import { ORIGIN_NOT_ALLOWED_FAILURE, SETUP_INCOMPLETE_FAILURE } from '@/shared/api/entranceFailure'

export type ErrorText = { title: string; message: string }

/** 同じ要求では直らない失敗の見出し。本文は、出す場所ごとに次の行動が違う。 */
export const UNEXPECTED_ERROR_TITLE = '予期しないエラーが発生しました'

/** 再試行で直りうる失敗。 */
export const RETRYABLE_ERROR_TEXTS: Partial<Record<SearchErrorKind, ErrorText>> = {
  unavailable: {
    title: '検索サービスが一時的に利用できません',
    message: 'しばらくしてから再試行してください。',
  },
  setup_incomplete: SETUP_INCOMPLETE_FAILURE,
  unexpected_failure: {
    title: UNEXPECTED_ERROR_TITLE,
    message: '時間をおいて再試行してください。続く場合は管理者に連絡してください。',
  },
  gateway_unreachable: {
    title: 'サーバーに接続できません',
    message: 'しばらくしてから再試行してください。',
  },
  no_response: {
    title: 'サーバーの応答がありません',
    message: 'しばらくしてから再試行してください。',
  },
  network: {
    title: 'サーバーに接続できません',
    message: 'ネットワークの接続を確かめてから、再試行してください。',
  },
}

/** 同じ要求では直らないが、理由を示せる失敗(検索の結果とプレビューで同じ文言)。 */
export const REJECTED_ERROR_TEXTS: Partial<Record<SearchErrorKind, ErrorText>> = {
  origin_not_allowed: ORIGIN_NOT_ALLOWED_FAILURE,
}

/** プレビュー(SEP-02)の失敗の文言。 */
export function describePreviewError(kind: SearchErrorKind): ErrorText {
  if (kind === 'document_not_found') {
    return {
      title: 'この文書は削除されたか、見つかりません',
      message: '検索し直すと、いまの検索結果を確かめられます。',
    }
  }
  return (
    RETRYABLE_ERROR_TEXTS[kind] ??
    REJECTED_ERROR_TEXTS[kind] ?? {
      title: UNEXPECTED_ERROR_TITLE,
      message: 'ダイアログを閉じて、開き直してください。',
    }
  )
}
