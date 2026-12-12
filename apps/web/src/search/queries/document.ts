// SEP-02 `GET /documents/{document_id}`(Q2 本文プレビュー。SFE 5.8)。
// 続きを追記するので、生成の Options ではなく手書きの `infiniteQueryOptions` にする(1 ページ = 1 回の応答)。
import { infiniteQueryOptions, useInfiniteQuery } from '@tanstack/vue-query'
import { computed, toValue, type MaybeRefOrGetter } from 'vue'

import { fetchDocument } from '@/search/api'
import { useManualRetry } from '@/search/queries/manualRetry'

function documentPreviewOptions(documentId: string | null) {
  return infiniteQueryOptions({
    queryKey: ['search', 'document', documentId],
    queryFn: async ({ pageParam, signal }) => {
      const { data } = await fetchDocument({
        // `documentId` が null の間は取得しないので、空文字は型を満たすためだけの値。
        path: { document_id: documentId ?? '' },
        query: { offset: pageParam },
        signal,
        throwOnError: true,
      })
      return data
    },
    initialPageParam: 0,
    // 続きの位置は API の値をそのまま使い、自分で数えない。
    getNextPageParam: (lastPage) => lastPage.next_offset ?? undefined,
    enabled: documentId !== null,
    // 閉じたら捨てる。残すと、開き直したときに読み込み済みの全ページを先頭から順に取り直す。
    gcTime: 0,
  })
}

/**
 * プレビューを閉じている間は `documentId` に null を渡す(取得中の要求は中断し、読み込んだ本文は捨てる)。
 *
 * - 続きの失敗では `isError` も true になるので、画面は `isFetchNextPageError` を先に判定する
 * - `fetchNextPage()` は取得中に呼ぶと中断して送り直すので、呼ぶ側が `isFetchingNextPage` の間は呼ばない
 * - `refetch()` は読み込み済みの全ページを取り直すので、最初の読み込みの再試行にだけ使う
 */
export function useDocumentPreview(documentId: MaybeRefOrGetter<string | null>) {
  const options = computed(() => documentPreviewOptions(toValue(documentId)))
  const query = useInfiniteQuery(options)
  return { ...query, ...useManualRetry(query, () => options.value.queryKey) }
}
