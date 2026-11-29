// X1 の条件(URL のクエリ)の定義(E 5.6・documents 1・2・I-85)。`useListParams` に渡す。
// `source`(データソース)・`tab`(kebab-case)・`page`・`size`・`sort`。既定値は URL から省略する。条件の変更は `push`
// (戻る・再読み込み・共有で再現)。不正値(未知の `tab`・`size`・`sort`、範囲外の `page`)は既定値にして `replace`(正規化)。
//
// - `tab` は URL では kebab-case(`extract-failed`)、API・Query の条件では snake_case(`extract_failed`)。対応は `documentTabs.ts`。
// - `sort` はそのタブの並べ替えできる列(`sortKey`)の昇順だけを持つ。降順(API の既定の並び)は「指定なし」に畳む。
//   タブごとに列が違うので、別のタブの列は不正値(指定なし)。
// - `page × size ≤ 10,000`(B 2.1)を超える `page` は 1 ページ目にする。
import type { AdminSort } from '@/admin/components/data-table/tableModel'
import { firstQueryString, type ListParamsDefinition } from '@/admin/composables/useListParams'
import { DEFAULT_ITEMS_PER_PAGE, parseItemsPerPage, parsePage } from '@/admin/lib/pagination'
import type { DocumentsQuery } from '@/admin/queries/params'

import {
  DEFAULT_DOCUMENT_TAB,
  documentTabByApiTab,
  documentTabByUrlId,
  type AnyDocumentTab,
} from '@/admin/features/documents/documentTabs'

/** X1 の画面の条件。`DocumentsQuery`(Query の条件)に、データソース(key の別の位置に入る)を足したもの。 */
export type DocumentsPageParams = DocumentsQuery & {
  /** `null` は未選択 */
  sourceId: string | null
}

export const documentsParams: ListParamsDefinition<DocumentsPageParams> = {
  parse: (query) => {
    const tab = documentTabByUrlId(firstQueryString(query.tab)) ?? DEFAULT_DOCUMENT_TAB
    const itemsPerPage = parseItemsPerPage(firstQueryString(query.size))
    const sourceId = firstQueryString(query.source)
    return {
      sourceId: sourceId === '' ? null : sourceId,
      tab: tab.apiTab,
      page: parsePage(firstQueryString(query.page), itemsPerPage),
      itemsPerPage,
      sort: firstQueryString(query.sort) === tab.sortKey ? tab.sortKey : null,
    }
  },
  serialize: (params) => ({
    ...(params.sourceId !== null && { source: params.sourceId }),
    ...(params.tab !== DEFAULT_DOCUMENT_TAB.apiTab && { tab: documentTabByApiTab(params.tab).id }),
    ...(params.page !== 1 && { page: String(params.page) }),
    ...(params.itemsPerPage !== DEFAULT_ITEMS_PER_PAGE && { size: String(params.itemsPerPage) }),
    // 降順(API の既定の並び)は省略する。
    ...(params.sort !== null && { sort: params.sort }),
  }),
  navigation: 'push',
  pageKey: 'page',
  resetPageOn: ['sourceId', 'tab', 'itemsPerPage'],
}

/** Query の条件(`useDocumentsQuery` に渡す。データソースは別引数)。 */
export function toDocumentsQuery(params: DocumentsPageParams): DocumentsQuery {
  const { tab, page, itemsPerPage, sort } = params
  return { tab, page, itemsPerPage, sort }
}

/** 表の並べ替え(列の key と向き)。指定なしは、API の既定の並び(新しい順=降順)。 */
export function toAdminSort(tab: AnyDocumentTab, sort: string | null): AdminSort {
  return { key: tab.sortKey, order: sort === null ? 'desc' : 'asc' }
}

/** 表の並べ替えから URL の `sort` へ。降順(既定の並び)・そのタブの列でない key は「指定なし」。 */
export function fromAdminSort(tab: AnyDocumentTab, sort: AdminSort): string | null {
  return sort !== null && sort.key === tab.sortKey && sort.order === 'asc' ? tab.sortKey : null
}
