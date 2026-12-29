// key factory(E 5.4・F 3.4)。生成の `{fn}QueryKey` は使わず、ドメインごとの key で上書きする。
// 理由: DS 4.3・admin-view 7.11 の key の書き方(`['sources', …]`)に合わせ、invalidate を prefix で意図どおり指定でき、
// Hey API 0.x の key の形の変更に引きずられない。
//
// `params`(条件)は、URL から正規化した型付きの条件。JSON にできる値だけで作る(key の同一性は JSON で決まる)。
import type { DocumentsQuery, JobsQuery } from '@/admin/queries/params'

export const keys = {
  meta: () => ['meta'] as const,
  dashboard: () => ['dashboard'] as const,
  sources: {
    /** invalidate の prefix(一覧・詳細・編集のすべて) */
    all: ['sources'] as const,
    list: () => ['sources', 'list'] as const,
    detail: (sourceId: string) => ['sources', 'detail', sourceId] as const,
    edit: (sourceId: string) => ['sources', 'edit', sourceId] as const,
  },
  jobs: {
    all: ['jobs'] as const,
    list: (params: JobsQuery) => ['jobs', 'list', params] as const,
    detail: (jobId: string) => ['jobs', 'detail', jobId] as const,
  },
  documents: {
    all: ['documents'] as const,
    /** 1 つのデータソースの文書の一覧すべて(別タブ・別ページを含む)の prefix */
    ofSource: (sourceId: string) => ['documents', sourceId] as const,
    list: (sourceId: string | null, params: DocumentsQuery) =>
      ['documents', sourceId, params] as const,
  },
  opensearch: {
    all: ['opensearch'] as const,
    cluster: () => ['opensearch', 'cluster'] as const,
  },
  users: {
    all: ['users'] as const,
    list: () => ['users', 'list'] as const,
    edit: (username: string) => ['users', 'edit', username] as const,
  },
  currentUser: () => ['currentUser'] as const,
}

/**
 * 編集用クエリ(`keys.sources.edit`・`keys.users.edit`)の key か。
 * 編集中の入力の元になる値を、保存の成功・失敗の再取得で取り直さないために見分ける(`invalidateAfter` の `keepEditQueries`)。
 */
export function isEditKey(queryKey: readonly unknown[]): boolean {
  const isEditableDomain = queryKey[0] === keys.sources.all[0] || queryKey[0] === keys.users.all[0]
  return isEditableDomain && queryKey[1] === 'edit'
}
