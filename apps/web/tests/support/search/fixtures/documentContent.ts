// SEP-02 `GET /documents/{document_id}` のフィクスチャ(`searchResults` のリンクになる行の本文)。
// `offset`・`length`・`next_offset` はコードポイント単位で、本文の区切りと一致させる。
import type { DocumentContentResponse } from '@/search/api'

const FIRST_CONTENT = '経費精算の手順\n\n1. 領収書を用意します。\n'
const LAST_CONTENT = '2. 申請書に金額を書きます。\n'

const numCodePoints = (text: string) => [...text].length
const TOTAL_LENGTH = numCodePoints(FIRST_CONTENT) + numCodePoints(LAST_CONTENT)

const document = () => ({
  document_id: 'doc-expense',
  source_id: 'demo-handbook',
  title: '経費精算の手順',
  url: 'https://wiki.example.com/pages/1001',
  path: null,
  index_status: 'indexed',
  truncated: false,
})

export const documentContent = {
  /** 先頭。続きがある */
  firstPage: () =>
    ({
      ...document(),
      content: FIRST_CONTENT,
      offset: 0,
      length: numCodePoints(FIRST_CONTENT),
      total_length: TOTAL_LENGTH,
      next_offset: numCodePoints(FIRST_CONTENT),
    }) satisfies DocumentContentResponse,
  /** `firstPage` の続き。これで終わり */
  lastPage: () =>
    ({
      ...document(),
      content: LAST_CONTENT,
      offset: numCodePoints(FIRST_CONTENT),
      length: numCodePoints(LAST_CONTENT),
      total_length: TOTAL_LENGTH,
      next_offset: null,
    }) satisfies DocumentContentResponse,
  /** 本文を抽出できなかった文書 */
  noContent: () =>
    ({
      ...document(),
      document_id: 'doc-extract-failed',
      source_id: 'demo-archive',
      title: '経費の一覧表',
      url: null,
      path: '/archive/expense/list.xlsx',
      index_status: 'extract_failed',
      content: null,
      offset: 0,
      length: 0,
      total_length: null,
      next_offset: null,
    }) satisfies DocumentContentResponse,
}
