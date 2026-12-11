// SEP-01〜03 の 2xx の最小限の形の表(SFE 5.3)。項目ごとに、満たす・満たさない(欠落・型違い)を固定する。
import { describe, expect, it } from 'vitest'

import { findShapeProblem } from '@/shared/api/responseShape'

import { RESPONSE_SHAPES } from './responseShapes'

function shapeOf(key: string) {
  const shape = RESPONSE_SHAPES[key]
  if (shape === undefined) throw new Error(`${key} の形がありません`)
  return shape
}

/** `base` の `key` だけを `value` にした(`undefined` なら消した)コピー。 */
function withField(base: Record<string, unknown>, key: string, value: unknown) {
  const copy: Record<string, unknown> = { ...base }
  if (value === undefined) delete copy[key]
  else copy[key] = value
  return copy
}

it('表のキーは SEP-01・02・03 の 3 つだけ', () => {
  expect(Object.keys(RESPONSE_SHAPES).sort()).toEqual(
    ['GET /documents', 'GET /documents/{document_id}', 'GET /sources'].sort(),
  )
})

describe('SEP-01 GET /documents', () => {
  const shape = shapeOf('GET /documents')
  const row = { document_id: 'doc-1', title: '設計書', digest: ['抜粋'] }
  const valid = { items: [row], total: 1 }

  it('満たす: 行あり・0 件', () => {
    expect(findShapeProblem(shape, valid)).toBeNull()
    expect(findShapeProblem(shape, { items: [], total: 0 })).toBeNull()
  })

  it.each([
    ['items の欠落', 'items', undefined],
    ['items が配列でない', 'items', {}],
    ['items が null', 'items', null],
    ['total の欠落', 'total', undefined],
    ['total が数値でない', 'total', '1'],
    ['total が null', 'total', null],
  ])('満たさない: %s', (_name, key, value) => {
    expect(findShapeProblem(shape, withField(valid, key, value))).not.toBeNull()
  })

  it.each([
    ['document_id の欠落', 'document_id', undefined],
    ['document_id が文字列でない', 'document_id', 1],
    ['document_id が null', 'document_id', null],
    ['title の欠落', 'title', undefined],
    ['title が null', 'title', null],
    ['digest の欠落', 'digest', undefined],
    ['digest が配列でない', 'digest', '抜粋'],
    ['digest が null', 'digest', null],
  ])('満たさない(行): %s', (_name, key, value) => {
    expect(
      findShapeProblem(shape, { items: [withField(row, key, value)], total: 1 }),
    ).not.toBeNull()
  })

  it('満たさない(行): 行がオブジェクトでない', () => {
    expect(findShapeProblem(shape, { items: ['doc-1'], total: 1 })).not.toBeNull()
  })
})

describe('SEP-02 GET /documents/{document_id}', () => {
  const shape = shapeOf('GET /documents/{document_id}')
  const valid = { content: '本文', next_offset: 10_000, total_length: 20_000 }

  it('満たす: 続きあり・最後のページ(null)・本文なし(null)', () => {
    expect(findShapeProblem(shape, valid)).toBeNull()
    expect(findShapeProblem(shape, { ...valid, next_offset: null })).toBeNull()
    expect(
      findShapeProblem(shape, { content: null, next_offset: null, total_length: null }),
    ).toBeNull()
  })

  it.each([
    ['content の欠落', 'content', undefined],
    ['content が文字列でない', 'content', 1],
    ['next_offset の欠落(null と区別する)', 'next_offset', undefined],
    ['next_offset が数値でない', 'next_offset', '10000'],
    ['total_length の欠落', 'total_length', undefined],
    ['total_length が数値でない', 'total_length', true],
  ])('満たさない: %s', (_name, key, value) => {
    expect(findShapeProblem(shape, withField(valid, key, value))).not.toBeNull()
  })
})

describe('SEP-03 GET /sources', () => {
  const shape = shapeOf('GET /sources')
  const valid = { items: [{ source_id: 'demo' }] }

  it('満たす: 行あり・0 件', () => {
    expect(findShapeProblem(shape, valid)).toBeNull()
    expect(findShapeProblem(shape, { items: [] })).toBeNull()
  })

  it.each([
    ['items の欠落', {}],
    ['items が配列でない', { items: 'demo' }],
    ['行の source_id の欠落', { items: [{}] }],
    ['行の source_id が文字列でない', { items: [{ source_id: 1 }] }],
    ['行の source_id が null', { items: [{ source_id: null }] }],
    ['items が null', { items: null }],
    ['行がオブジェクトでない', { items: ['demo'] }],
  ])('満たさない: %s', (_name, data) => {
    expect(findShapeProblem(shape, data)).not.toBeNull()
  })
})
