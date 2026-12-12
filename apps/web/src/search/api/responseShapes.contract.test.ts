// 契約テスト(OpenAPI ↔ responseShapes.ts): 表が、コミット済みの OpenAPI(`openapi/search-v1.json`)から外れたら落ちる。
// 比べる内容は Admin の契約テストと同じ(tests/support/shared/openApiContract.ts)。
import { resolve } from 'node:path'

import { describe, expect, it } from 'vitest'

import type { ResponseShape } from '@/shared/api/responseShape'

import {
  collectSuccessSchemas,
  expectShapeMatchesSchemas,
  readOpenApiDocument,
} from '../../../tests/support/shared/openApiContract'
import { RESPONSE_SHAPES } from './responseShapes'

const document = readOpenApiDocument(
  resolve(import.meta.dirname, '../../../openapi/search-v1.json'),
)

describe('responseShapes ↔ OpenAPI', () => {
  const successes = collectSuccessSchemas(document)

  it('OpenAPI の全 2xx 応答に表のエントリがあり、表に余分なエントリもない', () => {
    expect([...Object.keys(RESPONSE_SHAPES)].sort()).toEqual([...successes.keys()].sort())
  })

  it('OpenAPI の 2xx は 3 件(SEP-01〜03)', () => {
    expect([...successes.values()].flat()).toHaveLength(3)
  })

  it.each(Object.entries(RESPONSE_SHAPES))('%s', (key, shape: ResponseShape) => {
    expectShapeMatchesSchemas(document, key, shape, successes.get(key)!)
  })
})
