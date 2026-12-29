// 仮パスワードの検査(U2・仮パスワードの設定ダイアログ。認証の画面仕様 5.2)。
import { findPasswordProblem } from '@/shared/lib/passwordRules'

/** 違反の文言。違反がなければ null。 */
export function findTemporaryPasswordProblem(password: string, username: string): string | null {
  if (password === '') return '仮パスワードを入力してください'
  return findPasswordProblem(password, username)
}
