// 取得中の前のデータ(`placeholderData`。SFE 5.7)。残すのは、同じ条件(`q` と `source_ids`)の中のページの移動だけ。
// 条件が変わったのに前の結果を残すと、件数行の見出し(今のキーワード)と結果が食い違う。
// 失敗した取得が保っている古い成功データも引き継がない(失敗の表示の後に、古い結果・件数を出し直さない)。
import type { QueryStatus } from '@tanstack/vue-query'

import type { SearchApiQuery } from '@/search/lib/searchParams'

/** SEP-01 の Query の key のうち、条件の比較に使う部分(生成された key の形)。 */
export type SearchDocumentsKey = readonly [{ query?: Pick<SearchApiQuery, 'q' | 'source_ids'> }]

function searchScopeOf([{ query }]: SearchDocumentsKey): string {
  return JSON.stringify([query?.q, query?.source_ids])
}

export function keepPreviousWithinSameSearch<TData>(nextKey: SearchDocumentsKey) {
  const nextScope = searchScopeOf(nextKey)
  return (
    previousData: TData | undefined,
    previousQuery: { queryKey: SearchDocumentsKey; state: { status: QueryStatus } } | undefined,
  ): TData | undefined => {
    if (previousQuery === undefined || previousQuery.state.status === 'error') return undefined
    return searchScopeOf(previousQuery.queryKey) === nextScope ? previousData : undefined
  }
}
