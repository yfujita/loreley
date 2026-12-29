// 失敗の分類と文言(CF 4.3・CV 4.6)。サーバーの `message` は画面に出さない。
import type { StreamResult } from '@/chat/api'
import { ORIGIN_NOT_ALLOWED_FAILURE } from '@/shared/api/entranceFailure'

export type FailureKind =
  | 'chat_disabled'
  | 'destination_changed'
  | 'destination_unreadable'
  | 'request_rejected'
  | 'origin_not_allowed'
  | 'too_long'
  | 'search_failed'
  | 'llm_call_limit'
  | 'generation_failed'
  | 'llm_rejected'
  | 'answer_truncated'
  | 'server'
  | 'disconnected'

export type FailedResult = Exclude<StreamResult, { type: 'done' | 'aborted' }>

export const DESTINATION_CHANGED_CODE = 'llm_destination_changed'

// `code` はサーバーから受け取る文字列なので、オブジェクトではなく Map で引く(`constructor` などで、
// 継承した値が返らないように)。
const EVENT_ERROR_KINDS: ReadonlyMap<string, FailureKind> = new Map<string, FailureKind>([
  ['search_failed', 'search_failed'],
  ['llm_call_limit', 'llm_call_limit'],
  ['llm_unavailable', 'generation_failed'],
  ['llm_invalid_response', 'generation_failed'],
  ['llm_rejected', 'llm_rejected'],
  ['context_too_long', 'too_long'],
  ['answer_truncated', 'answer_truncated'],
])

const REQUEST_REJECTION_CODES: ReadonlySet<string> = new Set([
  'invalid_request',
  'origin_not_allowed',
  'host_not_allowed',
])

/** 送り先の変更(409)は、送り先の読み直しの結果で分類が決まるので、ここでは扱わない。 */
export function toFailureKind(result: FailedResult): FailureKind {
  switch (result.type) {
    case 'server':
    case 'disconnected':
      return result.type
    case 'error':
      return EVENT_ERROR_KINDS.get(result.code) ?? 'server'
    case 'rejected': {
      const { status, code } = result
      if (code === 'chat_disabled') return 'chat_disabled'
      if (code === 'origin_not_allowed') return 'origin_not_allowed'
      if (status === 413) return 'too_long'
      const isRequestRejected =
        status === 403 || status === 421 || (code !== null && REQUEST_REJECTION_CODES.has(code))
      return isRequestRejected ? 'request_rejected' : 'server'
    }
  }
}

/** 失敗の後に送り先を読み直すか(CFE 5 章)。設定が変わった可能性のある失敗だけ。 */
export function shouldReloadDestination(result: FailedResult): boolean {
  switch (result.type) {
    case 'server':
    case 'disconnected':
      return true
    case 'error':
      return false
    case 'rejected': {
      const { status, code } = result
      if (status === 413) return false
      return code !== 'chat_disabled' && !(code !== null && REQUEST_REJECTION_CODES.has(code))
    }
  }
}

export type FailureText = {
  title: string
  action: string
  /** 「新しい会話」のボタンを添える */
  offersNewConversation?: boolean
}

export const FAILURE_TEXTS: Record<FailureKind, FailureText> = {
  chat_disabled: {
    title: 'チャットは無効になっています',
    action: '管理者が設定で有効にすると使えます。',
  },
  destination_changed: {
    title: '質問と文書の送り先が変わりました',
    action:
      'この質問は、まだ送り先に送っていません。入力欄の下の送り先を確かめてください。もう一度送信すると、この会話のすべてが新しい送り先に送られます。',
    offersNewConversation: true,
  },
  destination_unreadable: {
    title: '質問と文書の送り先が変わりました',
    action:
      'この質問は、まだ送り先に送っていません。新しい送り先を読み込めませんでした。時間をおいて、もう一度送信してください。',
  },
  request_rejected: {
    title: 'この質問は送れませんでした',
    action: '画面を再読み込みしてください。再読み込みすると、会話は消えます。',
  },
  origin_not_allowed: {
    title: ORIGIN_NOT_ALLOWED_FAILURE.title,
    action: ORIGIN_NOT_ALLOWED_FAILURE.message,
  },
  too_long: {
    title: '会話か、読んだ文書が長すぎます',
    action: '新しい会話を始めるか、質問を絞ってください。',
    offersNewConversation: true,
  },
  search_failed: {
    title: '文書の検索か取得に失敗しました',
    action: '文書があるかどうかは分かりません。時間をおいて、もう一度送信してください。',
  },
  llm_call_limit: {
    title: '調べる回数の上限に達し、回答をまとめられませんでした',
    action: '質問を絞って送信してください。',
  },
  generation_failed: { title: '回答の生成に失敗しました', action: 'もう一度送信してください。' },
  llm_rejected: {
    title: '回答の生成先が要求を受け付けませんでした',
    action: '管理者に、LLM の設定か契約の確認を依頼してください。',
  },
  answer_truncated: {
    title: '回答が長すぎて、途中で終わりました',
    action: '質問を絞って送信してください。',
  },
  server: {
    title: 'サーバーで問題が起きました',
    action: '時間をおいて、もう一度送信してください。',
  },
  disconnected: {
    title: '接続が途中で切れました',
    action: '接続を確かめて、もう一度送信してください。',
  },
}

/** 失敗の下に添える注記(CV 4.6)。 */
export function failureNote(kind: FailureKind, isQuestionRestored: boolean): string {
  if (kind === 'chat_disabled') return ''
  // 送り先の変更は回答を始めていないので、「完了していません」とは言わない。
  const isDestinationFailure = kind === 'destination_changed' || kind === 'destination_unreadable'
  const sentences = [
    isDestinationFailure ? '' : 'この回答は完了していません。出典は確認できていません。',
    'このやり取りは、次の質問に引き継ぎません。',
    isQuestionRestored ? '質問は入力欄に戻してあります。' : '',
  ]
  return sentences.join('')
}
