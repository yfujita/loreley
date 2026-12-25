import { describe, expect, it } from 'vitest'

import { splitByCitationMarkers } from './citations'

const CITED = new Set([1, 12])

describe('splitByCitationMarkers', () => {
  it('citations にある番号の印だけを残し、ない番号の印は取り除く', () => {
    expect(splitByCitationMarkers('前[出典1]中[出典2]後[出典12]', CITED)).toEqual([
      { type: 'text', text: '前' },
      { type: 'marker', number: 1 },
      { type: 'text', text: '中後' },
      { type: 'marker', number: 12 },
    ])
  })

  it.each(['[出典１]', '［出典1］', '[出典1, 2]', '[出典 1]', '[出典01]', '[出'])(
    '印の形でない %s は文字のまま',
    (text) => {
      expect(splitByCitationMarkers(text, CITED)).toEqual([{ type: 'text', text }])
    },
  )
})
