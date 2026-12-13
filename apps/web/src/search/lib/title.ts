// タブの題(UI 4 章)。ページ番号は含めない。
import { viewOf, type SearchConditions } from '@/search/lib/searchParams'

export function searchTitle(conditions: Pick<SearchConditions, 'keyword' | 'sourceIds'>): string {
  if (viewOf(conditions) === 'idle') return '文書を検索 - Loreley'
  if (conditions.keyword === '') return '選んだデータソースの文書 - Loreley'
  return `${conditions.keyword} の検索結果 - Loreley`
}
