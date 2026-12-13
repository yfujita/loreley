// 契約テスト(OpenAPI ↔ responseShapes.ts): 表が、コミット済みの OpenAPI(`openapi/admin-v1.json`)から外れたら落ちる。
// - OpenAPI の全 2xx 応答に、表のエントリがある(表に余分な EP もない)
// - 表の項目が OpenAPI の required に含まれ、型(string・number・boolean・object・array)と null 許容が一致する
// - 配列の要素の項目・オブジェクトの中の項目も、同じ規則で一致する(EP-11 の行のような anyOf は、どの型の行でも成り立つこと)
import { resolve } from 'node:path'

import { describe, expect, it } from 'vitest'

import type { ResponseShape } from '@/shared/api/responseShape'

import {
  collectSuccessSchemas,
  expectShapeMatchesSchemas,
  readOpenApiDocument,
} from '../../../tests/support/shared/openApiContract'
import { RESPONSE_SHAPES } from './responseShapes'

const document = readOpenApiDocument(resolve(import.meta.dirname, '../../../openapi/admin-v1.json'))

describe('responseShapes ↔ OpenAPI', () => {
  const successes = collectSuccessSchemas(document)

  it('OpenAPI の全 2xx 応答に表のエントリがあり、表に余分なエントリもない', () => {
    expect([...Object.keys(RESPONSE_SHAPES)].sort()).toEqual([...successes.keys()].sort())
  })

  // 204・205 の宣言は collectSuccessSchemas が拒否する(収集の時点で、宣言した EP を名指しして落ちる)。
  it('OpenAPI の 2xx は 17 件(200・201・202 を含む)', () => {
    expect([...successes.values()].flat()).toHaveLength(17)
  })

  it.each(Object.entries(RESPONSE_SHAPES))('%s', (key, shape: ResponseShape) => {
    expectShapeMatchesSchemas(document, key, shape, successes.get(key)!)
  })
})
