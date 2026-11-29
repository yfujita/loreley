// ページングの定数(E 5.6)。J1(EP-09)・X1(EP-11)が共有する。
// API の `items_per_page` の列挙(25・50・100。既定 25)と、画面の `size`(URL)・`itemsPerPage`(Vuetify)の値。

export const ITEMS_PER_PAGE_OPTIONS = [25, 50, 100] as const
export type ItemsPerPage = (typeof ITEMS_PER_PAGE_OPTIONS)[number]
export const DEFAULT_ITEMS_PER_PAGE: ItemsPerPage = 25

export function isItemsPerPage(value: unknown): value is ItemsPerPage {
  return ITEMS_PER_PAGE_OPTIONS.some((option) => option === value)
}

/** 取得できる窓の上限(`page × items_per_page`。B 2.1。超えると API は 400)。 */
export const WINDOW_LIMIT = 10_000

function parsePositiveInteger(text: string): number | null {
  // 桁あふれ(9 桁超)・先頭 0・小数・指数表記は不正な値として扱う。
  if (!/^[1-9][0-9]{0,8}$/.test(text)) return null
  return Number(text)
}

/** URL の `size` を読む。不正な値は既定値。 */
export function parseItemsPerPage(text: string): ItemsPerPage {
  const size = parsePositiveInteger(text)
  return size !== null && isItemsPerPage(size) ? size : DEFAULT_ITEMS_PER_PAGE
}

/** URL の `page` を読む。不正な値、`page × size` が窓の上限を超える値は 1 ページ目。 */
export function parsePage(text: string, itemsPerPage: ItemsPerPage): number {
  const page = parsePositiveInteger(text)
  return page !== null && page * itemsPerPage <= WINDOW_LIMIT ? page : 1
}
