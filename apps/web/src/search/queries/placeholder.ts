// 取得中の前のデータ(`placeholderData`。SFE 5.7)。残すのは、画面に結果が出ていて、同じ条件(`q` と `source_ids`)の中で
// ページを移動するときだけ。条件が変わったのに前の結果を残すと、件数行の見出し(今のキーワード)と結果が食い違う。
// 失敗の表示や読み込み中の後に、前に出した古い結果・件数を出し直すこともしない。
import type { SearchApiQuery } from '@/search/lib/searchParams'

/** SEP-01 の Query の key のうち、条件の比較に使う部分(生成された key の形)。 */
export type SearchDocumentsKey = readonly [{ query?: Pick<SearchApiQuery, 'q' | 'source_ids'> }]

function searchScopeOf([{ query }]: SearchDocumentsKey): string {
  return JSON.stringify([query?.q, query?.source_ids])
}

/**
 * query-core の `previousQuery` は「最後にデータを持っていた Query」で、直前に画面に出ていた Query とは限らない
 * (失敗や読み込み中を挟んでも、前に成功した Query のままになる)。画面に結果が出ている間に限れば、その結果の
 * 出どころと一致するので、出ているかどうかは `isResultShown` で呼ぶ側に確かめる。
 */
export function keepPreviousWithinSameSearch<TData>(
  nextKey: SearchDocumentsKey,
  isResultShown: () => boolean,
) {
  const nextScope = searchScopeOf(nextKey)
  return (
    previousData: TData | undefined,
    previousQuery: { queryKey: SearchDocumentsKey } | undefined,
  ): TData | undefined => {
    // Query を作る途中の最初の呼び出しは `previousQuery` がない。`isResultShown` は作り終えた後でしか呼べないので、この順で判定する。
    if (previousQuery === undefined || !isResultShown()) return undefined
    return searchScopeOf(previousQuery.queryKey) === nextScope ? previousData : undefined
  }
}
