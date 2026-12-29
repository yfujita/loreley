// `/account/` の画面の、失敗の文言(認証の画面仕様 1.3)。サーバーの `message` は画面に出さない。
import type { AuthApiError } from '@/account/api'

export type Notice = {
  type: 'error' | 'warning'
  title: string
  message?: string
  /** 診断の補助文字 */
  note?: string
}

const CONNECTION_NOTICE: Notice = {
  type: 'error',
  title: 'サーバーに接続できません',
  message: 'しばらくしてから、もう一度お試しください。',
}

/** サーバーに届いたか分からない失敗(接続できない・時間切れ・プロキシの 5xx)と、`unavailable`。 */
export function isOutcomeUnknown(error: AuthApiError): boolean {
  switch (error.kind) {
    case 'network':
    case 'timeout':
    case 'invalid_response':
      return true
    case 'api':
      return error.code === 'unavailable'
  }
}

export function describeFailure(error: AuthApiError): Notice {
  if (error.kind === 'api') {
    if (error.code === 'unavailable') return CONNECTION_NOTICE
    if (error.code === 'setup_incomplete') {
      return {
        type: 'warning',
        title: '初期設定が完了していません',
        message:
          '起動の直後は、少し待ってからお試しください。解消しない場合は、管理者が api コンテナのログを確認してください。',
      }
    }
    if (error.code === 'origin_not_allowed') {
      return {
        type: 'error',
        title: 'この URL からは操作できません',
        message: '管理者から案内された URL で開いてください。',
      }
    }
  }
  const isGatewayFailure =
    error.kind === 'invalid_response' && [502, 503, 504].includes(error.status ?? 0)
  if (error.kind === 'network' || error.kind === 'timeout' || isGatewayFailure) {
    return CONNECTION_NOTICE
  }

  return {
    type: 'error',
    title: '想定外のエラーが発生しました',
    message: '解消しない場合は、管理者に連絡してください。',
    ...(error.kind === 'api' && { note: `code: ${error.code} / HTTP ${error.status}` }),
    ...(error.kind === 'invalid_response' && { note: `HTTP ${error.status}` }),
  }
}

/** 429 の文言。待ち時間の数字は減らさない。 */
export function describeThrottle(title: string, retryAfterSecs: number | undefined): Notice {
  const wait = retryAfterSecs === undefined ? '1 分ほど' : `${retryAfterSecs} 秒`
  return { type: 'warning', title, message: `${wait}待ってから、もう一度お試しください。` }
}

export type FieldViolation = { field: string; reason: string }

/** 400 `invalid_request` の `details.errors`(認証の設計 6.4)。 */
export function fieldViolations(error: AuthApiError): FieldViolation[] {
  if (error.kind !== 'api' || error.code !== 'invalid_request') return []
  const errors = error.details?.errors
  if (!Array.isArray(errors)) return []
  return errors.filter(
    (item): item is FieldViolation =>
      typeof item === 'object' &&
      item !== null &&
      typeof item.field === 'string' &&
      typeof item.reason === 'string',
  )
}
