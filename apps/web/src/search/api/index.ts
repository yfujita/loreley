// search/api の公開口(SFE 11 章)。外(queries・tests など)はここだけを import する(SR-2)。
//
// - 生成型は**スキーマ名の型**だけを出す(`{Op}Data`・`{Op}Responses` などの EP 側の型は search/api の中だけで使う)
// - 生成の `{fn}Options` はそのまま出す(包むラッパーは作らない。エラーの正規化は client の interceptor)
// - SDK 関数は `fetchDocument` だけを出す。本文の続きの読み込みは、手書きの `infiniteQueryOptions` が呼ぶため(SFE 5.8)
// - 生成の `client` は出さない
export {
  fetchDocumentOptions,
  listSearchSourcesOptions,
  searchDocumentsOptions,
} from './generated/@tanstack/vue-query.gen'
export { fetchDocument } from './generated/sdk.gen'

export type {
  DocumentContentResponse,
  DocumentSearchItem,
  DocumentSearchResponse,
  ErrorBody,
  ErrorDetails,
  ErrorResponse,
  FieldError,
  Reason,
  SearchLastCrawl,
  SearchSourceItem,
  SearchSourceListResponse,
} from './generated/types.gen'

export { configureSearchApiClient } from './client'
export { isApiError } from '@/shared/api/apiError'
export type { ApiError } from '@/shared/api/apiError'
