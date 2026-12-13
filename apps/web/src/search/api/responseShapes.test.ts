// SEP-01〜03 の 2xx の最小限の形の表(SFE 5.3)。項目ごとに、満たす・満たさない(欠落・型違い)を固定する。
import { describe, expect, it } from 'vitest'

import { findShapeProblem } from '@/shared/api/responseShape'

import { documentContent } from '../../../tests/support/search/fixtures/documentContent'
import { searchResults } from '../../../tests/support/search/fixtures/searchResults'
import { sources } from '../../../tests/support/search/fixtures/sources'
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

it.each<[string, string, unknown]>([
  ['searchResults.mixed', 'GET /documents', searchResults.mixed()],
  ['searchResults.noMatches', 'GET /documents', searchResults.noMatches()],
  ['documentContent.firstPage', 'GET /documents/{document_id}', documentContent.firstPage()],
  ['documentContent.lastPage', 'GET /documents/{document_id}', documentContent.lastPage()],
  ['documentContent.noContent', 'GET /documents/{document_id}', documentContent.noContent()],
  ['sources.list', 'GET /sources', sources.list()],
  ['sources.none', 'GET /sources', sources.none()],
])('フィクスチャ %s は %s の形を満たす', (_name, key, body) => {
  expect(findShapeProblem(shapeOf(key), body)).toBeNull()
})

describe('SEP-01 GET /documents', () => {
  const shape = shapeOf('GET /documents')
  const row = {
    document_id: 'doc-1',
    source_id: 'demo',
    title: '設計書',
    index_status: 'indexed',
    digest: ['抜粋'],
    summary: '要約',
    url: 'https://wiki.example.com/pages/1',
    path: '/docs/a.md',
    source_updated_at: '2026-11-20T01:02:00.000Z',
    score: 1.5,
  }
  const valid = { items: [row], total: 1, offset: 0, limit: 10 }

  it('満たす: 行あり・0 件・null を許す項目が null・関連箇所なし', () => {
    expect(findShapeProblem(shape, valid)).toBeNull()
    expect(findShapeProblem(shape, { ...valid, items: [], total: 0 })).toBeNull()
    const nullRow = {
      ...row,
      digest: [],
      summary: null,
      url: null,
      path: null,
      source_updated_at: null,
      score: null,
    }
    expect(findShapeProblem(shape, { ...valid, items: [nullRow] })).toBeNull()
  })

  it.each([
    ['items の欠落', 'items', undefined],
    ['items が配列でない', 'items', {}],
    ['items が null', 'items', null],
    ['total の欠落', 'total', undefined],
    ['total が数値でない', 'total', '1'],
    ['total が null', 'total', null],
    ['offset の欠落', 'offset', undefined],
    ['offset が数値でない', 'offset', '0'],
    ['limit の欠落', 'limit', undefined],
    ['limit が数値でない', 'limit', '10'],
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
    ['digest の要素がオブジェクト', 'digest', [{ text: '抜粋' }]],
    ['digest の要素の一部が null', 'digest', ['抜粋', null]],
    ['source_id の欠落', 'source_id', undefined],
    ['index_status が文字列でない', 'index_status', 1],
    ['summary の欠落(null と区別する)', 'summary', undefined],
    ['summary が文字列でない', 'summary', ['要約']],
    ['url の欠落', 'url', undefined],
    ['url が文字列でない', 'url', 1],
    ['path の欠落', 'path', undefined],
    ['path が文字列でない', 'path', {}],
    ['source_updated_at の欠落', 'source_updated_at', undefined],
    ['source_updated_at が文字列でない', 'source_updated_at', 0],
    ['score の欠落', 'score', undefined],
    ['score が数値でない', 'score', '1.5'],
  ])('満たさない(行): %s', (_name, key, value) => {
    expect(
      findShapeProblem(shape, { ...valid, items: [withField(row, key, value)] }),
    ).not.toBeNull()
  })

  it('満たさない(行): 行がオブジェクトでない', () => {
    expect(findShapeProblem(shape, { ...valid, items: ['doc-1'] })).not.toBeNull()
  })
})

describe('SEP-02 GET /documents/{document_id}', () => {
  const shape = shapeOf('GET /documents/{document_id}')
  const valid = {
    title: '設計書',
    source_id: 'demo',
    url: 'https://wiki.example.com/pages/1',
    path: '/docs/a.md',
    content: '本文',
    offset: 0,
    next_offset: 10_000,
    total_length: 20_000,
    truncated: false,
  }

  it('満たす: 続きあり・最後のページ(null)・本文なし(null)', () => {
    expect(findShapeProblem(shape, valid)).toBeNull()
    expect(findShapeProblem(shape, { ...valid, next_offset: null })).toBeNull()
    const noContent = {
      ...valid,
      url: null,
      path: null,
      content: null,
      next_offset: null,
      total_length: null,
    }
    expect(findShapeProblem(shape, noContent)).toBeNull()
  })

  it.each([
    ['content の欠落', 'content', undefined],
    ['content が文字列でない', 'content', 1],
    ['next_offset の欠落(null と区別する)', 'next_offset', undefined],
    ['next_offset が数値でない', 'next_offset', '10000'],
    ['total_length の欠落', 'total_length', undefined],
    ['total_length が数値でない', 'total_length', true],
    ['title の欠落', 'title', undefined],
    ['source_id の欠落', 'source_id', undefined],
    ['url の欠落', 'url', undefined],
    ['url が文字列でない', 'url', 1],
    ['path の欠落', 'path', undefined],
    ['offset の欠落', 'offset', undefined],
    ['offset が数値でない', 'offset', '0'],
    ['truncated の欠落', 'truncated', undefined],
    ['truncated が真偽値でない', 'truncated', 'false'],
  ])('満たさない: %s', (_name, key, value) => {
    expect(findShapeProblem(shape, withField(valid, key, value))).not.toBeNull()
  })
})

describe('SEP-03 GET /sources', () => {
  const shape = shapeOf('GET /sources')
  const row = { source_id: 'demo', status: 'active', description: '説明', document_count: 1 }
  const valid = { items: [row] }

  it('満たす: 行あり・0 件・説明なし(null)', () => {
    expect(findShapeProblem(shape, { items: [{ ...row, description: null }] })).toBeNull()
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

  it.each([
    ['status の欠落', 'status', undefined],
    ['status が文字列でない', 'status', 1],
    ['description の欠落(null と区別する)', 'description', undefined],
    ['description が文字列でない', 'description', 1],
    ['document_count の欠落', 'document_count', undefined],
    ['document_count が数値でない', 'document_count', '1'],
  ])('満たさない(行): %s', (_name, key, value) => {
    expect(findShapeProblem(shape, { items: [withField(row, key, value)] })).not.toBeNull()
  })
})
