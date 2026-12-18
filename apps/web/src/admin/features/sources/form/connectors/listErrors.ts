// 一覧入力(`include_patterns`・`start_urls` など)の検証の結果を、フォームのエラーの形にする。
import type { ListErrors } from '@/admin/features/sources/form/sourceFormModel'

/** エラーが 1 つもなければ undefined。行と添字は 1 対 1。 */
export function toListErrors(
  listMessage: string | null,
  rowMessages: readonly (string | null)[],
): ListErrors | undefined {
  const rows: Record<number, string> = {}
  rowMessages.forEach((message, index) => {
    if (message !== null) rows[index] = message
  })
  if (listMessage === null && Object.keys(rows).length === 0) return undefined
  return { ...(listMessage !== null && { list: listMessage }), rows }
}
