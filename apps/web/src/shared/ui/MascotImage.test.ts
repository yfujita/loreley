// キャラクターの画像(SFE v0.2 9.1)。装飾で、画像の URL は静的 import の値。
import { mount } from '@vue/test-utils'
import { describe, expect, it } from 'vitest'

import facePoutUrl from '@/shared/assets/mascot/mascot-face-pout.jpg'
import faceSmileUrl from '@/shared/assets/mascot/mascot-face-smile.jpg'
import faceSurprisedUrl from '@/shared/assets/mascot/mascot-face-surprised.jpg'
import faceThinkUrl from '@/shared/assets/mascot/mascot-face-think.jpg'
import jumpUrl from '@/shared/assets/mascot/mascot-jump.jpg'

import MascotImage from './MascotImage.vue'

describe('MascotImage', () => {
  it.each([
    ['jump', jumpUrl],
    ['face-smile', faceSmileUrl],
    ['face-pout', facePoutUrl],
    ['face-think', faceThinkUrl],
    ['face-surprised', faceSurprisedUrl],
  ])('%s は、装飾の画像(`alt` は空)として出す', (kind, url) => {
    const wrapper = mount(MascotImage, {
      props: { kind: kind as InstanceType<typeof MascotImage>['$props']['kind'] },
    })

    expect(wrapper.get('img').attributes()).toMatchObject({ alt: '', src: url })
  })
})
