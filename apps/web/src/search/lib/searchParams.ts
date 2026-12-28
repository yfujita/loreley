// URL のクエリ(`q`・`source`・`page`)と検索の条件の変換(SFE 4.3・5.5・5.6)。URL が条件の正。
import { normalizeKeyword } from '@/search/lib/keyword'
import { MAX_PAGE, PAGE_SIZE, pageOffset } from '@/search/lib/pagination'
import { MAX_SOURCE_IDS } from '@/shared/lib/sourceFilter'

const SOURCE_ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9._-]{0,255}$/

/** 読み込む URL のクエリ。vue-router の `LocationQuery` を渡せる形(search/lib は vue-router を import しない。SR-4)。 */
export type UrlQuery = Readonly<
  Record<string, string | null | readonly (string | null)[] | undefined>
>

/** 正規の形の URL のクエリ(vue-router に渡せる形)。省略する値は項目ごと持たない。 */
export type SearchUrlQuery = { q?: string; source?: string[]; page?: string }

/** SEP-01 の `query`。Query の key にもなるので、条件と 1 対 1 にする。 */
export type SearchApiQuery = { q?: string; source_ids?: string[]; limit: number; offset: number }

export type SearchConditions = {
  /** 正規化したキーワード。キーワードなしは空文字 */
  keyword: string
  /** true のときは検索せず、入力欄にエラーを出す */
  isKeywordTooLong: boolean
  /** 重複を除いた昇順 */
  sourceIds: readonly string[]
  page: number
}

export type ReadConditionsResult = {
  conditions: SearchConditions
  /** URL を置き換える(`replace`)ときの値 */
  canonicalQuery: SearchUrlQuery
  /** false のときは URL を `canonicalQuery` に置き換える */
  isCanonical: boolean
  /**
   * データソースが上限を超えたので、先頭だけを使った(案内を出す)。URL を置き換えた後の読み直しでは
   * false になるので、案内を出す側が置き換えの前に保持する。
   */
  isSourceLimitExceeded: boolean
}

/** `idle` は未入力の画面、`results` は検索後の画面(SFE v0.2 4.3)。 */
export type SearchView = 'idle' | 'results'

function firstString(value: UrlQuery[string]): string {
  const first = typeof value === 'string' ? value : value?.[0]
  return first ?? ''
}

function allStrings(value: UrlQuery[string]): string[] {
  const values = typeof value === 'string' ? [value] : (value ?? [])
  return values.filter((item) => item !== null)
}

function parsePage(text: string): number {
  if (!/^[1-9][0-9]*$/.test(text)) return 1
  const page = Number(text)
  return page <= MAX_PAGE ? page : 1
}

function isSameUrlQuery(query: UrlQuery, canonical: SearchUrlQuery): boolean {
  // `?source=a`(文字列)と `['a']` は同じ URL になるので、配列にそろえて比べる。キーの順は問わない。
  const toComparable = (target: UrlQuery) =>
    JSON.stringify(
      Object.keys(target)
        .filter((key) => target[key] !== undefined)
        .sort()
        .map((key) => [key, [target[key]].flat()]),
    )
  return toComparable(query) === toComparable(canonical)
}

/** 条件を正規の形の URL のクエリにする。`keyword` は正規化した値を渡す。 */
export function toUrlQuery({
  keyword,
  sourceIds,
  page,
}: Pick<SearchConditions, 'keyword' | 'sourceIds' | 'page'>): SearchUrlQuery {
  return {
    ...(keyword !== '' && { q: keyword }),
    // ID は ASCII だけなので、既定の並び(コードユニット順)が API の `source_id` の昇順と一致する。
    ...(sourceIds.length > 0 && { source: [...new Set(sourceIds)].sort() }),
    ...(page > 1 && { page: String(page) }),
  }
}

export function readConditions(query: UrlQuery): ReadConditionsResult {
  const keyword = normalizeKeyword(firstString(query.q))
  const validSourceIds = [
    ...new Set(allStrings(query.source).filter((id) => SOURCE_ID_PATTERN.test(id))),
  ]
  const conditions: SearchConditions = {
    keyword: keyword.text,
    isKeywordTooLong: keyword.isTooLong,
    sourceIds: validSourceIds.slice(0, MAX_SOURCE_IDS).sort(),
    page: parsePage(firstString(query.page)),
  }
  // 長すぎるキーワードも URL に残す(利用者が直せるように)。
  const canonicalQuery = toUrlQuery(conditions)
  return {
    conditions,
    canonicalQuery,
    isCanonical: isSameUrlQuery(query, canonicalQuery),
    isSourceLimitExceeded: validSourceIds.length > MAX_SOURCE_IDS,
  }
}

export function viewOf({
  keyword,
  sourceIds,
}: Pick<SearchConditions, 'keyword' | 'sourceIds'>): SearchView {
  return keyword !== '' || sourceIds.length > 0 ? 'results' : 'idle'
}

/** SEP-01 を呼ぶ条件か(Query の `enabled`。`refetch()` は `enabled` を見ないので、呼ぶ側もこれで判定する)。 */
export function isSearchTarget(conditions: SearchConditions): boolean {
  return viewOf(conditions) === 'results' && !conditions.isKeywordTooLong
}

export function toSearchApiQuery({ keyword, sourceIds, page }: SearchConditions): SearchApiQuery {
  return {
    ...(keyword !== '' && { q: keyword }),
    ...(sourceIds.length > 0 && { source_ids: [...sourceIds] }),
    limit: PAGE_SIZE,
    offset: pageOffset(page),
  }
}
