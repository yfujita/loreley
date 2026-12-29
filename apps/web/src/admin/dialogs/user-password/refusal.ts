// 仮パスワードの設定(EP-20)の失敗の組み立て(認証の画面仕様 5.3)。
import type { ErrorDescription } from '@/admin/api'
import {
  apiCallFailure,
  refusalFailure,
  type OperationFailure,
} from '@/admin/dialogs/operationFailure'

const HEADLINE = '仮パスワードを設定できませんでした'

export function userPasswordFailure(description: ErrorDescription): OperationFailure {
  if (description.outcomeUnknown) {
    return {
      ...refusalFailure({
        title: '操作が実行されたか確認できません',
        paragraphs: ['通信が途中で切れたため、仮パスワードが設定されたかどうか分かりません。'],
        actions: [{ kind: 'users', label: 'ユーザー一覧で確認' }],
      }),
      variant: 'warning',
    }
  }
  switch (description.diagnostic.code) {
    case 'cannot_modify_self':
      return refusalFailure({
        title: HEADLINE,
        paragraphs: ['自分のロール・有効・仮パスワードは変更できません。'],
      })
    case 'user_not_found':
      return refusalFailure({
        title: `${HEADLINE}: ユーザーが見つかりません`,
        paragraphs: ['一覧で確認してください。'],
        actions: [{ kind: 'users', label: 'ユーザー一覧で確認' }],
      })
    case 'unavailable':
      return {
        ...refusalFailure({
          title: 'サーバーに接続できません',
          paragraphs: ['しばらくしてから、もう一度お試しください。'],
        }),
        canRetry: description.retryable,
      }
    default:
      return apiCallFailure(description, HEADLINE)
  }
}
