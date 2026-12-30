// ユーザーの登録・保存の失敗を、入力欄の下とフォーム上部のアラートに振り分ける(認証の画面仕様 5.2)。
import type { ErrorDescription, FieldErrorEntry } from '@/admin/api'
import {
  PASSWORD_CONTROL_MESSAGE,
  PASSWORD_LENGTH_MESSAGE,
  PASSWORD_USERNAME_MESSAGE,
} from '@/shared/lib/passwordRules'

import {
  USERNAME_FORMAT_MESSAGE,
  usernameReservedMessage,
  type UserFormErrors,
  type UserFormMode,
} from '@/admin/features/users/form/userForm'

export type UserFormAlert = {
  variant: 'error' | 'warning'
  title: string
  message?: string
  /** 診断の補助文字 */
  diagnostic?: string
  /** `reload` は「最新の内容を読み込む」、`users` はユーザー一覧への導線 */
  action?: 'reload' | 'users'
}

export type UserSaveFailure = {
  fieldErrors: UserFormErrors
  alert: UserFormAlert | null
}

export const OUTDATED_ALERT: UserFormAlert = {
  variant: 'warning',
  title: 'ほかの管理者が、このユーザーを変更しました',
  message: '最新の内容を読み込んでから、変更し直してください。',
  action: 'reload',
}

function failedTitle(mode: UserFormMode): string {
  return mode === 'create' ? 'ユーザーを登録できませんでした' : 'ユーザーを保存できませんでした'
}

function diagnosticText({ diagnostic }: ErrorDescription): string {
  return `code: ${diagnostic.code ?? '—'} / HTTP ${diagnostic.status ?? '—'}`
}

function fieldMessage(
  { field, reason }: FieldErrorEntry,
  username: string,
): [keyof UserFormErrors, string] | null {
  if (field === 'username') {
    const isReserved = reason === 'unsupported'
    return [field, isReserved ? usernameReservedMessage(username) : USERNAME_FORMAT_MESSAGE]
  }
  if (field !== 'password') return null
  if (reason === 'range') return [field, PASSWORD_LENGTH_MESSAGE]
  if (reason === 'format') return [field, PASSWORD_CONTROL_MESSAGE]
  return [field, PASSWORD_USERNAME_MESSAGE]
}

const alertOnly = (alert: UserFormAlert): UserSaveFailure => ({ fieldErrors: {}, alert })

/** 入力欄に出せない違反(閲覧範囲など)があるときは、アラートも出す。 */
function invalidInput(
  description: ErrorDescription,
  mode: UserFormMode,
  username: string,
): UserSaveFailure {
  const messages = description.fieldErrors.map((error) => fieldMessage(error, username))
  const fieldErrors: UserFormErrors = Object.fromEntries(
    messages.filter((message) => message !== null),
  )
  const isAllShown = messages.length > 0 && messages.every((message) => message !== null)
  if (isAllShown) return { fieldErrors, alert: null }
  return {
    fieldErrors,
    alert: {
      variant: 'error',
      title: failedTitle(mode),
      message:
        '閲覧できるデータソースか、入力内容を受け付けられませんでした。画面を開き直して、もう一度お試しください。',
      diagnostic: diagnosticText(description),
    },
  }
}

/** `username` は、送ったユーザー名(予約名の文言に使う)。 */
export function describeUserSaveFailure(
  description: ErrorDescription,
  mode: UserFormMode,
  username: string,
): UserSaveFailure {
  if (description.outcomeUnknown) {
    const verb = mode === 'create' ? '登録' : '保存'
    return alertOnly({
      variant: 'warning',
      title: '操作が実行されたか確認できません',
      message: `通信が途中で切れたため、${verb}が受け付けられたかどうか分かりません。`,
      action: 'users',
    })
  }
  if (description.entranceFailure !== undefined) {
    const { type, title, message } = description.entranceFailure
    return alertOnly({ variant: type, title, message })
  }

  switch (description.diagnostic.code) {
    case 'invalid_request':
      return invalidInput(description, mode, username)
    case 'username_taken':
      return { fieldErrors: { username: 'このユーザー名は使われています' }, alert: null }
    case 'version_conflict':
      return alertOnly(OUTDATED_ALERT)
    case 'cannot_modify_self':
      return alertOnly({
        variant: 'error',
        title: '自分のロール・有効・仮パスワードは変更できません。',
      })
    case 'user_not_found':
      return alertOnly({ variant: 'error', title: 'ユーザーが見つかりません', action: 'users' })
    case 'unavailable':
      return alertOnly({
        variant: 'error',
        title: 'サーバーに接続できません',
        message: 'しばらくしてから、もう一度お試しください。',
      })
    default:
      return alertOnly({
        variant: 'error',
        title: '想定外のエラーが発生しました',
        message: '解消しない場合は、管理者に連絡してください。',
        diagnostic: diagnosticText(description),
      })
  }
}
