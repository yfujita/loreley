// キャラクターの画像(SFE v0.2 9.1)。装飾で、画像の URL は静的 import の値。
import { describe, expect, it } from 'vitest'

import facePoutUrl from '@/search/assets/mascot/mascot-face-pout.jpg'
import faceSmileUrl from '@/search/assets/mascot/mascot-face-smile.jpg'
import faceSurprisedUrl from '@/search/assets/mascot/mascot-face-surprised.jpg'
import faceThinkUrl from '@/search/assets/mascot/mascot-face-think.jpg'
import jumpUrl from '@/search/assets/mascot/mascot-jump.jpg'

import { mountSearch } from '../../../tests/support/search/mount'
import MascotImage from './MascotImage.vue'

describe('MascotImage', () => {
  it.each([
    ['jump', jumpUrl],
    ['face-smile', faceSmileUrl],
    ['face-pout', facePoutUrl],
    ['face-think', faceThinkUrl],
    ['face-surprised', faceSurprisedUrl],
  ])('%s は、装飾の画像(`alt` は空)として出す', async (kind, url) => {
    const { wrapper } = await mountSearch(MascotImage, { props: { kind } })

    expect(wrapper.get('img').attributes()).toMatchObject({ alt: '', src: url })
  })
})
