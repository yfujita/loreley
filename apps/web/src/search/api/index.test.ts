// 公開口(`@/search/api`)の export を固定する(SFE 11 章。Admin の index.test.ts と同じ形)。
// 出さないもの: 生成の `client`・`fetchDocument` 以外の SDK 関数(Query 経由だけ)、`{fn}QueryKey`、EP 側の型
// (`{Op}Data`・`{Op}Responses`・`{Op}Errors`)。
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

import { describe, expect, it } from 'vitest'

import * as api from '@/search/api'
import type * as ApiTypes from '@/search/api'

describe('公開口の値の export', () => {
  it('Options 3 + fetchDocument + configureSearchApiClient・isApiError だけ', () => {
    expect(Object.keys(api).sort()).toEqual(
      [
        // 読み取り(SEP-01〜03)
        'fetchDocumentOptions',
        'listSearchSourcesOptions',
        'searchDocumentsOptions',
        // 本文の続きの読み込み(手書きの infiniteQueryOptions が呼ぶ。SFE 5.8)
        'fetchDocument',
        // 設定・エラー
        'configureSearchApiClient',
        'isApiError',
      ].sort(),
    )
  })

  it('生成の client・fetchDocument 以外の SDK 関数・QueryKey を出さない', () => {
    const exported = Object.keys(api)

    expect(exported).not.toContain('client')
    for (const sdkFunction of ['searchDocuments', 'listSearchSources']) {
      expect(exported, sdkFunction).not.toContain(sdkFunction)
    }
    expect(exported.filter((name) => name.endsWith('QueryKey'))).toEqual([])
  })
})

describe('公開口の型の export', () => {
  it('EP 側の型({Op}Data・Responses・Errors)を出さない(型検査で確認する)', () => {
    // @ts-expect-error {Op}Data は search/api の中だけ
    type A = ApiTypes.SearchDocumentsData
    // @ts-expect-error {Op}Responses は search/api の中だけ
    type B = ApiTypes.SearchDocumentsResponses
    // @ts-expect-error {Op}Errors は search/api の中だけ
    type C = ApiTypes.FetchDocumentErrors
    // @ts-expect-error 生成のクライアント設定の型
    type D = ApiTypes.ClientOptions
    // 使われない型の宣言(型検査のためだけ)
    const unused: [A?, B?, C?, D?] = []
    expect(unused).toEqual([])
  })

  it('スキーマ名の型は出す(応答・エラー・ApiError)', () => {
    const names: [
      ApiTypes.DocumentSearchResponse?,
      ApiTypes.DocumentSearchItem?,
      ApiTypes.DocumentContentResponse?,
      ApiTypes.SearchSourceListResponse?,
      ApiTypes.SearchSourceItem?,
      ApiTypes.SearchLastCrawl?,
      ApiTypes.ErrorResponse?,
      ApiTypes.ErrorBody?,
      ApiTypes.ErrorDetails?,
      ApiTypes.FieldError?,
      ApiTypes.Reason?,
      ApiTypes.ApiError?,
    ] = []
    expect(names).toEqual([])
  })

  it('index.ts のソースで、sdk.gen から出すのは fetchDocument だけで、{fn}QueryKey・client の再 export がない', () => {
    const source = readFileSync(resolve(import.meta.dirname, 'index.ts'), 'utf-8')
      .split('\n')
      .filter((line) => !line.trim().startsWith('//'))
      .join('\n')

    expect(source).not.toMatch(/QueryKey/)
    expect(source.match(/.*sdk\.gen.*/g)).toEqual([
      "export { fetchDocument } from './generated/sdk.gen'",
    ])
    expect(source).not.toMatch(/client\.gen/)
  })
})
