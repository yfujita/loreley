// 新しいパスワードの規則(認証の設計 5.1・6.4)。サーバーも同じ規則で拒否する。送る前に分かる違反を画面で示す。
// パスワードの変更(`account/`)と、ユーザー管理の仮パスワード(`admin/`)が同じ文言を使う。
import { findControlCharacterOrLengthProblem } from '@/shared/lib/textRules'

export const MIN_PASSWORD_LENGTH = 12
export const MAX_PASSWORD_LENGTH = 128

export const PASSWORD_LENGTH_MESSAGE = '12〜128 文字で入力してください'
export const PASSWORD_CONTROL_MESSAGE = '使えない文字(制御文字)が含まれています'
export const PASSWORD_USERNAME_MESSAGE = 'ユーザー名と同じパスワードは使えません'

/** 違反の文言。違反がなければ null。入力は加工しない(前後の空白もパスワードの一部)。 */
export function findPasswordProblem(password: string, username: string): string | null {
  const problem = findControlCharacterOrLengthProblem(
    password,
    MIN_PASSWORD_LENGTH,
    MAX_PASSWORD_LENGTH,
  )
  if (problem === 'length') return PASSWORD_LENGTH_MESSAGE
  if (problem === 'control') return PASSWORD_CONTROL_MESSAGE
  return password === username ? PASSWORD_USERNAME_MESSAGE : null
}
