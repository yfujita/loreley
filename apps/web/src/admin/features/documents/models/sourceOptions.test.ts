import { describe, expect, it } from 'vitest'

import { sourceListItem } from '../../../../../tests/support/admin/fixtures/sources'
import {
  onlySelectableSource,
  sourceOptionTitle,
  toSourceOption,
  withSelectedSource,
} from './sourceOptions'

const option = (sourceId: string, deleting = false) => ({
  sourceId,
  deleting,
  documentCount: { kind: 'none' as const },
})

describe('toSourceOption', () => {
  it('削除中(status=deleting)だけ deleting。active・status=null(読めない)は選べる', () => {
    expect(toSourceOption(sourceListItem({ status: 'deleting' })).deleting).toBe(true)
    expect(toSourceOption(sourceListItem({ status: 'active' })).deleting).toBe(false)
    expect(toSourceOption(sourceListItem({ status: null })).deleting).toBe(false)
  })

  it('登録文書数: 値・取得できません(行の unavailable)・値がない(キーなしの null)を区別する', () => {
    expect(toSourceOption(sourceListItem({ document_count: 12 })).documentCount).toEqual({
      kind: 'value',
      value: 12,
    })
    expect(
      toSourceOption(
        sourceListItem({
          document_count: null,
          unavailable: { document_count: 'search_index_unavailable' },
        }),
      ).documentCount.kind,
    ).toBe('unavailable')
    expect(toSourceOption(sourceListItem({ document_count: null })).documentCount.kind).toBe('none')
  })
})

describe('withSelectedSource', () => {
  it('選択中のデータソースが一覧にあれば、そのまま', () => {
    const options = [option('a'), option('b')]
    expect(withSelectedSource(options, 'b').map((o) => o.sourceId)).toEqual(['a', 'b'])
  })

  it('一覧にない(取得前・失敗・反映遅れ)ときは、選択中の値を先頭に足す(削除中ではない扱い)', () => {
    const result = withSelectedSource([option('a')], 'ghost')
    expect(result.map((o) => [o.sourceId, o.deleting])).toEqual([
      ['ghost', false],
      ['a', false],
    ])
  })

  it('未選択(null)は足さない。元の配列は変えない', () => {
    const options = [option('a')]
    expect(withSelectedSource(options, null)).toEqual(options)
    expect(withSelectedSource(options, null)).not.toBe(options)
  })
})

describe('sourceOptionTitle', () => {
  it('削除中は「(削除中)」を添える', () => {
    expect(sourceOptionTitle(option('demo', true))).toBe('demo(削除中)')
    expect(sourceOptionTitle(option('demo'))).toBe('demo')
  })
})

describe('onlySelectableSource(登録が 1 件だけなら自動で選ぶ。documents 2 章)', () => {
  it('1 件で選べるときだけ、そのデータソース', () => {
    expect(onlySelectableSource([option('only')])?.sourceId).toBe('only')
  })

  it('0 件・2 件以上・1 件でも削除中は null', () => {
    expect(onlySelectableSource([])).toBeNull()
    expect(onlySelectableSource([option('a'), option('b')])).toBeNull()
    expect(onlySelectableSource([option('a', true)])).toBeNull()
  })
})
