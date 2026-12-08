// 項目名と値の一覧(`<dl>`。KeyValueList・StatList)から、項目名で値を引く。
import type { Locator } from '@playwright/test'

function escapeRegExp(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

/** `container` の中で、項目名(`<dt>`)が `term` に一致する項目の、最初の値(`<dd>`)。 */
export function definitionOf(container: Locator, term: string): Locator {
  return container
    .locator('dt')
    .filter({ hasText: new RegExp(`^${escapeRegExp(term)}$`) })
    .locator('xpath=following-sibling::dd[1]')
}
